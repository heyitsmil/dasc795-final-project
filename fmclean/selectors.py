"""Selectors: how the FM says which cells an issue affects, without listing them.

The FM sees only a sample of the values; its selector is run here on all of them. That gives the exact
cells affected, which can be counted, fixed and scored.

A selector is a flat dict (so it fits a strict JSON schema):
  kind          one of KINDS
  field         the field it applies to
  pattern       regex (Python `re.search`; write ^...$ anchors yourself)   [regex_match, regex_not_match]
  values        list of exact values                                      [value_in, null_like (extra placeholders)]
                JSON types to flag: string|number|boolean|null|array      [json_type]
  min, max      numeric bounds (null = unbounded)                         [range_outside]
  other_field   second field                                              [compare_fields]
  op            <, <=, >, >=, ==, !=   "flag `field` where field OP other_field"   [compare_fields]
  key_fields    fields that together identify a duplicate                 [duplicate_records]
                value patterns, as written by structure.pattern ("(9) 9-9")  [pattern_in, in `values`]
  other_field   for dependency_violation: the field that determines `field`; flags the values of `field`
                that differ from the majority among records with the same value of other_field
  include_empty whether "" counts as missing                              [null_like]
"""
from __future__ import annotations

import datetime as dt
import operator
import re
from collections import defaultdict
from typing import Any

from fmclean.profile import as_text, is_null_like, to_number
from fmclean.records import RECORD_PATH, CellKey, Dataset, field_of

KINDS = [
    "regex_match", "regex_not_match", "value_in", "range_outside", "non_numeric", "json_type",
    "null_like", "missing_key", "compare_fields", "duplicate_records", "pattern_in", "dependency_violation",
]
OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "==": operator.eq, "!=": operator.ne}


class SelectorError(ValueError):
    pass


def _comparable(v: Any) -> float | None:
    """A value as something that can be compared: a number stays a number; a date (YYYYMMDD, YYYY-MM-DD,
    MM/DD/YYYY) becomes a day count."""
    x = to_number(v)
    s = as_text(v).strip()
    if re.fullmatch(r"(19|20)\d{6}", s):
        try:
            return float(dt.datetime.strptime(s, "%Y%m%d").toordinal())
        except ValueError:
            return None
    if x is not None:
        return x
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%d %b %Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return float(dt.datetime.strptime(s, fmt).toordinal())
        except ValueError:
            continue
    return None


def _sibling(path: str, f: str, other: str) -> str | None:
    """The path of field `other` in the same record (or JSON list item) as `path`, a cell of field `f`."""
    idx = re.findall(r"\[(\d+)\]", path)
    parts = other.split("[]")
    if len(parts) - 1 > len(idx):
        return None
    out = parts[0]
    for i, p in enumerate(parts[1:]):
        out += f"[{idx[i]}]{p}"
    return out


def run_selector(ds: Dataset, sel: dict) -> list[CellKey]:
    kind = sel.get("kind")
    f = sel.get("field") or ""
    if kind not in KINDS:
        raise SelectorError(f"unknown selector kind {kind!r}")
    if kind != "missing_key" and kind != "duplicate_records" and f not in ds.fields:
        raise SelectorError(f"unknown field {f!r}")
    vals = ds.values(f)

    if kind in ("regex_match", "regex_not_match"):
        try:
            rx = re.compile(sel.get("pattern") or "")
        except re.error as e:
            raise SelectorError(f"bad regex: {e}") from e
        want = kind == "regex_match"
        return [k for k, v in vals if bool(rx.search(as_text(v))) == want]

    if kind == "value_in":
        targets = {as_text(x) for x in (sel.get("values") or [])}
        return [k for k, v in vals if as_text(v) in targets]

    if kind == "range_outside":
        lo, hi = sel.get("min"), sel.get("max")
        if lo is None and hi is None:
            raise SelectorError("range_outside needs min or max")
        out = []
        for k, v in vals:
            x = to_number(v)
            if x is not None and ((lo is not None and x < lo) or (hi is not None and x > hi)):
                out.append(k)
        return out

    if kind == "non_numeric":
        return [k for k, v in vals if as_text(v).strip() and to_number(v) is None]

    if kind == "json_type":
        from fmclean.profile import json_type
        flag = set(sel.get("values") or [])
        if not flag:
            raise SelectorError("json_type needs values (the JSON types to flag)")
        return [k for k, v in vals if json_type(v) in flag]

    if kind == "null_like":
        extra = {as_text(x).strip().lower() for x in (sel.get("values") or [])}
        inc_empty = bool(sel.get("include_empty"))
        out = []
        for k, v in vals:
            t = as_text(v).strip()
            if not t and not inc_empty:
                continue
            if is_null_like(v) or t.lower() in extra:
                out.append(k)
        return out

    if kind == "missing_key":
        if ds.is_array_field(f):
            raise SelectorError("missing_key only applies to non-array fields")
        have = ds.records_with(f)
        return [(r, f) for r in ds.records if r not in have]

    if kind == "compare_fields":
        other, op = sel.get("other_field") or "", sel.get("op")
        if other not in ds.fields or op not in OPS:
            raise SelectorError("compare_fields needs a known other_field and op")
        out = []
        for k, v in vals:
            p2 = _sibling(k[1], f, other)
            if p2 is None or (k[0], p2) not in ds.cells:
                continue
            a, b = _comparable(v), _comparable(ds.cells[(k[0], p2)])
            if a is not None and b is not None and OPS[op](a, b):
                out.append(k)
        return out

    if kind == "pattern_in":
        from fmclean.structure import pattern
        wanted = set(sel.get("values") or [])
        if not wanted:
            raise SelectorError("pattern_in needs values (the patterns to flag)")
        return [k for k, v in vals if as_text(v).strip() and pattern(as_text(v)) in wanted]

    if kind == "dependency_violation":
        from fmclean.structure import dependency_violations, scope_of
        other = sel.get("other_field") or ""
        if other not in ds.fields or other == f or scope_of(other) != scope_of(f):
            raise SelectorError("dependency_violation needs another field in the same record or array")
        return dependency_violations(ds, other, f, authority=sel.get("authority"))

    if kind == "duplicate_records":
        keys = sel.get("key_fields") or []
        if not keys or any(x not in ds.fields or ds.is_array_field(x) for x in keys):
            raise SelectorError("duplicate_records needs non-array key_fields")
        seen: dict[tuple, str] = {}
        out = []
        for r in ds.records:
            sig = tuple(as_text(ds.cells.get((r, x))).strip().casefold() for x in keys)
            if all(not s for s in sig):
                continue
            if sig in seen:
                out.append((r, RECORD_PATH))
            else:
                seen[sig] = r
        return out
    raise SelectorError(kind)


def _num(x) -> str:
    return "−∞/∞" if x is None else f"{x:.4g}"


def describe(sel: dict) -> str:
    k = sel.get("kind")
    f = sel.get("field")
    return {
        "regex_match": f"{f} matches /{sel.get('pattern')}/",
        "regex_not_match": f"{f} does not match /{sel.get('pattern')}/",
        "value_in": f"{f} in {sel.get('values')}",
        "range_outside": f"{f} outside [{_num(sel.get('min'))}, {_num(sel.get('max'))}]",
        "non_numeric": f"{f} is not a number",
        "json_type": f"{f} has JSON type {sel.get('values')}",
        "null_like": f"{f} is a placeholder for missing",
        "missing_key": f"{f} key is missing",
        "compare_fields": f"{f} {sel.get('op')} {sel.get('other_field')}",
        "duplicate_records": f"duplicate on {sel.get('key_fields')}",
        "pattern_in": f"{f} written as {sel.get('values')}",
        "dependency_violation": f"{f} differs from the usual value for the same {sel.get('other_field')}",
    }.get(k, str(sel))


__all__ = ["KINDS", "OPS", "SelectorError", "run_selector", "describe", "field_of"]
