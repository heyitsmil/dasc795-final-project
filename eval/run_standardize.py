"""Evaluate category standardization (grouping values that mean the same thing).

Injected data (exact ground truth): for every cell of a category field we know the clean value it should
belong to. A method's grouping is scored as a clustering against those clean values:
  purity        share of cells whose category's majority clean value is their own clean value
                (low = different things merged)
  completeness  share of cells that sit in the category holding most of their clean value
                (low = one thing split into several categories)
  cluster F1    harmonic mean of the two
  unknown rate  share of unrecoverable cells (placeholders, invalid values) sent to the unknown label
  recovery      the headline: of the cells that were altered (typo, case, synonym, format...), the share
                placed in the same category as the correct value's unaltered cells; also per error type
Cells whose clean value can't be known (missing, placeholder, invalid) only count for the unknown rate.

Real data (no ground truth): writes a review sheet per field (eval/results/standardize_review/) with a
blank `correct` column; mark y/n for a sample and report precision.

  python -m eval.run_standardize --models claude-haiku-5-5 fake --knowledge both
The "fake" model is the string-similarity baseline: it merges case/spacing variants and one-edit typos
only, with no knowledge of meaning.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
import time
from collections import Counter, defaultdict

from eval.datasets import DATA, ROOT, SPECS, load_knowledge, load_split
from eval.run_selection import load_models, usable
from eval.score import GOLD_FILES, write_rows
from fmclean.fm.client import load_env, make_client
from fmclean.fm.prompts import PROMPT_VERSION
from fmclean.profile import as_text
from fmclean.standardize import candidate_fields, map_all, propose

RESULTS = ROOT / "eval" / "results"
INJECTED_FIELDS = {"injected_csv": ["species", "breed", "clinic", "state"],
                   "injected_json": ["pet.species", "pet.breed", "clinic", "owner.state"]}
UNRECOVERABLE = {"missing_value", "disguised_missing", "invalid_domain_value"}


def injected_truth(name: str, ds, f: str) -> tuple[dict[tuple, str | None], dict[tuple, str]]:
    """(cell -> clean value it should be grouped with (None = can't be known: should go to unknown),
        cell -> injected error type for altered but recoverable cells)."""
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
    # home category of each clean value = where its unaltered cells went
    home = {t: Counter(pred[c] for c, tt in known.items() if tt == t and c not in (altered or {})).most_common(1)
            for t in by_true}
    home = {t: h[0][0] for t, h in home.items() if h}
    rec_by: dict[str, list[bool]] = defaultdict(list)
    for c, kind in (altered or {}).items():
        rec_by[kind].append(home.get(truth[c]) is not None and pred[c] == home.get(truth[c])
                            and pred[c] != unknown_label)
    all_rec = [x for xs in rec_by.values() for x in xs]
    return {
            "recovery": round(sum(all_rec) / len(all_rec), 4) if all_rec else None,
            **{f"recovery_{k}": round(sum(v) / len(v), 3) for k, v in sorted(rec_by.items())},"purity": round(purity, 4), "completeness": round(completeness, 4), "cluster_f1": round(f1, 4),
            "unknown_rate": round(sum(pred[c] == unknown_label for c in unrec) / len(unrec), 4) if unrec else None,
            "n_cells": n, "n_true_values": len(by_true), "n_categories": len(by_pred)}


def review_sheet(path, ds, f, plan, n_sample: int = 100, seed: int = 795) -> None:
    counts = Counter(as_text(v) for _, v in ds.values(f) if as_text(v).strip())
    values = list(counts)
    rng = random.Random(seed)
    sample = values if len(values) <= n_sample else rng.sample(values, n_sample)
    write_rows(path, [{"value": v, "records": counts[v], "category": plan.mapping.get(v, plan.unknown_label),
                       "confidence": plan.confidence.get(v), "correct": ""} for v in sorted(sample, key=lambda x: -counts[x])])


def main() -> None:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--datasets", nargs="*", default=["injected_csv", "injected_json", "petnames", "openfda"])
    ap.add_argument("--split", default="dev")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--knowledge", choices=["docs", "none", "both"], default="docs")
    ap.add_argument("--tag", default="standardize")
    args = ap.parse_args()

    specs = [s for s in load_models(args.models) if not usable(s)]
    if not specs:
        sys.exit("no usable models")
    settings = {"docs": [True], "none": [False], "both": [True, False]}[args.knowledge]
    rows = []
    for name in args.datasets:
        if name not in SPECS:
            sys.exit(f"unknown dataset {name}")
        ds = load_split(name, args.split)
        fields = INJECTED_FIELDS.get(name) or [c["field"] for c in candidate_fields(ds)][:3]
        for spec in specs:
            for use_k in settings:
                knowledge = load_knowledge(name) if use_k else None
                cfg = ("string-similarity baseline" if spec.provider == "fake"
                       else spec.name + ("" if use_k else " (no knowledge)"))
                for f in fields:
                    for run in range(args.runs):
                        client = make_client(spec)
                        if spec.provider == "fake":
                            client.dataset = ds
                        t0 = time.perf_counter()
                        plan = map_all(ds, propose(ds, f, client, None, knowledge, run=run), client, knowledge, run=run)
                        costs = [c.cost(spec) for c in plan.calls]
                        row = {"config": cfg, "model": spec.name, "knowledge": "docs" if knowledge else "none",
                               "prompt_version": PROMPT_VERSION, "dataset": name, "field": f, "run": run,
                               "applicable": plan.applicable, "n_categories_proposed": len(plan.categories),
                               "problems": len(plan.problems), "n_calls": len(plan.calls),
                               "schema_valid_rate": round(statistics.mean(c.schema_valid for c in plan.calls), 4),
                               "cost_usd": round(sum(costs), 4) if all(c is not None for c in costs) else "",
                               "wall_s": round(time.perf_counter() - t0, 1)}
                        if name in INJECTED_FIELDS:
                            truth, altered = injected_truth(name, ds, f)
                            pred = {c: plan.mapping.get(as_text(ds.cells[c]), plan.unknown_label) for c in truth}
                            row.update(cluster_scores(pred, truth, plan.unknown_label, altered))
                        else:
                            sheet = RESULTS / "standardize_review" / f"{cfg.replace(' ', '_')}__{name}__{f.replace('[]', '')}.csv"
                            review_sheet(sheet, ds, f, plan)
                            row["review_sheet"] = str(sheet.relative_to(ROOT))
                        print(f"  {cfg:>30} {name:<14} {f:<36} " + " ".join(
                            f"{k}={row[k]}" for k in ("recovery", "cluster_f1", "unknown_rate", "review_sheet")
                            if k in row))
                        rows.append(row)
    write_rows(RESULTS / f"{args.tag}_runs.csv", rows)
    lines = ["# Category standardization results\n", f"Prompt version `{PROMPT_VERSION}`\n",
             "| Configuration | Dataset | Recovery (all) | Typos | Case/space | Format | Synonyms | Misplaced | "
             "Cluster F1 | Unknown rate | Cost (USD) |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for (cfg, name), rs in sorted(defaultdict(list, {k: [r for r in rows if (r['config'], r['dataset']) == k]
                                                      for k in {(r['config'], r['dataset']) for r in rows}}).items()):
        if "cluster_f1" not in rs[0]:
            continue
        m = lambda k: statistics.mean([r[k] for r in rs if r.get(k) is not None]) if any(r.get(k) is not None for r in rs) else None
        f = lambda x: "–" if x is None else f"{x:.3f}"
        cost = [r["cost_usd"] for r in rs if r["cost_usd"] != ""]
        lines.append(f"| {cfg} | {name} | {f(m('recovery'))} | {f(m('recovery_typo_variant'))} | "
                     f"{f(m('recovery_whitespace_or_case'))} | {f(m('recovery_format_inconsistency'))} | "
                     f"{f(m('recovery_synonym_variant'))} | {f(m('recovery_misplaced_value'))} | "
                     f"{f(m('cluster_f1'))} | {f(m('unknown_rate'))} | {f(sum(cost)) if cost else '–'} |")
    (RESULTS / f"{args.tag}_summary.md").write_text("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
