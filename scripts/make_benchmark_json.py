"""Turn the Raha Hospital benchmark (dirty and clean) into nested JSON records with the same record ids.

    python scripts/make_benchmark_json.py    # -> data/benchmark/hospital_dirty.json, hospital_clean.json
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.datasets import DATA, RAHA  # noqa: E402

# The nested path of each Hospital column, in column order.
HOSPITAL_LAYOUT = [
    "index", "provider.number", "provider.name",
    "provider.address.line_1", "provider.address.line_2", "provider.address.line_3",
    "provider.address.city", "provider.address.state", "provider.address.zip", "provider.address.county",
    "provider.phone", "provider.type", "provider.owner", "provider.emergency_service",
    "measure.condition", "measure.code", "measure.name", "measure.score", "measure.sample",
    "measure.state_average",
]


def nest(values: list[str], layout: list[str]) -> dict:
    rec: dict = {}
    for path, v in zip(layout, values):
        *parents, leaf = path.split(".")
        node = rec
        for p in parents:
            node = node.setdefault(p, {})
        node[leaf] = v
    return rec


def convert(csv_path: Path, layout: list[str]) -> list[dict]:
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False, engine="python", encoding_errors="replace")
    if len(df.columns) != len(layout):
        raise ValueError(f"{csv_path}: {len(df.columns)} columns, layout has {len(layout)}")
    records = []
    for i, row in enumerate(df.itertuples(index=False), start=1):
        rec = nest([str(v) for v in row], layout)
        if rec["index"] != str(i):
            raise ValueError(f"{csv_path}: row {i} has index {rec['index']!r}; record ids must be row numbers")
        records.append(rec)
    return records


def main() -> None:
    out = DATA / "benchmark"
    out.mkdir(parents=True, exist_ok=True)
    for version in ("dirty", "clean"):
        records = convert(RAHA / "hospital" / f"{version}.csv", HOSPITAL_LAYOUT)
        path = out / f"hospital_{version}.json"
        path.write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{path}: {len(records)} records")


if __name__ == "__main__":
    main()
