"""Split the real datasets into dev (FM selection + prompt work), test (final evaluation, used once)
and rest (unlabelled; full-dataset case study). Fixed seed, stratified, written to data/splits/.

  petnames: stratified by pet type (dog / cat / other, after lowercasing and trimming)
  openfda:  stratified by number of drugs in the report (1 / 2-3 / 4+)
"""
import argparse
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.datasets import DATA, load_dataset  # noqa: E402

SEED = 795


def stratum(name: str, ds, rid: str) -> str:
    if name == "petnames":
        t = str(ds.cells.get((rid, "what_kind_of_pet"), "")).strip().lower()
        return t if t in ("dog", "cat") else "other"
    n = len(ds.records[rid].get("patient", {}).get("drug", []))
    return "1" if n == 1 else "2-3" if n <= 3 else "4+"


def split(name: str, n_dev: int, n_test: int) -> list[dict]:
    ds = load_dataset(name)
    groups: dict[str, list[str]] = defaultdict(list)
    for rid in ds.records:
        groups[stratum(name, ds, rid)].append(rid)
    rng = random.Random(SEED)
    total = len(ds.records)
    rows = []
    for s, ids in sorted(groups.items()):
        rng.shuffle(ids)
        k_dev = round(n_dev * len(ids) / total)
        k_test = round(n_test * len(ids) / total)
        for i, rid in enumerate(ids):
            sp = "dev" if i < k_dev else "test" if i < k_dev + k_test else "rest"
            rows.append({"record_id": rid, "split": sp, "stratum": s})
    order = {rid: i for i, rid in enumerate(ds.records)}
    return sorted(rows, key=lambda r: order[r["record_id"]])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", type=int, default=150)
    ap.add_argument("--test", type=int, default=300)
    args = ap.parse_args()
    out_dir = DATA / "splits"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("petnames", "openfda"):
        rows = split(name, args.dev, args.test)
        with (out_dir / f"{name}.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["record_id", "split", "stratum"])
            w.writeheader()
            w.writerows(rows)
        counts = defaultdict(lambda: defaultdict(int))
        for r in rows:
            counts[r["split"]][r["stratum"]] += 1
        print(name, {s: dict(c) for s, c in counts.items()})


if __name__ == "__main__":
    main()
