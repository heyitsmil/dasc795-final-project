"""HTML -> Dataset. If the page has tables, the largest table is loaded as tabular data;
otherwise each text block (paragraph, list item, heading) becomes a record."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from fmclean.records import Dataset

from .tabular import frame_to_dataset

_BLOCKS = ["p", "li", "h1", "h2", "h3", "h4", "td", "dd", "dt", "blockquote", "pre"]


def _tables(soup: BeautifulSoup) -> list[pd.DataFrame]:
    frames = []
    for table in soup.find_all("table"):
        rows = [[c.get_text(" ", strip=False) for c in tr.find_all(["th", "td"])] for tr in table.find_all("tr")]
        rows = [r for r in rows if r]
        if len(rows) < 2:
            continue
        width = max(len(r) for r in rows)
        rows = [r + [""] * (width - len(r)) for r in rows]
        frames.append(pd.DataFrame(rows[1:], columns=[h.strip() or f"col{i}" for i, h in enumerate(rows[0])]))
    return frames


def load_html(path: str | Path, prefer: str = "auto") -> Dataset:
    """prefer: "auto" (largest table if any, else text blocks), "table", or "text"."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    frames = _tables(soup) if prefer in ("auto", "table") else []
    if frames:
        df = max(frames, key=len)
        return frame_to_dataset(df, name=path.stem, kind="html",
                                meta={"source": str(path), "html_part": "table", "n_tables": len(frames)})

    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    records, cells = {}, {}
    for i, el in enumerate(soup.find_all(_BLOCKS), start=1):
        if el.find(_BLOCKS):  # skip containers; their children are records themselves
            continue
        text = el.decode_contents()  # keep inner markup: leftover tags/entities are issues to find
        if not el.get_text(strip=True):
            continue
        rid = str(len(records) + 1)
        records[rid] = {"tag": el.name, "text": text}
        cells[(rid, "tag")] = el.name
        cells[(rid, "text")] = text
    return Dataset(name=path.stem, kind="html", records=records, cells=cells,
                   meta={"source": str(path), "html_part": "text_blocks"})
