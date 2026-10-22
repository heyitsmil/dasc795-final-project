"""Ground truth loading and cell-level scoring.

Three kinds of ground truth (SPECS[name]["gold"]):
  labels     hand-labelled sheets, data/labels/<name>_<split>.csv
  injected   the injector's exact log of every error (data/injected/*_gold.csv)
  benchmark  a dirty/clean pair (Raha benchmark, Hospital-JSON): a cell is an issue where the dirty value
             differs from the clean one, compared as strings (CSV quoting removed by the parser, whitespace
             kept). Benchmarks don't say what kind of error a cell has; only two kinds are decidable
             mechanically (missing_value: dirty empty, clean not; whitespace_or_case: equal after
             case-folding and collapsing spaces), every other cell is typed UNTYPED and counts in neither
             the syntactic nor the semantic recall.

A cell counts as found if any verified issue flags it, whatever the issue type; issue-type accuracy
is reported separately (share of found cells where a predicted type matches a gold type).

Issue types are split (fixed before any results) into SYNTACTIC ones that generic rules can catch and
SEMANTIC ones that need to know what the data means. Recall is reported for each group: the semantic
group is where an FM's prior knowledge should matter.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from eval.datasets import DATA, SPECS, load_clean, load_dataset, split_ids
from fmclean.profile import as_text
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
UNTYPED = "unclassified"  # benchmark cells whose kind of error isn't known


class NotLabelled(Exception):
    pass


def benchmark_type(dirty: str, clean: str) -> str:
    if not dirty.strip() and clean.strip():
        return "missing_value"
    if " ".join(dirty.split()).casefold() == " ".join(clean.split()).casefold():
        return "whitespace_or_case"
    return UNTYPED


@lru_cache(maxsize=None)
def benchmark_diff(name: str) -> dict[CellKey, tuple[str, str]]:
    """Every cell (all records) whose dirty value differs from the clean one -> (dirty, clean)."""
    dirty, clean = load_dataset(name), load_clean(name)
    if set(dirty.records) != set(clean.records):
        raise ValueError(f"{name}: dirty and clean files have different records")
    clean_cells = clean.cells
    if dirty.kind == "tabular":  # headers differ between the files: match columns by position
        d_cols, c_cols = list(dirty.meta["columns"]), list(clean.meta["columns"])
        if len(d_cols) != len(c_cols):
            raise ValueError(f"{name}: dirty has {len(d_cols)} columns, clean {len(c_cols)}")
        rename = dict(zip(c_cols, d_cols))
        clean_cells = {(r, rename[p]): v for (r, p), v in clean.cells.items()}
    diff = {}
    for key in dirty.cells.keys() | clean_cells.keys():
        d, c = as_text(dirty.cells.get(key)), as_text(clean_cells.get(key))
        if d != c:
            diff[key] = (d, c)
    return diff


def benchmark_gold(name: str, split: str | None = None) -> dict[CellKey, set[str]]:
    keep = set(split_ids(name, split)) if split else None
    return {k: {benchmark_type(d, c)} for k, (d, c) in benchmark_diff(name).items() if keep is None or k[0] in keep}


def load_gold(name: str, split: str = "dev") -> dict[CellKey, set[str]]:
    kind = SPECS[name]["gold"]
    if kind == "benchmark":
        return benchmark_gold(name, split)
    if kind == "grouping":
        raise NotLabelled(f"{name} is scored for category grouping only (eval/grouping.py)")
    if kind == "injected":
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


def score(pred: dict[CellKey, set[str]], gold: dict[CellKey, set[str]], n_cells: int | None = None) -> dict:
    """Cell-level scores. n_cells (all values judged) is needed for accuracy = (TP + TN) / n_cells; accuracy
    is reported but inflated when most values are correct, so F1 ranks the models."""
    p, g = set(pred), set(gold)
    tp = p & g
    precision = len(tp) / len(p) if p else 0.0
    recall = len(tp) / len(g) if g else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    typed = [c for c in tp if gold[c] - {UNTYPED}]  # type accuracy only where the gold type is known
    type_ok = sum(1 for c in typed if pred[c] & gold[c])
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c, types in gold.items():
        for t in types:
            by_type[t][1] += 1
            by_type[t][0] += c in p
    def group_recall(group: set[str]) -> float | None:
        cells = [c for c, types in gold.items() if types & group]
        return round(sum(c in p for c in cells) / len(cells), 4) if cells else None

    accuracy = None
    if n_cells:
        n = max(n_cells, len(p | g))
        accuracy = round((n - len(p - g) - len(g - p)) / n, 4)
    return {
        "accuracy": accuracy, "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
        "recall_syntactic": group_recall(SYNTACTIC), "recall_semantic": group_recall(SEMANTIC),
        "tp": len(tp), "fp": len(p - g), "fn": len(g - p),
        "type_accuracy": round(type_ok / len(typed), 4) if typed else None,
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
