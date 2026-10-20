"""Deterministic profiling: the facts the FM interprets. Python counts; the FM never has to.

profile_field() builds the *targeted evidence* for one field: value shapes with counts,
top and rare values, placeholder-like values, numeric summary, whitespace/case variants,
type mix and key presence (JSON). Every example carries its cell id so the FM can cite it.
"""
from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict
from typing import Any

from fmclean.records import CellKey, Dataset, cell_id

NULL_LIKE = {
    "", "na", "n/a", "n.a.", "none", "null", "nil", "unk", "unknown", "-", "--", "---", "?", "??",
    "nan", "missing", "not available", "not applicable", "tbd", "0000-00-00", "00/00/0000",
}
_NUM = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")


def as_text(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def to_number(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    s = str(v).strip()
    return float(s) if _NUM.match(s) else None


def is_null_like(v: Any) -> bool:
    return v is None or (isinstance(v, list) and not v) or as_text(v).strip().lower() in NULL_LIKE


def shape(v: Any, max_len: int = 40) -> str:
    s = re.sub(r"[A-Za-z]+", "a", re.sub(r"\d+", "9", as_text(v)))
    s = s.replace("\t", "\\t").replace("\n", "\\n")
    if as_text(v) != as_text(v).strip():
        s = f"⟨{s}⟩"  # mark leading/trailing whitespace visibly
    return s if len(s) <= max_len else s[:max_len] + "…"


def json_type(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, list):
        return "array"
    return "string"


def _short(v: Any, n: int = 80) -> str:
    s = as_text(v)
    return s if len(s) <= n else s[:n] + "…"


def profile_field(ds: Dataset, f: str, n_examples: int = 2, n_top: int = 12, n_rare: int = 25,
                  n_shapes: int = 10) -> dict:
    vals = ds.values(f)
    texts = [(k, as_text(v)) for k, v in vals]
    by_value: dict[str, list[CellKey]] = defaultdict(list)
    for k, t in texts:
        by_value[t].append(k)
    counts = Counter({t: len(ks) for t, ks in by_value.items()})

    def ex(keys: list[CellKey]) -> list[str]:
        return [cell_id(k) for k in keys[:n_examples]]

    shapes: dict[str, list[CellKey]] = defaultdict(list)
    for k, v in vals:
        shapes[shape(v)].append(k)

    prof: dict[str, Any] = {
        "field": f,
        "label": ds.labels.get(f, f),
        "n_values": len(vals),
        "n_unique": len(counts),
        "n_empty": sum(1 for _, t in texts if not t.strip()),
        "top_values": [
            {"value": _short(t), "count": c, "examples": ex(by_value[t])} for t, c in counts.most_common(n_top)
        ],
        "shapes": [
            {"shape": s, "count": len(ks), "examples": [{"id": cell_id(k), "value": _short(ds.cells[k])}
                                                        for k in ks[:n_examples]]}
            for s, ks in sorted(shapes.items(), key=lambda x: -len(x[1]))[:n_shapes]
        ],
    }
    if len(shapes) > n_shapes:
        prof["other_shapes"] = {"n_shapes": len(shapes) - n_shapes,
                                "n_values": sum(len(ks) for _, ks in sorted(shapes.items(), key=lambda x: -len(x[1]))[n_shapes:])}

    rare = [t for t, c in counts.items() if c == 1 and t.strip()]
    if len(counts) > n_top:
        prof["rare_values"] = [{"value": _short(t), "id": cell_id(by_value[t][0])} for t in rare[:n_rare]]
        prof["n_rare_values"] = len(rare)

    placeholders = {t: by_value[t] for t in counts if t.strip() and is_null_like(t)}
    if placeholders:
        prof["placeholder_like"] = [{"value": t, "count": len(ks), "examples": ex(ks)} for t, ks in placeholders.items()]

    ws = [k for k, t in texts if t != t.strip() or "  " in t]
    if ws:
        prof["whitespace_issues"] = {"count": len(ws), "examples": [{"id": cell_id(k), "value": repr(as_text(ds.cells[k]))}
                                                                   for k in ws[:3]]}

    groups: dict[str, list[str]] = defaultdict(list)
    for t in counts:
        groups[re.sub(r"\s+", " ", t.strip().casefold())].append(t)
    variants = [g for g in groups.values() if len(g) > 1]
    if variants:
        prof["case_or_space_variants"] = [
            [{"value": _short(t), "count": counts[t], "example": cell_id(by_value[t][0])} for t in g]
            for g in sorted(variants, key=lambda g: -sum(counts[t] for t in g))[:10]
        ]

    nums = [(k, to_number(v)) for k, v in vals]
    numeric = [(k, x) for k, x in nums if x is not None]
    non_empty = [t for _, t in texts if t.strip()]
    if non_empty and len(numeric) / len(non_empty) >= 0.5:
        xs = sorted(x for _, x in numeric)
        q1, med, q3 = (statistics.quantiles(xs, n=4) if len(xs) >= 4 else (xs[0], statistics.median(xs), xs[-1]))
        iqr = q3 - q1
        lo, hi = q1 - 3 * iqr, q3 + 3 * iqr
        far = sorted([(k, x) for k, x in numeric if x < lo or x > hi], key=lambda kx: -abs(kx[1] - med))
        prof["numeric"] = {
            "share_numeric": round(len(numeric) / len(non_empty), 3),
            "min": xs[0], "q1": q1, "median": med, "q3": q3, "max": xs[-1],
            "far_outside_3iqr": [{"id": cell_id(k), "value": x} for k, x in far[:10]],
            "n_far_outside_3iqr": len(far),
            "non_numeric_examples": [{"id": cell_id(k), "value": _short(ds.cells[k])}
                                     for k, x in nums if x is None and as_text(ds.cells[k]).strip()][:10],
        }

    if ds.kind == "json":
        types = Counter(json_type(v) for _, v in vals)
        prof["json_types"] = dict(types)
        if not ds.is_array_field(f):
            present = len(ds.records_with(f))
            prof["present_in_records"] = f"{present}/{len(ds.records)}"
            missing = [r for r in ds.records if r not in ds.records_with(f)]
            if missing:
                prof["records_missing_key"] = missing[:5]
        if len(types) > 1:
            minority = min(types, key=types.get)
            prof["type_minority_examples"] = [{"id": cell_id(k), "value": _short(v)} for k, v in vals
                                              if json_type(v) == minority][:5]

    lengths = [len(t) for _, t in texts if t]
    if lengths:
        prof["length"] = {"min": min(lengths), "median": statistics.median(lengths), "max": max(lengths)}
    return prof


def profile_dataset(ds: Dataset, **kw) -> dict:
    return {
        "dataset": ds.name,
        "kind": ds.kind,
        "n_records": len(ds.records),
        "fields": {f: profile_field(ds, f, **kw) for f in ds.fields},
    }


def overview(ds: Dataset, n_values: int = 6, n_shapes: int = 4) -> list[dict]:
    """A compact per-field summary for Stage A (semantic profiling)."""
    out = []
    for f in ds.fields:
        p = profile_field(ds, f, n_examples=1, n_top=n_values, n_rare=0, n_shapes=n_shapes)
        item = {
            "field": f,
            "label": p["label"],
            "n_values": p["n_values"],
            "n_unique": p["n_unique"],
            "n_empty": p["n_empty"],
            "top_values": [f'{v["value"]} ({v["count"]})' for v in p["top_values"]],
            "shapes": [f'{s["shape"]} ({s["count"]})' for s in p["shapes"]],
        }
        for key in ("numeric", "json_types", "present_in_records"):
            if key in p:
                item[key] = ({k: p[key][k] for k in ("share_numeric", "min", "median", "max")}
                             if key == "numeric" else p[key])
        out.append(item)
    return out
