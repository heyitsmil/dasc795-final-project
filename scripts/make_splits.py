"""Split the real datasets into dev (FM selection + prompt work), test (final evaluation, used once)
and rest (unlabelled; full-dataset case study). Fixed seed, stratified, written to data/splits/.

  petnames:   stratified by pet type (dog / cat / other, after lowercasing and trimming)
  openfda:    stratified by number of drugs in the report (1 / 2-3 / 4+)
  benchmarks: (Raha: hospital, flights, beers, rayyan, movies) stratified by the number of erroneous
              cells in the row (0 / 1 / 2+), so dev and test have similar error rates; dev 300 / test 600 /
              rest. Hospital-JSON uses Hospital's split.

  python scripts/make_splits.py                    # all
  python scripts/make_splits.py --only hospital    # one dataset (others untouched)
"""
import argparse
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.datasets import BENCHMARKS, DATA, load_dataset  # noqa: E402
from eval.score import benchmark_diff  # noqa: E402

SEED = 795
SIZES = {"petnames": (150, 300), "openfda": (150, 300), **{b: (300, 600) for b in BENCHMARKS}}


def stratum(name: str, ds, rid: str) -> str:
    if name in BENCHMARKS:
        n = _errors_per_row(name).get(rid, 0)
        return "0" if n == 0 else "1" if n == 1 else "2+"
    if name == "petnames":
        t = str(ds.cells.get((rid, "what_kind_of_pet"), "")).strip().lower()
        return t if t in ("dog", "cat") else "other"
    n = len(ds.records[rid].get("patient", {}).get("drug", []))
    return "1" if n == 1 else "2-3" if n <= 3 else "4+"


def _errors_per_row(name: str) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for rid, _ in benchmark_diff(name):
        counts[rid] += 1
    return counts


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
    ap.add_argument("--only", nargs="*", choices=list(SIZES), help="datasets to (re)split (default: all)")
    args = ap.parse_args()
    out_dir = DATA / "splits"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in args.only or SIZES:
        rows = split(name, *SIZES[name])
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
