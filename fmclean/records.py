"""The common representation every loader produces: records -> fields -> values.

A *cell* is one value, addressed by (record_id, path):
  - tabular:  ("6", "pets_age")
  - JSON:     ("10003307", "patient.drug[1].medicinalproduct")
A *field* is the path with array indices removed ("patient.drug[].medicinalproduct"),
so all values that mean the same thing are profiled together.

Cell ids shown to the FM are "<record_id>:<path>". Record-level cells (duplicates)
use the path "*".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

CellKey = tuple[str, str]  # (record_id, path)
RECORD_PATH = "*"
_INDEX = re.compile(r"\[\d+\]")


def field_of(path: str) -> str:
    return _INDEX.sub("[]", path)


def cell_id(key: CellKey) -> str:
    return f"{key[0]}:{key[1]}"


def parse_cell_id(text: str) -> CellKey | None:
    rid, sep, path = str(text).strip().partition(":")
    return (rid, path) if sep and rid and path else None


def slugify(label: str, max_words: int = 4) -> str:
    words = re.findall(r"[a-z0-9]+", label.lower().replace("'", ""))
    return "_".join(words[:max_words]) or "field"


@dataclass
class Dataset:
    name: str
    kind: str  # tabular | json | html | text
    records: dict[str, Any]  # record_id -> original row dict / JSON object
    cells: dict[CellKey, Any]  # every leaf value, in record order
    labels: dict[str, str] = field(default_factory=dict)  # field -> human label (e.g. survey question)
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.fields: dict[str, list[CellKey]] = {}
        for key in self.cells:
            self.fields.setdefault(field_of(key[1]), []).append(key)
        for f in self.fields:
            self.labels.setdefault(f, f)

    @property
    def record_ids(self) -> list[str]:
        return list(self.records)

    def values(self, f: str) -> list[tuple[CellKey, Any]]:
        return [(k, self.cells[k]) for k in self.fields.get(f, [])]

    def records_with(self, f: str) -> set[str]:
        return {k[0] for k in self.fields.get(f, [])}

    def is_array_field(self, f: str) -> bool:
        return "[]" in f

    def subset(self, record_ids: list[str] | set[str], name: str | None = None) -> "Dataset":
        keep = set(record_ids)
        return Dataset(
            name=name or self.name,
            kind=self.kind,
            records={r: v for r, v in self.records.items() if r in keep},
            cells={k: v for k, v in self.cells.items() if k[0] in keep},
            labels=dict(self.labels),
            meta=dict(self.meta),
        )

    def with_cells(self, cells: dict[CellKey, Any], dropped_records: set[str] = frozenset()) -> "Dataset":
        """A copy with replaced cell values (used by the action executor)."""
        return Dataset(
            name=self.name,
            kind=self.kind,
            records={r: v for r, v in self.records.items() if r not in dropped_records},
            cells={k: v for k, v in cells.items() if k[0] not in dropped_records},
            labels=dict(self.labels),
            meta=dict(self.meta),
        )
