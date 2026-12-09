"""Scoring category grouping (used by run_selection and run_standardize).

The correct groups come from the injector's log (injected data) or from FDA's standard drug name
(openFDA). A changed cell counts as recovered if it lands in the category of its clean value.
Results are split into syntactic variants (typos, case) and semantic ones (synonyms, abbreviations).
"""
from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict

import re

from eval.score import GOLD_FILES
from fmclean.baseline import _edit1
from fmclean.fm.client import FMClient, FMResult
from fmclean.profile import as_text
from fmclean.standardize import map_all, norm_key, propose

INJECTED_FIELDS = {"injected_csv": ["species", "breed", "clinic", "state"],
                   "injected_json": ["pet.species", "pet.breed", "clinic", "owner.state"]}
# openFDA: field -> path of its standard name (relative to the field's parent object).
SILVER_FIELDS = {"openfda_grouping": {"patient.drug[].medicinalproduct": "openfda.generic_name"}}
GROUPING_FIELDS = {**INJECTED_FIELDS, **{n: list(f) for n, f in SILVER_FIELDS.items()}}
UNRECOVERABLE = {"missing_value", "disguised_missing", "invalid_domain_value"}
SYNTACTIC_VARIANTS = {"typo_variant", "whitespace_or_case"}
SEMANTIC_VARIANTS = {"synonym_variant", "format_inconsistency", "misplaced_value"}


def injected_truth(name: str, ds, f: str) -> tuple[dict[tuple, str | None], dict[tuple, str]]:
    """(cell -> the clean value it belongs with, or None when it can't be known and should go to unknown;
    cell -> injected error type, for changed cells that can be recovered).
    """
    gold = {}
    with GOLD_FILES[name].open() as fh:
        for r in csv.DictReader(fh):
            gold[(r["record_id"], r["path"])] = r
    truth, altered = {}, {}
    for key, v in ds.values(f):
        if not as_text(v).strip():
            continue
        g = gold.get(key)
        truth[key] = None if g and g["issue_type"] in UNRECOVERABLE else (g["clean"] if g else as_text(v))
        if g and g["issue_type"] not in UNRECOVERABLE:
            altered[key] = g["issue_type"]
    return truth, altered


def _resolve(obj, path: str):
    """Follow a path like "patient.drug[3].openfda" into a record; None if it isn't there."""
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if part.startswith("["):
            i = int(part[1:-1])
            obj = obj[i] if isinstance(obj, list) and i < len(obj) else None
        else:
            obj = obj.get(part) if isinstance(obj, dict) else None
        if obj is None:
            return None
    return obj


def variant_kind(value: str, reference: str) -> str:
    a, b = norm_key(value), norm_key(reference)
    if a == b:
        return "whitespace_or_case"
    return "typo_variant" if _edit1(a, b) else "synonym_variant"


def silver_truth(name: str, ds, f: str) -> tuple[dict[tuple, str], dict[tuple, str]]:
    """(cell -> standard name, cell -> variant kind for cells that aren't their group's reference spelling)."""
    rel = SILVER_FIELDS[name][f]
    truth: dict[tuple, str] = {}
    for key, v in ds.values(f):
        if not as_text(v).strip():
            continue
        names = _resolve(ds.records[key[0]], key[1].rsplit(".", 1)[0] + "." + rel)
        names = [names] if isinstance(names, str) else names or []
        if len(names) == 1:
            truth[key] = names[0]
    spellings: dict[str, Counter] = defaultdict(Counter)
    for c, t in truth.items():
        spellings[t][as_text(ds.cells[c])] += 1
    reference = {t: min(cnt, key=lambda s: (-cnt[s], s)) for t, cnt in spellings.items()}
    altered = {c: variant_kind(as_text(ds.cells[c]), reference[t]) for c, t in truth.items()
               if as_text(ds.cells[c]) != reference[t]}
    return truth, altered


def grouping_truth(name: str, ds, f: str) -> tuple[dict[tuple, str | None], dict[tuple, str]]:
    return silver_truth(name, ds, f) if name in SILVER_FIELDS else injected_truth(name, ds, f)


def recovery_hits(pred: dict, truth: dict, unknown_label: str, altered: dict) -> dict[str, list[int]]:
    """error type -> [recovered, total] for changed cells. A cell is recovered when it lands in the category
    that holds the unchanged cells of its clean value (and that category isn't the unknown label).
    """
    home: dict[str, Counter] = defaultdict(Counter)
    for c, t in truth.items():
        if t is not None and c not in altered:
            home[t][pred[c]] += 1
    homes = {t: cnt.most_common(1)[0][0] for t, cnt in home.items()}
    hits: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c, kind in altered.items():
        h = homes.get(truth[c])
        hits[kind][0] += int(h is not None and pred[c] == h and pred[c] != unknown_label)
        hits[kind][1] += 1
    return dict(hits)


def grouping_correct(pred: dict, truth: dict, unknown_label: str) -> tuple[int, int]:
    """(correct, total) over cells with a known group. A cell is correct when its category is the one most of
    its group went to, that category mostly holds its own group (different things not merged), and it isn't
    the unknown label.
    """
    known = {c: t for c, t in truth.items() if t is not None}
    by_group: dict[str, Counter] = defaultdict(Counter)
    by_cat: dict[str, Counter] = defaultdict(Counter)
    for c, t in known.items():
        by_group[t][pred[c]] += 1
        by_cat[pred[c]][t] += 1
    home = {t: cnt.most_common(1)[0][0] for t, cnt in by_group.items()}
    major = {cat: cnt.most_common(1)[0][0] for cat, cnt in by_cat.items()}
    ok = sum(1 for c, t in known.items()
             if pred[c] == home[t] and major.get(pred[c]) == t and pred[c] != unknown_label)
    return ok, len(known)


def _rate(hits: dict[str, list[int]], kinds: set[str] | None = None) -> float | None:
    sel = [v for k, v in hits.items() if kinds is None or k in kinds]
    total = sum(t for _, t in sel)
    return round(sum(h for h, _ in sel) / total, 4) if total else None


def cluster_scores(pred: dict, truth: dict, unknown_label: str, altered: dict | None = None) -> dict:
    known = {c: t for c, t in truth.items() if t is not None}
    n = len(known)
    by_pred: dict[str, Counter] = defaultdict(Counter)
    by_true: dict[str, Counter] = defaultdict(Counter)
    for c, t in known.items():
        by_pred[pred[c]][t] += 1
        by_true[t][pred[c]] += 1
    purity = sum(cnt.most_common(1)[0][1] for cat, cnt in by_pred.items() if cat != unknown_label) / n if n else 0
    completeness = sum(cnt.most_common(1)[0][1] for cnt in by_true.values()) / n if n else 0
    f1 = 2 * purity * completeness / (purity + completeness) if purity + completeness else 0
    unrec = [c for c, t in truth.items() if t is None]
    hits = recovery_hits(pred, truth, unknown_label, altered or {})
    return {
        "recovery": _rate(hits),
        **{f"recovery_{k}": round(h / t, 3) for k, (h, t) in sorted(hits.items())},
        "purity": round(purity, 4), "completeness": round(completeness, 4), "cluster_f1": round(f1, 4),
        "unknown_rate": round(sum(pred[c] == unknown_label for c in unrec) / len(unrec), 4) if unrec else None,
        "n_cells": n, "n_true_values": len(by_true), "n_categories": len(by_pred),
    }


def evaluate_grouping(name: str, ds, client: FMClient, knowledge: str | None = None,
                      run: int = 0) -> tuple[dict, list[FMResult]]:
    """Group every category field of a dataset with known groups; recovery is summed over its fields."""
    pooled: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    unk, unk_total, cluster_f1s, calls = 0, 0, [], []
    correct = total = 0
    for f in GROUPING_FIELDS[name]:
        plan = map_all(ds, propose(ds, f, client, None, knowledge, run=run), client, knowledge, run=run)
        calls += plan.calls
        truth, altered = grouping_truth(name, ds, f)
        pred = {c: plan.mapping.get(as_text(ds.cells[c]), plan.unknown_label) for c in truth}
        for kind, (h, t) in recovery_hits(pred, truth, plan.unknown_label, altered).items():
            pooled[kind][0] += h
            pooled[kind][1] += t
        unrec = [c for c, t in truth.items() if t is None]
        unk += sum(pred[c] == plan.unknown_label for c in unrec)
        unk_total += len(unrec)
        cluster_f1s.append(cluster_scores(pred, truth, plan.unknown_label, altered)["cluster_f1"])
        ok, n = grouping_correct(pred, truth, plan.unknown_label)
        correct += ok
        total += n
    metrics = {
        "grouping_accuracy": round(correct / total, 4) if total else None,
        "grouping_semantic": _rate(pooled, SEMANTIC_VARIANTS),
        "grouping_synonym": _rate(pooled, {"synonym_variant"}),
        "grouping_syntactic": _rate(pooled, SYNTACTIC_VARIANTS),
        "grouping_recovery": _rate(pooled),
        "grouping_cluster_f1": round(statistics.mean(cluster_f1s), 4) if cluster_f1s else None,
        "grouping_unknown_rate": round(unk / unk_total, 4) if unk_total else None,
    }
    return metrics, calls
