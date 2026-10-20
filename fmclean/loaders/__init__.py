"""Loaders turn each file format into the common Dataset representation."""
from __future__ import annotations

from pathlib import Path

from fmclean.records import Dataset

from .html import load_html
from .json_loader import load_json
from .tabular import load_tabular
from .text import load_text

_BY_SUFFIX = {
    ".csv": "tabular", ".tsv": "tabular", ".xlsx": "tabular", ".xls": "tabular",
    ".json": "json", ".jsonl": "json",
    ".html": "html", ".htm": "html",
    ".txt": "text", ".log": "text",
}


def detect_kind(path: str | Path) -> str:
    kind = _BY_SUFFIX.get(Path(path).suffix.lower())
    if not kind:
        raise ValueError(f"Unsupported file type: {path}")
    return kind


def load(path: str | Path, kind: str | None = None, **opts) -> Dataset:
    kind = kind or detect_kind(path)
    loader = {"tabular": load_tabular, "json": load_json, "html": load_html, "text": load_text}[kind]
    return loader(path, **opts)


__all__ = ["load", "detect_kind", "load_tabular", "load_json", "load_html", "load_text"]
