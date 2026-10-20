"""Plain text -> Dataset. Each non-empty line (or each blank-line-separated block) is a record."""
from __future__ import annotations

from pathlib import Path

from fmclean.records import Dataset


def load_text(path: str | Path, unit: str = "line") -> Dataset:
    """unit: "line" (logs, address lists) or "block" (paragraph-separated entries)."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    parts = raw.split("\n\n") if unit == "block" else raw.splitlines()
    records, cells = {}, {}
    for part in parts:
        if not part.strip():
            continue
        rid = str(len(records) + 1)
        records[rid] = {"text": part}
        cells[(rid, "text")] = part  # unstripped: stray whitespace is an issue to find
    return Dataset(name=path.stem, kind="text", records=records, cells=cells,
                   meta={"source": str(path), "unit": unit})
