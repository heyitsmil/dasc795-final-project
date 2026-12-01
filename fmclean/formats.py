"""Type-specific format standardisers (after CleanAgent, Qi, Miao & Wang 2024).

CleanAgent gives an LLM a library of type-specific cleaning functions (dates, phone numbers, e-mail
addresses, ...) and lets it choose the function and its target format per column; the library, not the
model, rewrites the values. Here likewise:

  suggest()  FM:     for each field, which standardiser fits (or none), its target format and options
                     (date order for numeric dates, default country code, decimal mark)
  build()    Python: runs the standardiser over EVERY value of the field; values it cannot read are left
                     unchanged and listed, never guessed
  action()   Python: the changes as one Action, previewed and applied only after the analyst approves

Standardisers only rewrite how a value is written, never what it says: a value that would need
information that is not in it (a date without a year, a phone number without a country code when none is
given) is reported as unreadable.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from fmclean.actions import Action
from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import FORMAT_PLAN
from fmclean.profile import as_text
from fmclean.records import Dataset, cell_id

# ---------------------------------------------------------------------------------- standardisers
DATE_TARGETS = {"YYYY-MM-DD": "%Y-%m-%d", "MM/DD/YYYY": "%m/%d/%Y", "DD/MM/YYYY": "%d/%m/%Y", "DD.MM.YYYY": "%d.%m.%Y"}
TIME_TARGETS = ["HH:MM", "HH:MM:SS", "h:MM AM/PM"]
BOOL_TARGETS = {"true/false": ("true", "false"), "yes/no": ("yes", "no"), "1/0": ("1", "0"), "Y/N": ("Y", "N")}
TRUE = {"true", "t", "yes", "y", "1", "on"}
FALSE = {"false", "f", "no", "n", "0", "off"}

STANDARDIZERS: dict[str, dict] = {
    "date": {"targets": list(DATE_TARGETS), "options": ["date_order"],
             "does": "calendar dates written in any order or with month names -> one date format"},
    "time": {"targets": TIME_TARGETS, "options": [],
             "does": "times of day (12- or 24-hour, a.m./p.m.) -> one time format"},
    "phone": {"targets": ["E.164", "digits"], "options": ["country_code"],
              "does": "phone numbers with any punctuation -> +<country code><number> (E.164) or digits only"},
    "email": {"targets": ["lowercase"], "options": [], "does": "e-mail addresses -> trimmed, lower case, no mailto:"},
    "url": {"targets": ["normalized"], "options": [],
            "does": "web addresses -> trimmed, lower-case scheme and host, no trailing slash"},
    "number": {"targets": ["plain"], "options": ["decimal_mark"],
               "does": "numbers with thousands separators, currency symbols or spaces -> a plain number"},
    "boolean": {"targets": list(BOOL_TARGETS), "options": [],
                "does": "yes/no answers (true, Y, 1, on, ...) -> one pair of words"},
}


def _year(y: str) -> int | None:
    """Four digits as written; two digits as in POSIX strptime (69-99 -> 19xx, 00-68 -> 20xx)."""
    if len(y) == 4:
        return int(y)
    if len(y) == 2:
        return 1900 + int(y) if int(y) >= 69 else 2000 + int(y)
    return None


_NUMERIC_DATE = re.compile(r"^(\d{1,4})\s*([/.\-])\s*(\d{1,2})\s*\2\s*(\d{1,4})$")


def parse_date(text: str, order: str = "MDY") -> date | None:
    """A calendar date, or None. Numeric dates are read in `order` (a 4-digit first part is always a year);
    other forms (month names) through dateutil, accepted only if day, month and year are all written."""
    t = text.strip()
    m = _NUMERIC_DATE.match(t)
    try:
        if m:
            a, _, b, c = m.groups()
            if len(a) == 4:
                y, mo, d = int(a), int(b), int(c)
            elif len(a) <= 2 and len(c) in (2, 4):
                first, second, y = int(a), int(b), _year(c)
                mo, d = (first, second) if order == "MDY" else (second, first) if order == "DMY" else (None, None)
                if mo is None or y is None:
                    return None
            else:
                return None
            return date(y, mo, d)
        if not re.search(r"[A-Za-z]{3}", t) or re.search(r"\d{1,2}:\d{2}", t):
            return None  # only month names here; a time of day would be lost
        from dateutil import parser
        a = parser.parse(t, default=datetime(1901, 1, 1), dayfirst=order == "DMY")
        b = parser.parse(t, default=datetime(1902, 2, 2), dayfirst=order == "DMY")
        return a.date() if a.date() == b.date() else None  # a part was missing and filled from the default
    except (ValueError, OverflowError):
        return None


def infer_date_order(values: list[str]) -> str | None:
    """MDY or DMY when the values themselves decide it (a first part above 12 means day first), else None."""
    firsts, seconds = [], []
    for v in values:
        m = _NUMERIC_DATE.match(v.strip())
        if m and len(m.group(1)) <= 2:
            firsts.append(int(m.group(1)))
            seconds.append(int(m.group(3)))
    if any(x > 12 for x in firsts) and not any(x > 12 for x in seconds):
        return "DMY"
    if any(x > 12 for x in seconds) and not any(x > 12 for x in firsts):
        return "MDY"
    return None


_TIME = re.compile(r"^(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*(?:([ap])\.?\s*m\.?)?$", re.I)


def _time(text: str, target: str) -> str | None:
    m = _TIME.match(text.strip())
    if not m:
        return None
    h, mi, s, ap = int(m.group(1)), m.group(2), m.group(3), (m.group(4) or "").lower()
    if mi is None and not ap:
        return None  # a bare number is not a time
    mi, s = int(mi or 0), int(s or 0)
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap == "p" else 0)
    if h > 23 or mi > 59 or s > 59:
        return None
    if target == "HH:MM:SS":
        return f"{h:02d}:{mi:02d}:{s:02d}"
    if target == "h:MM AM/PM":
        return f"{(h % 12) or 12}:{mi:02d} {'PM' if h >= 12 else 'AM'}"
    return f"{h:02d}:{mi:02d}"


def _phone(text: str, target: str, country_code: str | None) -> str | None:
    t = text.strip()
    if re.search(r"[A-Za-z]", t) or not re.fullmatch(r"[\d\s+().\-/]+", t):
        return None  # letters (extensions, words) cannot be kept in a standard form
    digits = re.sub(r"\D", "", t)
    if target == "digits":
        return digits if 4 <= len(digits) <= 15 else None
    if t.startswith("+"):
        full = digits
    elif digits.startswith("00"):
        full = digits[2:]
    elif country_code:
        cc = re.sub(r"\D", "", country_code)
        if cc == "1" and len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]  # North American numbers written with their country code
        elif cc != "1" and digits.startswith("0"):
            digits = digits[1:]  # national trunk prefix
        full = cc + digits
    else:
        return None  # no country code written and none given
    return "+" + full if 8 <= len(full) <= 15 else None


def _email(text: str) -> str | None:
    t = re.sub(r"^mailto:", "", text.strip(), flags=re.I).strip().lower()
    return t if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]+", t) else None


def _url(text: str) -> str | None:
    t = text.strip()
    if not re.match(r"^(https?|ftp)://\S+$", t, re.I):
        return None  # without a scheme the right one is unknown: not guessed
    p = urlsplit(t)
    path = "" if p.path == "/" else p.path.rstrip("/") if not p.query and not p.fragment else p.path
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, p.fragment))


def _number(text: str, decimal_mark: str = ".") -> str | None:
    t = re.sub(r"[\s $€£¥]", "", text.strip())
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    sep = "," if decimal_mark == "." else "."
    m = re.fullmatch(rf"([+-]?)(\d{{1,3}}(?:{re.escape(sep)}\d{{3}})+|\d+)(?:{re.escape(decimal_mark)}(\d+))?", t)
    if not m:
        return None
    sign = "-" if neg else m.group(1).replace("+", "")
    whole = m.group(2).replace(sep, "")
    return f"{sign}{whole}" + (f".{m.group(3)}" if m.group(3) is not None else "")


def _boolean(text: str, target: str) -> str | None:
    t = text.strip().lower()
    yes, no = BOOL_TARGETS[target]
    return yes if t in TRUE else no if t in FALSE else None


def convert(text: str, standardizer: str, target: str, options: dict | None = None) -> str | None:
    """The value in the target format, or None if the standardiser cannot read it."""
    o = options or {}
    if standardizer == "date":
        d = parse_date(text, o.get("date_order") or "MDY")
        return d.strftime(DATE_TARGETS[target]) if d else None
    if standardizer == "time":
        return _time(text, target)
    if standardizer == "phone":
        return _phone(text, target, o.get("country_code"))
    if standardizer == "email":
        return _email(text)
    if standardizer == "url":
        return _url(text)
    if standardizer == "number":
        return _number(text, o.get("decimal_mark") or ".")
    if standardizer == "boolean":
        return _boolean(text, target)
    raise ValueError(f"unknown standardiser {standardizer}")


# ---------------------------------------------------------------------------------- per-field plan
@dataclass
class FieldPlan:
    field: str
    standardizer: str
    target: str
    options: dict = field(default_factory=dict)
    reason: str = ""
    changes: dict[str, Any] = field(default_factory=dict)  # cell id -> new value (text; JSON booleans stay booleans)
    n_values: int = 0  # non-empty values
    n_already: int = 0  # already in the target format
    unreadable: list[tuple[str, int]] = field(default_factory=list)  # (value, count), left unchanged
    ambiguous: int = 0  # numeric dates that read differently in the other day/month order
    problems: list[str] = field(default_factory=list)

    @property
    def n_changed(self) -> int:
        return len(self.changes)

    def examples(self, ds: Dataset, n: int = 8) -> list[dict]:
        """Distinct before -> after pairs, most frequent first."""
        pairs = Counter((as_text(ds.cells.get(_key(c))), v) for c, v in self.changes.items())
        return [{"before": b, "after": a, "records": k} for (b, a), k in pairs.most_common(n)]

    def action(self) -> Action:
        return Action(op="standardize_format", cell_values=dict(self.changes))

    def cells(self) -> list:
        return [_key(c) for c in self.changes]

    def describe(self) -> str:
        opts = ", ".join(f"{k} {v}" for k, v in self.options.items() if v)
        return f"{self.standardizer} -> {self.target}" + (f" ({opts})" if opts else "")


def _key(cid: str) -> tuple[str, str]:
    rid, path = cid.split(":", 1)
    return rid, path


def validate(standardizer: str | None, target: str | None) -> str | None:
    """Why a suggestion cannot be used, or None."""
    if standardizer not in STANDARDIZERS:
        return f"unknown standardiser {standardizer!r}"
    if target not in STANDARDIZERS[standardizer]["targets"]:
        return f"target {target!r} is not one of {STANDARDIZERS[standardizer]['targets']}"
    return None


def build(ds: Dataset, f: str, standardizer: str, target: str, options: dict | None = None,
          reason: str = "") -> FieldPlan:
    """Run the standardiser over every value of the field (Python only)."""
    options = {k: v for k, v in (options or {}).items() if v}
    plan = FieldPlan(f, standardizer, target, options, reason)
    if (why := validate(standardizer, target)):
        plan.problems.append(why)
        return plan
    unread: Counter = Counter()
    order = options.get("date_order") or "MDY"
    other = {"MDY": "DMY", "DMY": "MDY"}.get(order)
    json_bool = ds.kind == "json" and standardizer == "boolean" and target == "true/false"
    for k, v in ds.values(f):
        t = as_text(v)
        if not t.strip() or isinstance(v, (list, dict)):
            continue
        plan.n_values += 1
        new = convert(t, standardizer, target, options)
        if new is not None and json_bool:
            new = new == "true"  # JSON keeps booleans as booleans, not as text
        if new is None:
            unread[t] += 1
        elif new == t or (json_bool and new is v):
            plan.n_already += 1
        else:
            plan.changes[cell_id(k)] = new
        if standardizer == "date" and other and new is not None and _NUMERIC_DATE.match(t.strip()):
            alt = parse_date(t, other)
            plan.ambiguous += alt is not None and alt != parse_date(t, order)
    plan.unreadable = unread.most_common()
    if standardizer == "date" and order in ("MDY", "DMY"):
        found = infer_date_order([as_text(v) for _, v in ds.values(f)])
        if found and found != order:
            plan.problems.append(f"the values themselves show {found} order (a part above 12), not {order}")
    if standardizer == "phone" and target == "E.164" and not options.get("country_code"):
        plan.problems.append("no default country code: numbers written without one are left unchanged")
    return plan


# ---------------------------------------------------------------------------------- FM choice
def _field_view(ds: Dataset, f: str, semantic: dict | None, n_examples: int) -> dict:
    counts = Counter(as_text(v).strip() for _, v in ds.values(f) if as_text(v).strip() and not isinstance(v, (list, dict)))
    common = [v for v, _ in counts.most_common(n_examples // 2)]
    rare = [v for v, _ in counts.most_common()[::-1] if v not in common][: n_examples - len(common)]
    out = {"field": f, "label": ds.labels.get(f, f), "n_values": sum(counts.values()), "n_distinct": len(counts),
           "examples": [v[:60] for v in common + rare]}
    if semantic:
        out.update({k: semantic.get(k) for k in ("meaning", "semantic_type", "expected_format")})
    found = infer_date_order(list(counts))
    if found:
        out["date_order_shown_by_values"] = found
    return out


@dataclass
class FormatSuggestions:
    plans: list[FieldPlan]
    skipped: list[dict]  # fields the FM chose no standardiser for, or unusable suggestions
    call: FMResult | None


def suggest(ds: Dataset, client: FMClient, semantic_fields: list[dict] | None = None, knowledge: str | None = None,
            feedback: str | None = None, fields: list[str] | None = None, n_examples: int = 12,
            max_fields: int = 60, run: int = 0) -> FormatSuggestions:
    sem = {s.get("field"): s for s in semantic_fields or [] if isinstance(s, dict)}
    targets = [f for f in (fields or list(ds.fields)) if ds.fields.get(f)][:max_fields]
    views = [v for v in (_field_view(ds, f, sem.get(f), n_examples) for f in targets) if v["n_values"]]
    menu = [{"standardizer": k, "does": s["does"], "targets": s["targets"], "options": s["options"]}
            for k, s in STANDARDIZERS.items()]
    res = client.complete_json(prompts.SYSTEM_F, prompts.user_f(menu, views, ds.kind, knowledge, feedback),
                               FORMAT_PLAN, schema_name="format_plan", stage="F", run=run)
    plans, skipped = [], []
    known = {v["field"] for v in views}
    for s in (res.data or {}).get("fields", []) if isinstance(res.data, dict) else []:
        f, kind = s.get("field"), s.get("standardizer")
        if f not in known or not kind:
            if f in known:
                skipped.append({"field": f, "reason": s.get("reason", "")})
            continue
        why = validate(kind, s.get("target"))
        if why:
            skipped.append({"field": f, "reason": f"unusable suggestion: {why}"})
            continue
        opts = {k: s.get(k) for k in ("date_order", "country_code", "decimal_mark") if s.get(k)}
        plan = build(ds, f, kind, s["target"], opts, str(s.get("reason", "")))
        if plan.n_changed or plan.unreadable:
            plans.append(plan)
        else:
            skipped.append({"field": f, "reason": f"{kind}: every value is already {s['target']}"})
    return FormatSuggestions(plans, skipped, res)
