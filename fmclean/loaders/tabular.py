"""CSV / TSV / Excel -> Dataset. Every value is kept as the raw string; empty cells stay as ""."""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from fmclean.records import Dataset, slugify


def _unique_slugs(headers: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for h in headers:
        s = slugify(h)
        seen[s] = seen.get(s, 0) + 1
        out.append(s if seen[s] == 1 else f"{s}_{seen[s]}")
    return out


def frame_to_dataset(df: pd.DataFrame, name: str, kind: str = "tabular", id_column: str | None = None,
                     meta: dict | None = None) -> Dataset:
    headers = [str(c) for c in df.columns]
    slugs = _unique_slugs(headers)
    records, cells = {}, {}
    for i, row in enumerate(df.itertuples(index=False), start=1):
        values = ["" if pd.isna(v) else str(v) for v in row]
        rid = str(values[headers.index(id_column)]) if id_column else str(i)
        records[rid] = dict(zip(headers, values))
        for slug, value in zip(slugs, values):
            cells[(rid, slug)] = value
    return Dataset(name=name, kind=kind, records=records, cells=cells,
                   labels=dict(zip(slugs, headers)),
                   meta={"columns": dict(zip(slugs, headers)), **(meta or {})})


def _delimiter(path: Path) -> str:
    """The column separator, chosen from , ; tab and | only (pandas' own guess can pick a letter, e.g. the
    "w" of a single column called "when")."""
    sample = path.read_text(encoding="utf-8", errors="replace")[:20000]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def load_tabular(path: str | Path, id_column: str | None = None, sheet: int | str = 0) -> Dataset:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, sheet_name=sheet, dtype=str, keep_default_na=False)
    else:
        sep = "\t" if suffix == ".tsv" else _delimiter(path)
        # keep_default_na=False: "NA", "null" etc. are data the FM should see, not silently converted
        df = pd.read_csv(path, sep=sep, dtype=str, keep_default_na=False, engine="python",
                         encoding_errors="replace")
    return frame_to_dataset(df, name=path.stem, id_column=id_column, meta={"source": str(path)})
