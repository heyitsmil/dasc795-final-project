"""'Check what is flagged' for data without ground truth (pet names): precision only.

Instead of labelling every cell, the analyst judges only the cells that some configuration flagged.
After the runs (eval/run_selection.py writes every flagged cell into runs/<config>/<dataset>/run<k>.json):

  python -m eval.check_sheet make --dataset petnames      # union of flagged cells -> sheet to judge
  python -m eval.check_sheet score --dataset petnames     # precision per configuration

The sheet (data/labels/<dataset>_<split>_check.csv) is blind: it shows the cell, its value and a little
context, sorted by field and value, never which configuration flagged it or what issue it reported. Fill
`correct` with yes (a real issue) or no. Re-running `make` after more runs keeps every judgement already
made and adds the new cells. Which configuration flagged which cell is kept apart in
eval/results/<dataset>_<split>_flagged_by.csv.

Precision of a configuration = yes / (yes + no) over the cells it flagged (union of its runs), with the
share of its cells judged so far. Recall can't be measured this way (cells nobody flagged are never seen).
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from eval.datasets import DATA, ROOT, load_split
from eval.score import write_rows
from fmclean.profile import as_text
from fmclean.records import field_of, parse_cell_id

RUNS = ROOT / "eval" / "results" / "runs"
COLUMNS = ["record_id", "field", "path", "value", "context", "correct", "note"]
YES, NO = {"yes", "y"}, {"no", "n"}


def sheet_path(name: str, split: str) -> Path:
    return DATA / "labels" / f"{name}_{split}_check.csv"


def flagged_by(name: str, split: str, runs_dir: Path = RUNS) -> dict[tuple, dict[str, int]]:
    """cell -> {config dir: number of runs that flagged it}, for runs on this dataset split."""
    out: dict[tuple, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for f in sorted(Path(runs_dir).glob(f"*/{name}/run*.json")):
        data = json.loads(f.read_text())
        if data.get("dataset") != f"{name}_{split}" or "flagged" not in data:
            continue
        for cid in data["flagged"]:
            key = parse_cell_id(cid)
            if key:
                out[key][f.parent.parent.name] += 1
    return {k: dict(v) for k, v in out.items()}


def context(ds, rid: str) -> str:
    """The other values of the record, so the checker sees the cell in its row."""
    return "; ".join(f"{p}={as_text(v)}" for (r, p), v in ds.cells.items() if r == rid)[:300]


def read_sheet(path: Path) -> dict[tuple, dict]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {(r["record_id"], r["path"]): r for r in csv.DictReader(fh)}


def make(name: str, split: str = "dev", runs_dir: Path = RUNS, sheet: Path | None = None,
         by_path: Path | None = None) -> Path:
    sheet = sheet or sheet_path(name, split)
    ds = load_split(name, split)
    by = flagged_by(name, split, runs_dir)
    rows = read_sheet(sheet)  # keep earlier judgements
    for (rid, p) in by:
        if (rid, p) not in rows and (rid, p) in ds.cells:
            rows[(rid, p)] = {"record_id": rid, "field": field_of(p), "path": p, "value": as_text(ds.cells[(rid, p)]),
                              "context": context(ds, rid), "correct": "", "note": ""}
    fields = list(ds.fields)
    ordered = sorted(rows.values(), key=lambda r: (fields.index(r["field"]) if r["field"] in fields else len(fields),
                                                   r["value"].strip().casefold(), r["record_id"]))
    sheet.parent.mkdir(parents=True, exist_ok=True)
    with sheet.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in COLUMNS} for r in ordered)
    write_rows(by_path or ROOT / "eval" / "results" / f"{name}_{split}_flagged_by.csv",
               [{"record_id": r, "path": p, "configs": json.dumps(c)} for (r, p), c in sorted(by.items())])
    return sheet


def score_sheet(name: str, split: str = "dev", runs_dir: Path = RUNS, sheet: Path | None = None) -> list[dict]:
    judged = {k: r["correct"].strip().lower() for k, r in read_sheet(sheet or sheet_path(name, split)).items()}
    cells_of: dict[str, set] = defaultdict(set)
    for cell, configs in flagged_by(name, split, runs_dir).items():
        for cfg in configs:
            cells_of[cfg].add(cell)
    rows = []
    for cfg, cells in sorted(cells_of.items()):
        yes = sum(judged.get(c) in YES for c in cells)
        no = sum(judged.get(c) in NO for c in cells)
        rows.append({"config": cfg, "flagged": len(cells), "judged": yes + no, "yes": yes, "no": no,
                     "precision": round(yes / (yes + no), 4) if yes + no else None,
                     "judged_share": round((yes + no) / len(cells), 4) if cells else None})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["make", "score"])
    ap.add_argument("--dataset", default="petnames")
    ap.add_argument("--split", default="dev")
    args = ap.parse_args()
    if args.action == "make":
        path = make(args.dataset, args.split)
        print(f"{path}: {len(read_sheet(path))} flagged cells to check")
        return
    rows = score_sheet(args.dataset, args.split)
    if not rows:
        print("no runs with flagged cells for this dataset split (run eval.run_selection first)")
    for r in rows:
        print(f"{r['config']:<36} flagged={r['flagged']:>5} judged={r['judged']:>5} precision={r['precision']}")
    write_rows(ROOT / "eval" / "results" / f"{args.dataset}_{args.split}_check_scores.csv", rows)


if __name__ == "__main__":
    main()
