"""Candidates: the structural statistics turned into concrete questions for the FM (prompt v7).

Each candidate names a set of values that statistics single out (values that don't fit the field's type, one
way of writing a unit, rare spellings close to a common value, a placeholder for missing, a rare pattern, a
repeat in an identifier, a dependency between fields with the values that break it, duplicate records). The FM
only judges: is this a data-quality issue for this field, of which type, and why. Python writes the selector,
so an accepted candidate always selects exactly the values the statistics found, over the full data.

Values are assigned to one candidate only, in this order: encoding, missing, variant, off-type, separator, unit,
pattern; a value
explained by an earlier candidate is not asked about again.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from fmclean.profile import as_text
from fmclean.records import Dataset, cell_id
from fmclean.structure import broken_characters, pattern, unit_of, value_types

SHOW_VALUES = 15  # values listed in the prompt per candidate (the selector covers all of them)


@dataclass
class Candidate:
    id: str
    field: str
    kind: str  # encoding | missing | variant | off_type | separator | unit | pattern | identifier_repeat | dependency | duplicates
    suggested_type: str
    detail: str
    selector: dict
    evidence_ids: list[str]
    values: list[str] = field(default_factory=list)
    count: int = 0

    def view(self) -> dict:
        """What the FM sees."""
        out = {"candidate": self.id, "kind": self.kind, "field": self.field, "detail": self.detail,
               "n_values_affected": self.count, "examples": self.evidence_ids[:3]}
        if self.values:
            out["values"] = self.values[:SHOW_VALUES] + ([f"... {len(self.values) - SHOW_VALUES} more"]
                                                          if len(self.values) > SHOW_VALUES else [])
        return out


def _selector(kind: str, f: str, **kw) -> dict:
    sel = {"kind": kind, "field": f, "pattern": None, "values": [], "min": None, "max": None, "other_field": None,
           "op": None, "key_fields": [], "include_empty": False}
    sel.update(kw)
    return sel


MIXED_SHARE = 0.1  # a field mixes forms when its second most common form is at least this share of its values


def form_check(types: dict) -> tuple[bool, str]:
    """Whether a field writes its numbers in several forms (units, spellings of a unit, plain numbers), decided
    by counting, not by the FM: only when a second form makes up at least MIXED_SHARE of the values. Typos and
    placeholders are not forms, and a handful of odd values never makes a field mixed."""
    forms = {u["unit"]: u["count"] for u in types.get("units") or []}
    if types.get("n_plain_numbers"):
        forms["plain number"] = types["n_plain_numbers"]
    total = sum(forms.values())
    ranked = sorted(forms.items(), key=lambda x: -x[1])
    if not ranked:
        return False, ""
    shown = ", ".join(f"{f!r} {c / total:.0%}" for f, c in ranked[:5])
    mixed = len(ranked) > 1 and ranked[1][1] >= MIXED_SHARE * total
    return mixed, (f"Form check (Python): the field MIXES forms ({shown})" if mixed else
                   f"Form check (Python): the field does NOT mix forms; its convention is {ranked[0][0]!r} ({shown})")


def field_candidates(ds: Dataset, f: str, prof: dict, prefix: str, max_candidates: int = 12) -> list[Candidate]:
    """prof: structural_profile(ds)["fields"][f]."""
    by_text: dict[str, list] = defaultdict(list)
    for k, v in ds.values(f):
        by_text[as_text(v).strip()].append(k)
    used: set[str] = set()
    out: list[Candidate] = []

    def add(kind: str, suggested: str, detail: str, values: list[str], sel: dict | None = None) -> None:
        values = [v for v in dict.fromkeys(values) if v and v not in used and by_text.get(v)]
        if not values or len(out) >= max_candidates:
            return
        used.update(values)
        cells = [k for v in values for k in by_text[v]]
        out.append(Candidate(f"{prefix}-C{len(out) + 1}", f, kind, suggested, detail,
                             sel or _selector("value_in", f, values=values), [cell_id(k) for k in cells[:3]],
                             values, len(cells)))

    broken = [v for v in by_text if v and broken_characters(v)]
    add("encoding", "other", "characters from a broken text encoding (replacement character, stray combining "
        "marks or UTF-8 read as Latin-1)", broken)

    for c in prof["missing"]["candidates"]:
        add("missing", "disguised_missing", f"may stand for a missing value ({'; '.join(c['reasons'])})", [c["value"]])

    by_closest: dict[str, list[dict]] = defaultdict(list)
    for v in prof["variants"]["variants"]:
        by_closest[v["closest"]].append(v)
    for closest, vs in sorted(by_closest.items(), key=lambda x: -x[1][0]["closest_count"]):
        add("variant", "typo_variant", f"rare spellings close to the common value '{closest}' "
            f"({vs[0]['closest_count']} values)", [v["value"] for v in vs])

    types = prof["types"]
    mixed, check = form_check(types)
    check = f". {check}" if check else ""
    if types.get("dominant") not in (None, "text") and types.get("dominant_share", 0) >= 0.6:
        off = [v for v, ks in by_text.items() if v and types["dominant"] not in value_types(v) and v not in used]
        add("off_type", "type_mismatch", f"values that are not {types['dominant']} in a field where "
            f"{types['dominant_share']:.0%} of values are{check}", off)

    if types.get("dominant") == "number_with_separator":
        sep = [v for v in by_text if v and "," in v and "number_with_separator" in value_types(v)]
        add("separator", "format_inconsistency", f"numbers written with thousands separators ({len(sep)} distinct "
            "values); a plain number has none", sep)

    units = types.get("units") or []
    if len(units) > 1 or (units and types.get("n_plain_numbers")):
        for u in units:
            vals = [v for v in by_text if v and unit_of(v) == u["unit"]]
            others = ", ".join(f"'{x['unit']}' ({x['count']})" for x in units if x["unit"] != u["unit"])
            plain = f"; {types['n_plain_numbers']} plain numbers" if types.get("n_plain_numbers") else ""
            add("unit", "unit_inconsistency", f"numbers written with '{u['unit']}'; other forms: {others or 'none'}{plain}"
                f"{check}", vals)

    pats = prof["patterns"]
    if pats.get("top") and pats["top"][0]["share"] >= 0.5 and pats.get("patterns_for_95_percent", 99) <= 5:
        main = ", ".join(f"'{p['pattern']}' ({p['count']})" for p in pats["top"][:3])
        for p in pats["minority"]:
            vals = [v for v in by_text if v and pattern(v) == p["pattern"]]
            add("pattern", "format_inconsistency", f"rare pattern '{p['pattern']}'; usual patterns: {main}", vals,
                _selector("pattern_in", f, values=[p["pattern"]]))

    uniq = prof["uniqueness"]
    if uniq.get("nearly_unique"):
        add("identifier_repeat", "invalid_domain_value", f"repeated values in a field where {uniq['unique_share']:.0%} "
            "of values are unique (an identifier?)", [r["value"] for r in uniq["repeated"]])
    return out


def dataset_candidates(ds: Dataset, prof: dict, max_candidates: int = 15) -> list[Candidate]:
    """Dependencies between fields (with the values that break them) and duplicate records."""
    out: list[Candidate] = []
    for d in prof["dependencies"][:max_candidates]:
        examples = [o["id"] for v in d["violations"] for o in v["other"]] + [e for f in d.get("fillable", []) for e in f["empty"]]
        shown = "; ".join(f"for {d['determinant']}='{v['when']}': usually '{v['majority']}' ({v['majority_count']}), "
                          f"but {', '.join(repr(o['value']) for o in v['other'][:3])}" for v in d["violations"][:3])
        filled = "; ".join(f"for {d['determinant']}='{f['when']}': empty in {len(f['empty'])}, elsewhere "
                           f"'{f['majority']}' ({f['majority_count']})" for f in d.get("fillable", [])[:3])
        n_fill = d.get("empty_to_fill", 0)
        detail = (f"'{d['determinant']}' determines '{d['dependent']}' in {d['groups']} groups, except "
                  f"{d['values_to_change']} of {d['support']} values. {shown}")
        if n_fill:
            detail += f" {n_fill} empty values could be filled from the other records with the same value: {filled}"
        out.append(Candidate(f"D{len(out) + 1}", d["dependent"], "dependency",
                             "cross_field_violation" if d["values_to_change"] else "missing_value", detail,
                             _selector("dependency_violation", d["dependent"], other_field=d["determinant"]),
                             examples[:3], [], d["values_to_change"] + n_fill))
    dup = prof["duplicate_records"]
    keys = [f for f in ds.fields if not ds.is_array_field(f) and f not in dup["ignored_fields"]]
    if dup["n_groups"] and keys and len(keys) == len(ds.fields) - len(dup["ignored_fields"]):
        out.append(Candidate(f"D{len(out) + 1}", "", "duplicates", "duplicate_record",
                             f"{dup['n_records']} records in {dup['n_groups']} groups are identical on every field "
                             f"except {dup['ignored_fields'] or 'none'}",
                             _selector("duplicate_records", keys[0], key_fields=keys),
                             [f"{g['records'][1]}:*" for g in dup["groups"]][:3], [], dup["n_records"] - dup["n_groups"]))
    return out
