"""JSON / JSON Lines -> Dataset. Each top-level object is a record; nested values become paths
like "patient.drug[1].medicinalproduct". Value types are kept as they are (a number stored as text is an
issue to find)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

from fmclean.records import Dataset, field_of


def iter_leaves(obj: Any, prefix: str = "") -> Iterator[tuple[str, Any]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from iter_leaves(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(obj, list):
        if not obj:
            yield prefix, []
        for i, v in enumerate(obj):
            yield from iter_leaves(v, f"{prefix}[{i}]")
    else:
        yield prefix, obj


def _records(data: Any, records_key: str | None) -> list[Any]:
    if records_key:
        for part in records_key.split("."):
            data = data[part]
    if isinstance(data, dict):  # a single object, or a dict of records
        return list(data.values()) if all(isinstance(v, dict) for v in data.values()) else [data]
    return list(data)


def load_json(path: str | Path, records_key: str | None = None, id_key: str | None = None,
              keep_fields: list[str] | None = None) -> Dataset:
    """records_key: where the record list lives (e.g. "results" for openFDA).
    id_key: field used as record id (default: position, 1-based).
    keep_fields: optional list of field patterns to keep (e.g. "patient.drug[].medicinalproduct")."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".jsonl":
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        data = json.loads(text)
    keep = set(keep_fields) if keep_fields else None

    records, cells = {}, {}
    for i, rec in enumerate(_records(data, records_key), start=1):
        rid = str(rec.get(id_key)) if id_key and isinstance(rec, dict) and rec.get(id_key) is not None else str(i)
        if rid in records:
            rid = f"{rid}#{i}"
        records[rid] = rec
        for p, v in iter_leaves(rec):
            if keep is None or field_of(p) in keep:
                cells[(rid, p)] = v
    return Dataset(name=path.stem, kind="json", records=records, cells=cells,
                   meta={"source": str(path), "records_key": records_key, "id_key": id_key,
                         "keep_fields": keep_fields})
