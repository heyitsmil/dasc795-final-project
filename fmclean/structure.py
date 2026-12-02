"""Structural profiling: statistics that need no understanding of the data, computed in Python.

Adapted from Cocoon (Zhang, Huang & Wu, 2024), which profiles a table in SQL and asks an LLM one narrow
question per error type (types, patterns, disguised missing values, dependencies, duplicates). This module
computes the same kinds of statistics for any format, tables and nested JSON alike; the questions for the
FM are built on top of it. What it changes:
  - every finding carries cell ids, so an issue built on it can be verified like any other (detect.verify)
  - types are measured, not read from a database catalog: the share of values that parse as each type, with
    numbers written with a unit ("12.0 oz.", "5%") kept apart from plain numbers and their units counted
  - disguised missing values are found statistically (placeholders, repeated values that don't fit the
    field's type, repeated sentinel numbers at the edge of the range), not only among the most frequent values
  - dependencies are checked within the right scope (the same record, or the same JSON array element), are
    ranked by how many values would have to change for them to hold, and every violation names the majority
    value
  - nothing is changed here: the findings are evidence for the FM and the analyst
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Any

from fmclean.profile import NULL_LIKE, as_text, is_null_like
from fmclean.records import CellKey, Dataset, cell_id, field_of

TYPE_ORDER = ["boolean", "date", "time", "integer", "number", "number_with_separator", "number_with_unit", "text"]
BOOLEAN = {"true", "false", "yes", "no", "y", "n", "t", "f"}
DATE_FORMATS = ["%Y-%m-%d", "%Y%m%d", "%m/%d/%Y", "%m/%d/%y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%d %b %Y",
                "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]
_INT = re.compile(r"^[+-]?\d+$")
_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
# thousands separators; a number under 1,000 fits too (it has nothing to separate), so "310" is not off-type
# in a field of "66,807"-style numbers
_SEPARATED = re.compile(r"^[+-]?\d{1,3}(,\d{3})*(\.\d+)?$")
_TIME = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?\s*([ap]\.?\s?m\.?)?$", re.I)
_WITH_UNIT = re.compile(r"^([$€£¥])?\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*([A-Za-z%°][A-Za-z.%°/]{0,11})?\s*$")
_INDEX = re.compile(r"\[(\d+)\]")


# --------------------------------------------------------------------------------------- per value
@lru_cache(maxsize=100_000)
def _date_format(text: str) -> str | None:
    if _INT.match(text) and not re.fullmatch(r"(19|20)\d{6}", text):
        return None  # plain integers are not dates (except YYYYMMDD)
    for fmt in DATE_FORMATS:
        try:
            dt.datetime.strptime(text, fmt)
            return fmt
        except ValueError:
            continue
    return None


def value_types(text: str) -> set[str]:
    """Every type the (non-empty) text can be read as. A value can be several (20240105: integer and date)."""
    t = text.strip()
    out: set[str] = set()
    if t.lower() in BOOLEAN:
        out.add("boolean")
    if _date_format(t):
        out.add("date")
    if _TIME.match(t):
        out.add("time")
    if _INT.match(t):
        out.add("integer")
    if _NUMBER.match(t):
        out.add("number")
    if _SEPARATED.match(t):
        out.add("number_with_separator")
    m = _WITH_UNIT.match(t)
    if m and (m.group(1) or m.group(3)) and not out & {"date", "time"}:
        out.add("number_with_unit")
    return out or {"text"}


def unit_of(text: str) -> str | None:
    """The unit (or currency sign) written with a number: '12.0 oz.' -> 'oz.', '0.05%' -> '%'."""
    m = _WITH_UNIT.match(text.strip())
    if not m or not (m.group(1) or m.group(3)) or _date_format(text.strip()) or _TIME.match(text.strip()):
        return None
    return (m.group(1) or m.group(3)).strip()


def _ascii_letter(c: str) -> str:
    """Accented letters count as their base letter (é -> e); anything else outside ASCII, including combining
    marks left over from broken encodings and the replacement character, becomes '~' so it stays visible."""
    if ord(c) < 128:
        return c
    base = unicodedata.normalize("NFKD", c)[0]
    return base if c.isalpha() and base.isascii() and base.isalpha() else "~"


_MOJIBAKE = re.compile("\ufffd|Ã[\u0080-\u00bf]|â€")


def broken_characters(text: str) -> bool:
    """Signs of a broken encoding: the replacement character, combining marks that compose with nothing
    ('L\u0326sel'), or UTF-8 read as Latin-1 ('Ã©', 'â€™')."""
    t = unicodedata.normalize("NFC", text)
    return bool(_MOJIBAKE.search(t)) or any(unicodedata.combining(c) for c in t)


def pattern(text: str, max_len: int = 40) -> str:
    """Case-aware value pattern: runs of digits -> 9, upper-case runs -> A, lower-case runs -> a, a capitalised
    word -> Aa; punctuation and single spaces kept. '12.0 OZ.' -> '9.9 A.', 'San Diego CA' -> 'Aa Aa A'."""
    s = re.sub(r"\d+", "9", "".join(map(_ascii_letter, unicodedata.normalize("NFC", text))))
    s = re.sub(r"[A-Z][a-z]+", "\x01", s)
    s = re.sub(r"[A-Z]+", "A", s)
    s = re.sub(r"[a-z]+", "a", s).replace("\x01", "Aa")
    s = re.sub(r"~+", "~", s)
    s = re.sub(r"\s+", " ", s)
    if text != text.strip():
        s = f"⟨{s}⟩"
    return s if len(s) <= max_len else s[:max_len] + "…"


# --------------------------------------------------------------------------------------- per field
def _non_empty(ds: Dataset, f: str) -> list[tuple[CellKey, str]]:
    return [(k, as_text(v)) for k, v in ds.values(f) if as_text(v).strip() and not isinstance(v, list)]


def type_profile(ds: Dataset, f: str, n_examples: int = 10) -> dict:
    """Share of values that parse as each type, the dominant type, and the values that don't fit it."""
    vals = [(k, t) for k, t in _non_empty(ds, f) if not is_null_like(t)]
    if not vals:
        return {"n_values": 0, "dominant": None}
    cache: dict[str, set[str]] = {}
    counts: Counter = Counter()
    for _, t in vals:
        cache.setdefault(t, value_types(t))
        counts.update(cache[t])
    n = len(vals)
    shares = {ty: round(counts[ty] / n, 3) for ty in TYPE_ORDER if counts[ty]}
    dominant = max(TYPE_ORDER, key=lambda ty: (counts[ty], -TYPE_ORDER.index(ty)))
    off: dict[str, list[CellKey]] = defaultdict(list)
    for k, t in vals:
        if dominant not in cache[t]:
            off[t].append(k)
    out: dict[str, Any] = {
        "n_values": n, "shares": shares, "dominant": dominant, "dominant_share": shares[dominant],
        "n_off_type": sum(len(ks) for ks in off.values()),
        "off_type": [{"value": t, "count": len(ks), "examples": [cell_id(k) for k in ks[:2]]}
                     for t, ks in sorted(off.items(), key=lambda x: -len(x[1]))[:n_examples]],
    }
    units: dict[str, list[CellKey]] = defaultdict(list)
    for k, t in vals:
        u = unit_of(t)
        if u is not None:
            units[u].append(k)
    if units:
        out["units"] = [{"unit": u, "count": len(ks), "example": cell_id(ks[0])}
                        for u, ks in sorted(units.items(), key=lambda x: -len(x[1]))]
        out["n_plain_numbers"] = sum(1 for _, t in vals if "number" in cache[t])
    formats = Counter(fmt for _, t in vals if "date" in cache[t] for fmt in [_date_format(t.strip())])
    if formats:
        out["date_formats"] = dict(formats.most_common())
    return out


def pattern_profile(ds: Dataset, f: str, minority_share: float = 0.05, n_patterns: int = 8) -> dict:
    """How the values are written: patterns with their coverage, and the rare ones (format candidates)."""
    vals = _non_empty(ds, f)
    if not vals:
        return {"n_values": 0}
    by_pattern: dict[str, list[CellKey]] = defaultdict(list)
    for k, t in vals:
        by_pattern[pattern(t)].append(k)
    ranked = sorted(by_pattern.items(), key=lambda x: -len(x[1]))
    n = len(vals)
    covered, n_for_95 = 0, 0
    for _, ks in ranked:
        if covered / n >= 0.95:
            break
        covered += len(ks)
        n_for_95 += 1
    examples = lambda ks: [{"id": cell_id(k), "value": as_text(ds.cells[k])[:60]} for k in ks[:2]]
    return {
        "n_values": n, "n_patterns": len(ranked), "patterns_for_95_percent": n_for_95,
        "top": [{"pattern": p, "count": len(ks), "share": round(len(ks) / n, 3), "examples": examples(ks)}
                for p, ks in ranked[:n_patterns]],
        "minority": [{"pattern": p, "count": len(ks), "examples": examples(ks)}
                     for p, ks in ranked if len(ks) / n < minority_share][:n_patterns],
    }


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().casefold())


def _edits(a: str, b: str) -> int:
    """Levenshtein distance (short strings only)."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _different_quantity(a: str, b: str) -> bool:
    """True when two values differ only in their numbers ('16.0 oz' vs '12.0 oz': a different value, not a
    typo) or only in their unit ('12.0 oz.' vs '12.0 oz': reported as unit forms). A digit replaced by a letter
    ('1xx35' vs '10035') still counts as a possible typo."""
    if re.sub(r"\d", "", a) == re.sub(r"\d", "", b) and re.sub(r"\D", "", a) != re.sub(r"\D", "", b):
        return True
    ma, mb = _WITH_UNIT.match(a.strip()), _WITH_UNIT.match(b.strip())
    return bool(unit_of(a) and unit_of(b) and ma.group(2) == mb.group(2))


def variant_profile(ds: Dataset, f: str, min_ratio: float = 0.8, rare_max: int = 2, common_factor: int = 3,
                    max_common: int = 60, max_rare: int = 600, max_len: int = 80, n_results: int = 30) -> dict:
    """Rare values that are written almost like a common value (typos, one-letter changes, spelling variants),
    each with the common value it is closest to. Case and spacing variants are reported by profile.py already;
    numbers are compared too ('1xx35' vs '10035'), but values of very different length are not."""
    vals = _non_empty(ds, f)
    counts = Counter(_norm(t) for _, t in vals)
    by_value: dict[str, list[CellKey]] = defaultdict(list)
    for k, t in vals:
        by_value[_norm(t)].append(k)
    common = [v for v, c in counts.most_common(max_common) if c > rare_max and len(v) <= max_len]
    rare = [v for v, c in counts.items() if c <= rare_max and len(v) <= max_len][:max_rare]
    found = []
    for r in rare:
        best, best_ratio = None, 0.0
        for c in common:
            if counts[c] < common_factor * counts[r] or abs(len(c) - len(r)) > max(2, len(c) // 4):
                continue
            if _different_quantity(r, c):
                continue
            if len(c) <= 8:  # short values: one changed character, as similarity ratios are too coarse here
                ratio = 1 - _edits(r, c) / len(c) if _edits(r, c) == 1 else 0.0
            else:
                m = SequenceMatcher(None, r, c, autojunk=False)
                if m.real_quick_ratio() < min_ratio or m.quick_ratio() < min_ratio:
                    continue
                ratio = m.ratio() if m.ratio() >= min_ratio else 0.0
            if ratio > best_ratio:
                best, best_ratio = c, ratio
        if best is not None:
            found.append({"value": as_text(ds.cells[by_value[r][0]]).strip(), "count": counts[r],
                          "closest": as_text(ds.cells[by_value[best][0]]).strip(), "closest_count": counts[best],
                          "similarity": round(best_ratio, 2), "examples": [cell_id(k) for k in by_value[r][:2]]})
    found.sort(key=lambda x: (-x["similarity"], -x["closest_count"]))
    return {"n_variants": len(found), "n_values_affected": sum(x["count"] for x in found), "variants": found[:n_results]}


def missing_profile(ds: Dataset, f: str, types: dict | None = None, variants: dict | None = None,
                    n_examples: int = 3) -> dict:
    """Empty values, and candidates for values that stand for 'missing' without being empty."""
    vals = ds.values(f)
    empty = [k for k, v in vals if not as_text(v).strip() and not isinstance(v, list)]
    by_value: dict[str, list[CellKey]] = defaultdict(list)
    for k, v in vals:
        by_value[as_text(v).strip()].append(k)
    candidates: dict[str, dict] = {}

    def add(value: str, reason: str) -> None:
        ks = by_value[value]
        candidates.setdefault(value, {"value": value, "count": len(ks), "reasons": [],
                                      "examples": [cell_id(k) for k in ks[:n_examples]]})["reasons"].append(reason)

    for value in by_value:
        if value and value.lower() in NULL_LIKE:
            add(value, "placeholder word")
    types = types or type_profile(ds, f)
    if types.get("dominant") not in (None, "text") and types.get("dominant_share", 0) >= 0.5:
        near = {v["value"] for v in (variants if variants is not None else variant_profile(ds, f))["variants"]}
        for item in types["off_type"]:
            value = item["value"].strip()
            if item["count"] >= 2 and len(value) <= 20 and not re.search(r"\d", value) and value not in near:
                add(value, f"repeated word in a field of type {types['dominant']}")
    if types.get("dominant") in ("integer", "number"):
        numbers = {v: float(v) for v in by_value if v and _NUMBER.match(v)}
        if len(numbers) >= 3:
            lo, hi = min(numbers.values()), max(numbers.values())
            for v, x in numbers.items():
                sentinel = x in (-1, 0) or re.fullmatch(r"-?9{2,}(\.0+)?", v)
                if sentinel and x in (lo, hi) and len(by_value[v]) >= 2:
                    add(v, "repeated sentinel number at the edge of the range")
    out: dict[str, Any] = {"n_values": len(vals), "n_empty": len(empty),
                           "empty_examples": [cell_id(k) for k in empty[:n_examples]],
                           "candidates": sorted(candidates.values(), key=lambda c: -c["count"])}
    if ds.kind == "json" and not ds.is_array_field(f):
        missing = [r for r in ds.records if r not in ds.records_with(f)]
        out["n_records_missing_key"] = len(missing)
        out["records_missing_key"] = missing[:n_examples]
    return out


def uniqueness_profile(ds: Dataset, f: str, near: float = 0.9, n_examples: int = 5) -> dict:
    """Unique share; for nearly-unique fields (likely identifiers) the values that repeat."""
    vals = _non_empty(ds, f)
    counts = Counter(t for _, t in vals)
    n = len(vals)
    out: dict[str, Any] = {"n_values": n, "n_unique": len(counts), "unique_share": round(len(counts) / n, 3) if n else 0}
    if n >= 20 and near <= len(counts) / n < 1:
        repeated = [t for t, c in counts.most_common() if c > 1]
        by_value: dict[str, list[CellKey]] = defaultdict(list)
        for k, t in vals:
            if counts[t] > 1:
                by_value[t].append(k)
        out["nearly_unique"] = True
        out["repeated"] = [{"value": t, "count": counts[t], "examples": [cell_id(k) for k in by_value[t][:3]]}
                           for t in repeated[:n_examples]]
    return out


# --------------------------------------------------------------------------------------- across fields
def scope_of(f: str) -> str:
    """The unit a field's values belong to: '' for the record, or the innermost array ('patient.drug[]')."""
    return f[: f.rfind("[]") + 2] if "[]" in f else ""


def _units(ds: Dataset, f: str) -> dict[tuple, tuple[CellKey, str]]:
    """(record id, array indices) -> (cell, value text): one entry per record or array element."""
    out = {}
    for k, v in ds.values(f):
        out[(k[0], tuple(_INDEX.findall(k[1])))] = (k, as_text(v).strip())
    return out


def dependency_groups(ds: Dataset, a: str, b: str, units: dict | None = None,
                      include_empty: bool = False) -> dict[str, list[tuple[CellKey, str]]]:
    """Value of A -> the (cell, value) of B in every record or array element that has both (with
    include_empty, also the empty values of B)."""
    units = units or {}
    a_units = units.get(a) or _units(ds, a)
    b_units = units.get(b) or _units(ds, b)
    groups: dict[str, list[tuple[CellKey, str]]] = defaultdict(list)
    for u, (_, av) in a_units.items():
        if av and u in b_units and (include_empty or b_units[u][1]):
            groups[av].append(b_units[u])
    return groups


def _majority(group: list[tuple[CellKey, str]]) -> tuple[str, int, int] | None:
    """The value most non-empty units in the group share, its count and the number of non-empty units;
    None without a clear majority (more than half, and at least two)."""
    values = [v for _, v in group if v]
    if len(values) < 2:
        return None
    majority, m = Counter(values).most_common(1)[0]
    return (majority, m, len(values)) if m > len(values) / 2 and m >= 2 else None


def dependency_majorities(ds: Dataset, a: str, b: str, fill_empty: bool = True,
                          authority: dict | None = None) -> dict[CellKey, str]:
    """Each cell of B that breaks 'A determines B' -> the value of B that most units sharing its value of A
    have. With fill_empty, empty cells of B in such a group get that value too (imputation from the other
    records, as in Baran). Groups without a clear majority are left alone.
    authority (fmclean.authority.Authority.as_selector, for entity field A): in a group where a trusted source
    gives a value, that value is used instead of the majority."""
    out = {}
    trusted_units: dict[str, dict] = {}
    if authority and authority.get("entity_field") == a and authority.get("source_field") in ds.fields:
        from fmclean.authority import trusted_sources
        sources = _units(ds, authority["source_field"])
    else:
        authority = None
    for av, g in dependency_groups(ds, a, b, include_empty=fill_empty).items():
        target = None
        if authority:
            trusted = trusted_sources(authority, av)
            own = [v for k, v in g if v and sources.get((k[0], tuple(_INDEX.findall(k[1]))), (None, ""))[1] in trusted]
            if own:
                target = Counter(own).most_common(1)[0][0]
        if target is None:
            maj = _majority(g)
            target = maj[0] if maj is not None else None
        if target is not None:
            out.update({k: target for k, v in g if v != target})
    return out


def dependency_violations(ds: Dataset, a: str, b: str, authority: dict | None = None) -> list[CellKey]:
    """Cells of B that differ from (or, empty, could be filled with) the majority value of B among units
    sharing their value of A (or the trusted source's value, with authority)."""
    return list(dependency_majorities(ds, a, b, authority=authority))


def dependencies(ds: Dataset, max_violation_rate: float = 0.15, min_groups: int = 3, max_constant_share: float = 0.95,
                 n_violations: int = 10, n_results: int = 20, loose_rate: float = 0.25) -> list[dict]:
    """Single-field dependencies 'A determines B' that almost hold, with the values that break them.

    Only fields in the same scope are paired (both record-level, or both in the same JSON array), so a
    dependency is checked within one record or one array element. A group is the set of units sharing a
    value of A; it is consistent if they all share one value of B. Ranked by the share of values that would
    have to change for the dependency to hold (lower first), then by support.

    A dependency is kept when at most max_violation_rate of its values break it, or, for a dependent field with
    many different values, up to loose_rate scaled by how varied the field is (loose_rate * (1 - share of its
    most common value)). Several sources disagreeing about one entity break a real dependency more often than
    15%; a skewed dependent (mostly one country, yes/no) is "determined" by almost anything, so it gets no
    extra room. The FM still judges whether each dependency is real."""
    fields = list(ds.fields)
    units = {f: _units(ds, f) for f in fields}
    results = []
    for a in fields:
        a_values = Counter(v for _, v in units[a].values() if v)
        if not a_values or len(a_values) == len(units[a]):
            continue  # a field with no values or no repeated values determines nothing
        for b in fields:
            if b == a or scope_of(a) != scope_of(b):
                continue
            b_values = Counter(v for _, v in units[b].values() if v)
            top_share = b_values.most_common(1)[0][1] / sum(b_values.values()) if b_values else 1.0
            if not b_values or top_share > max_constant_share:
                continue  # B (almost) constant: trivially determined
            all_groups = dependency_groups(ds, a, b, units, include_empty=True)
            multi = {av: [x for x in g if x[1]] for av, g in all_groups.items()}
            multi = {av: g for av, g in multi.items() if len(g) >= 2}
            if len(multi) < min_groups:
                continue
            support = sum(len(g) for g in multi.values())
            to_change, to_fill, violations, fill = 0, 0, [], []
            for av, g in multi.items():
                counts = Counter(v for _, v in g)
                majority, m = counts.most_common(1)[0]
                if m < len(g):
                    to_change += len(g) - m
                    violations.append({"when": av, "majority": majority, "majority_count": m,
                                       "other": [{"value": v, "id": cell_id(k)} for k, v in g if v != majority][:5]})
                maj = _majority(g)
                empties = [k for k, v in all_groups[av] if not v]
                if maj is not None and empties:
                    to_fill += len(empties)
                    fill.append({"when": av, "majority": maj[0], "majority_count": maj[1],
                                 "empty": [cell_id(k) for k in empties[:5]]})
            rate = to_change / support
            if (rate <= max_violation_rate or rate <= loose_rate * (1 - top_share)) and (to_change or to_fill):
                results.append({"determinant": a, "dependent": b, "groups": len(multi), "support": support,
                                "values_to_change": to_change, "violation_rate": round(rate, 4),
                                "empty_to_fill": to_fill,
                                "violations": sorted(violations, key=lambda x: -x["majority_count"])[:n_violations],
                                "fillable": sorted(fill, key=lambda x: -x["majority_count"])[:n_violations]})
    results.sort(key=lambda r: (r["violation_rate"], -r["support"]))
    return results[:n_results]


def duplicate_records(ds: Dataset, n_examples: int = 5) -> dict:
    """Records whose values are all equal once fields that are unique per record (ids, row numbers) are left out."""
    record_level = [f for f in ds.fields if not ds.is_array_field(f)]
    id_like = {f for f in record_level if len({as_text(v) for _, v in ds.values(f)}) == len(ds.records) > 1}
    content: dict[str, list] = defaultdict(list)
    for (rid, path), v in ds.cells.items():
        if field_of(path) not in id_like:
            content[rid].append((path, as_text(v).strip()))
    groups: dict[tuple, list[str]] = defaultdict(list)
    for rid in ds.records:
        groups[tuple(sorted(content.get(rid, [])))].append(rid)
    dups = [ids for key, ids in groups.items() if len(ids) > 1 and key]
    return {"ignored_fields": sorted(id_like), "n_groups": len(dups), "n_records": sum(len(g) for g in dups),
            "groups": [{"records": ids[:n_examples], "size": len(ids)} for ids in sorted(dups, key=len, reverse=True)[:n_examples]]}


def structural_profile(ds: Dataset) -> dict:
    """Everything above for one dataset."""
    fields = {}
    for f in ds.fields:
        types, variants = type_profile(ds, f), variant_profile(ds, f)
        fields[f] = {"types": types, "patterns": pattern_profile(ds, f), "variants": variants,
                     "missing": missing_profile(ds, f, types, variants), "uniqueness": uniqueness_profile(ds, f)}
    return {"dataset": ds.name, "kind": ds.kind, "fields": fields, "dependencies": dependencies(ds),
            "duplicate_records": duplicate_records(ds)}
