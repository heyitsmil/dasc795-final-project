"""Create blank labelling sheets for the dev (or test) split of the real datasets.

One row per cell, sorted by field and then value, so identical values sit together and get the
same label. Fill `issue_type` (blank = no issue; several types separated by ';') and `note`.
See docs/labelling_guide.md. Never pre-fill these with model output.

  data/labels/petnames_<split>.csv
  data/labels/openfda_<split>.csv
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.datasets import DATA, load_split  # noqa: E402
from fmclean.profile import as_text  # noqa: E402
from fmclean.records import field_of  # noqa: E402

COLUMNS = ["record_id", "field", "path", "value", "context", "issue_type", "note"]


def context(name: str, ds, rid: str, path: str) -> str:
    """A little surrounding information the labeller needs."""
    if name == "petnames":
        return f"type={as_text(ds.cells.get((rid, 'what_kind_of_pet'))).strip()}"
    if "drug[" in path:
        prefix = path.split("]")[0] + "]"
        return f"drug={as_text(ds.cells.get((rid, prefix + '.medicinalproduct')))}"
    return ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--force", action="store_true", help="overwrite an existing sheet (loses labels!)")
    args = ap.parse_args()
    out_dir = DATA / "labels"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("petnames", "openfda"):
        path = out_dir / f"{name}_{args.split}.csv"
        if path.exists() and not args.force:
            print(f"skip {path} (exists; use --force to overwrite)")
            continue
        ds = load_split(name, args.split)
        rows = [{"record_id": r, "field": field_of(p), "path": p, "value": as_text(v),
                 "context": context(name, ds, r, p), "issue_type": "", "note": ""}
                for (r, p), v in ds.cells.items()]
        rows.sort(key=lambda x: (list(ds.fields).index(x["field"]), x["value"].strip().casefold(), x["record_id"]))
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(rows)
        print(f"{path}: {len(rows)} cells from {len(ds.records)} records")


if __name__ == "__main__":
    main()
