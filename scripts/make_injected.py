"""Generate the injected datasets (exact ground truth):

  data/injected/vet_visits_dirty.csv   + vet_visits_csv_gold.csv    (300 visits, ~6% of cells dirty)
  data/injected/vet_visits_dirty.json  + vet_visits_json_gold.csv   (same clean visits, independent errors)
  data/injected/debug_dirty.csv        + debug_gold.csv             (50 visits, every issue type at least twice)
  data/injected/vet_visits_clean.csv                                 (the clean source, for reference)
"""
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.datasets import DATA  # noqa: E402
from eval.inject import FIELD_TYPES, inject, make_clean, write  # noqa: E402


def main() -> None:
    out = DATA / "injected"
    out.mkdir(parents=True, exist_ok=True)
    clean = make_clean(300, seed=795)
    with (out / "vet_visits_clean.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(FIELD_TYPES))
        w.writeheader()
        w.writerows(clean)

    for fmt, seed in (("csv", 1), ("json", 2)):
        recs, gold = inject(clean, rate=0.06, seed=seed, fmt=fmt)
        write(recs, gold, out / f"vet_visits_dirty.{fmt}", out / f"vet_visits_{fmt}_gold.csv", fmt)
        print(f"vet_visits {fmt}: {len(recs)} records, {len(gold)} gold issues",
              dict(Counter(g["issue_type"] for g in gold)))

    debug_clean = make_clean(50, seed=7950)
    recs, gold = inject(debug_clean, rate=0.15, seed=3, fmt="csv", min_per_type=2, n_duplicates=2)
    write(recs, gold, out / "debug_dirty.csv", out / "debug_gold.csv", "csv")
    print(f"debug: {len(recs)} records, {len(gold)} gold issues", dict(Counter(g["issue_type"] for g in gold)))


if __name__ == "__main__":
    main()
