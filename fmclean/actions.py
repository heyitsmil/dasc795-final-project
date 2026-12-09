"""The cleaning operations. The FM picks one; Python applies it.

preview(): before and after for each affected cell; nothing changes yet.
apply():   a new copy of the data plus a log of the changes. The original is kept, so undo = keep the old copy.
export():  save the cleaned data as CSV or JSON.
"""
from __future__ import annotations

import copy
import csv
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fmclean.profile import as_text
from fmclean.records import RECORD_PATH, CellKey, Dataset, cell_id

FLAG = object()  # marker: the value stays as it is, but is flagged for the analyst


@dataclass
class Action:
    op: str
    mapping: list[dict] = field(default_factory=list)
    pattern: str | None = None
    replacement: str | None = None
    case: str | None = None
    cell_values: dict = field(default_factory=dict)  # cell id -> new value; filled in by Python only (dependency fixes)

    @classmethod
    def from_dict(cls, d: dict) -> "Action":
        return cls(op=d["op"], mapping=d.get("mapping") or [], pattern=d.get("pattern"),
                   replacement=d.get("replacement"), case=d.get("case"))


def _new_value(action: Action, value: Any) -> Any:
    text = as_text(value)
    op = action.op
    if op == "map_values":
        for m in action.mapping:
            if text == m.get("from"):
                return m.get("to")
        return value
    if op == "regex_replace":
        return re.sub(action.pattern or "", action.replacement or "", text)
    if op == "trim_whitespace":
        return re.sub(r"\s+", " ", text).strip()
    if op == "change_case":
        return {"lower": text.lower(), "upper": text.upper(), "title": text.title()}.get(action.case or "", text)
    if op == "set_null":
        return None
    if op == "extract_number":
        m = re.search(r"[+-]?\d+(\.\d+)?", text)
        return m.group(0) if m else None
    if op in ("flag_only", "drop_records"):
        return FLAG
    raise ValueError(f"unknown op {op}")


def _cell_value(action: Action, k: CellKey, value: Any) -> Any:
    return action.cell_values[cell_id(k)] if cell_id(k) in action.cell_values else _new_value(action, value)


def preview(ds: Dataset, cells: list[CellKey], action: Action, limit: int | None = None) -> list[dict]:
    rows = []
    for k in cells[:limit] if limit else cells:
        before = ds.cells.get(k) if k[1] != RECORD_PATH else f"record {k[0]}"
        after = _cell_value(action, k, before) if k[1] != RECORD_PATH else FLAG
        changed = after is not FLAG and after != before
        if after is FLAG:
            changed = action.op == "drop_records"
            after = "(removed)" if changed else "(flagged, unchanged)"
        rows.append({"id": cell_id(k), "before": before, "after": after, "changed": changed})
    return rows


@dataclass
class ChangeLog:
    entries: list[dict] = field(default_factory=list)
    flagged: set[CellKey] = field(default_factory=set)
    dropped_records: set[str] = field(default_factory=set)


def apply(ds: Dataset, approved: list[tuple[str, list[CellKey], Action]], log: ChangeLog | None = None) -> tuple[Dataset, ChangeLog]:
    """Apply the approved fixes. approved: (issue id, cells, action), in the order the analyst approved them."""
    log = log or ChangeLog()
    cells = dict(ds.cells)
    for issue_id, keys, action in approved:
        for k in keys:
            if k[1] == RECORD_PATH or action.op == "drop_records":
                if action.op == "drop_records":
                    log.dropped_records.add(k[0])
                    log.entries.append({"issue": issue_id, "id": cell_id(k), "op": "drop_records"})
                continue
            if k not in cells:
                continue
            new = _cell_value(action, k, cells[k])
            if new is FLAG:
                log.flagged.add(k)
                log.entries.append({"issue": issue_id, "id": cell_id(k), "op": "flag_only", "value": cells[k]})
            elif new != cells[k]:
                log.entries.append({"issue": issue_id, "id": cell_id(k), "op": action.op,
                                    "before": cells[k], "after": new})
                cells[k] = new
    return ds.with_cells(cells, log.dropped_records), log


# --------------------------------------------------------------------------- export
def _set_path(obj: Any, path: str, value: Any) -> None:
    parts = re.findall(r"[^.\[\]]+|\[\d+\]", path)
    for i, p in enumerate(parts):
        last = i == len(parts) - 1
        key: Any = int(p[1:-1]) if p.startswith("[") else p
        if last:
            obj[key] = value
        else:
            obj = obj[key]


def export(ds: Dataset, path: str | Path) -> Path:
    path = Path(path)
    if ds.kind in ("json",):
        out = []
        for rid, rec in ds.records.items():
            rec = copy.deepcopy(rec)
            for (r, p), v in ds.cells.items():
                if r == rid and p:
                    _set_path(rec, p, v)
            out.append(rec)
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
        return path
    fields = list(ds.fields)
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([ds.labels.get(f, f) for f in fields])
        for rid in ds.records:
            w.writerow([as_text(ds.cells.get((rid, f))) for f in fields])
    return path
