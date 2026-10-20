"""Ground truth loading and cell-level scoring.

A cell counts as found if any verified issue flags it, whatever the issue type; issue-type accuracy
is reported separately (share of found cells where a predicted type matches a gold type).

Issue types are split (fixed before any results) into SYNTACTIC ones that generic rules can catch and
SEMANTIC ones that need to know what the data means. Recall is reported for each group: the semantic
group is where an FM's prior knowledge should matter.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from eval.datasets import DATA, SPECS
from fmclean.records import CellKey

GOLD_FILES = {
    "injected_csv": DATA / "injected/vet_visits_csv_gold.csv",
    "injected_json": DATA / "injected/vet_visits_json_gold.csv",
    "debug": DATA / "injected/debug_gold.csv",
}


SYNTACTIC = {"missing_value", "disguised_missing", "whitespace_or_case", "typo_variant", "format_inconsistency",
             "type_mismatch", "outlier", "duplicate_record"}
SEMANTIC = {"synonym_variant", "invalid_domain_value", "misplaced_value", "imprecise_value", "unit_inconsistency",
            "cross_field_violation", "multiple_values", "structural_inconsistency", "other"}


class NotLabelled(Exception):
    pass


def load_gold(name: str, split: str = "dev") -> dict[CellKey, set[str]]:
    if SPECS[name]["gold"] == "injected":
        path = GOLD_FILES[name]
    else:
        path = DATA / "labels" / f"{name}_{split}.csv"
    if not path.exists():
        raise NotLabelled(f"{path} does not exist")
    gold: dict[CellKey, set[str]] = defaultdict(set)
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for t in (row.get("issue_type") or "").split(";"):
                if t.strip():
                    gold[(row["record_id"], row["path"])].add(t.strip())
    if not gold:
        raise NotLabelled(f"{path} has no labelled issues yet")
    return dict(gold)


def score(pred: dict[CellKey, set[str]], gold: dict[CellKey, set[str]]) -> dict:
    p, g = set(pred), set(gold)
    tp = p & g
    precision = len(tp) / len(p) if p else 0.0
    recall = len(tp) / len(g) if g else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    type_ok = sum(1 for c in tp if pred[c] & gold[c])
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c, types in gold.items():
        for t in types:
            by_type[t][1] += 1
            by_type[t][0] += c in p
    def group_recall(group: set[str]) -> float | None:
        cells = [c for c, types in gold.items() if types & group]
        return round(sum(c in p for c in cells) / len(cells), 4) if cells else None

    return {
        "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
        "recall_syntactic": group_recall(SYNTACTIC), "recall_semantic": group_recall(SEMANTIC),
        "tp": len(tp), "fp": len(p - g), "fn": len(g - p),
        "type_accuracy": round(type_ok / len(tp), 4) if tp else 0.0,
        "recall_by_type": {t: round(f / n, 3) for t, (f, n) in sorted(by_type.items())},
    }


def false_positives(pred: dict[CellKey, set[str]], gold: dict[CellKey, set[str]]) -> list[CellKey]:
    """For the manual check of 'false' positives that are real issues missing from the labels."""
    return sorted(set(pred) - set(gold))


def write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
