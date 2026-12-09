"""Cleaning evaluation: detect, recommend, accept every suggested change, then compare with the clean data.

The papers we compare with (Cocoon, Raha+Baran, HoloClean; Zhang, Huang & Wu 2024, Table 1) report CLEANING F1
on the full benchmark tables: a cell counts only if the system changed it to the correct value. This script
measures the same thing for our pipeline, so the numbers can be put next to theirs.

  python -m eval.run_cleaning --estimate                              # cost, no model is called
  python -m eval.run_cleaning --models fake --datasets beers           # offline check (dev split)
  python -m eval.run_cleaning --models claude-haiku-5-5 --split full --final --tag final_cleaning

Policy: the analyst is replaced by "accept every suggested change" (Cocoon also skips human review). Flag-only
and drop-records suggestions change no value. Dependency violations get Python's majority fix, as in the app.

Cell-level scores, per dataset and run (Baran / Cocoon definitions):
  precision = cells changed to the correct value / cells changed
  recall    = cells changed to the correct value / cells that are wrong (dirty != clean)
  strict    every difference counts, values compared exactly as text
  lenient   Cocoon's exceptions (their Sec. 3.1): case-only differences, the same number written differently
            ("7.0" vs "7") and missing-value placeholders ("N/A" vs empty) are neither errors to fix nor wrong
            changes, and a value equal to the clean one up to these counts as correct
Detection F1 (flagged cells vs wrong cells) is reported too, for the link with the selection results.

Splits: dev (default), test, or full (every record). test and full include the test records, which are used
once, for the final evaluation with frozen prompts: they need --final. Few-shot needs records outside the
evaluated ones, so it cannot run on full.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval.datasets import EXCLUDED, SPECS, load_dataset, load_knowledge, load_split
from eval.few_shot import available, benchmark_examples
from eval.run_selection import RESULTS, config_name, load_models, usable
from eval.score import benchmark_diff, benchmark_type, score, write_rows
from fmclean.actions import apply
from fmclean.detect import detect
from fmclean.fm.client import ModelSpec, load_env, make_client
from fmclean.fm.prompts import PROMPT_VERSION
from fmclean.profile import as_text
from fmclean.recommend import recommend
from fmclean.records import cell_id

DATASETS = ["hospital", "flights", "beers", "movies", "hospital_json"]
NULL_LIKE = {"", "n/a", "na", "null", "none", "nan", "-", "--", "empty", "unknown", "{null}"}
NO_CHANGE_OPS = {"flag_only", "drop_records"}


# ---------------------------------------------------------------------------------- scoring
def _number(t: str) -> float | None:
    try:
        return float(t.replace(",", ""))
    except ValueError:
        return None


def equivalent(a: str, b: str) -> bool:
    """Equal up to Cocoon's exceptions: case, the same number, or both a missing-value placeholder."""
    a, b = a.strip(), b.strip()
    if a.casefold() == b.casefold():
        return True
    na, nb = _number(a), _number(b)
    if na is not None and na == nb:
        return True
    return a.casefold() in NULL_LIKE and b.casefold() in NULL_LIKE


def _prf(correct: int, changed: int, wrong: int) -> dict:
    p = correct / changed if changed else 0.0
    r = correct / wrong if wrong else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}


def cleaning_scores(before: dict, after: dict, clean: dict) -> dict:
    """before / after / clean: cell -> value, over the evaluated records. Returns strict and lenient scores."""
    text = lambda d, k: as_text(d.get(k))
    keys = before.keys() | clean.keys()
    wrong = {k for k in keys if text(before, k) != text(clean, k)}
    changed = {k for k in keys if k in after and text(after, k) != text(before, k)}
    correct = {k for k in changed if text(after, k) == text(clean, k)}
    out = {f"clean_{k}": v for k, v in _prf(len(correct), len(changed), len(wrong)).items()}
    out.update({"n_wrong": len(wrong), "n_changed": len(changed), "n_correct": len(correct)})
    wrong_l = {k for k in wrong if not equivalent(text(before, k), text(clean, k))}
    changed_l = {k for k in changed if not equivalent(text(after, k), text(before, k))}
    correct_l = {k for k in changed_l if equivalent(text(after, k), text(clean, k))}
    out.update({f"lenient_{k}": v for k, v in _prf(len(correct_l), len(changed_l), len(wrong_l)).items()})
    return out


def recall_by_kind(before: dict, after: dict, clean: dict) -> dict[str, tuple[int, int]]:
    """Strict cleaning recall per kind of error: kind -> (cells changed to the clean value, error cells).
    Kinds are those decidable from a dirty/clean pair (eval/score.py benchmark_type, fixed before any
    results): missing_value, whitespace_or_case, and unclassified for everything else."""
    text = lambda d, k: as_text(d.get(k))
    out: dict[str, list[int]] = {}
    for k in before.keys() | clean.keys():
        if text(before, k) == text(clean, k):
            continue
        kind = benchmark_type(text(before, k), text(clean, k))
        fixed = k in after and text(after, k) != text(before, k) and text(after, k) == text(clean, k)
        hit = out.setdefault(kind, [0, 0])
        hit[0] += fixed
        hit[1] += 1
    return {kind: (f, n) for kind, (f, n) in sorted(out.items())}


def clean_cells(name: str, ds) -> dict:
    """The clean value of every evaluated cell (the dirty value where the benchmark has no difference)."""
    diff = benchmark_diff(name)
    return {k: (diff[k][1] if k in diff else as_text(v)) for k, v in ds.cells.items()} | {
        k: c for k, (_, c) in diff.items() if k[0] in ds.records and k not in ds.cells}


# ---------------------------------------------------------------------------------- one run
def load_eval(name: str, split: str):
    if split == "full":
        ds = load_dataset(name)
        ds.name = f"{name}_full"
        return ds
    return load_split(name, split)


def clean_one(spec: ModelSpec, name: str, ds, run: int, use_knowledge: bool = True, few_shot: int = 0,
              workers: int = 4, few_shot_stages: str = "both") -> tuple[dict, dict]:
    """Returns (result row, run details for the runs/ folder).
    few_shot_stages: which stage gets the examples: "both", "find" (Stage B only) or "fix" (Stage C only)."""
    client = make_client(spec)
    if spec.provider == "fake":
        client.dataset = ds
    knowledge = load_knowledge(name) if use_knowledge else None
    k = few_shot if few_shot and available(name) else 0
    examples = benchmark_examples(name) if k else None
    find_ex = examples if few_shot_stages in ("both", "find") else None
    fix_ex = examples if few_shot_stages in ("both", "fix") else None
    t0 = time.perf_counter()
    res = detect(ds, client, run=run, knowledge=knowledge, examples=find_ex, k_examples=k or 8)
    sem = {f.get("field"): f for f in (res.semantic or {}).get("fields", [])}

    def rec(issue):
        return recommend(ds, issue, client, sem.get(issue.field), run=run, knowledge=knowledge,
                         examples=fix_ex, k_examples=k or 8)
    with ThreadPoolExecutor(max_workers=max(workers, 1)) as pool:
        recs = list(pool.map(rec, res.verified))
    accepted = [(i.id, i.cells, r.action) for i, r in zip(res.verified, recs)
                if r.action is not None and r.action.op not in NO_CHANGE_OPS]
    cleaned, log = apply(ds, accepted)

    calls = res.calls + [r.call for r in recs if r.call]
    costs = [c.cost(spec) for c in calls]
    latencies = [c.latency_s for c in calls if not c.cached and c.error is None]
    clean = clean_cells(name, ds)
    gold = {key: {"error"} for key in clean if as_text(ds.cells.get(key)) != as_text(clean[key])}
    det = score(res.flagged_cells(), gold, n_cells=len(ds.cells))
    stages = few_shot_stages if k else ""
    cfg = config_name(spec, use_knowledge, few_shot) + (f" ({stages} only)" if stages in ("find", "fix") else "")
    row = {"config": cfg, "model": spec.name, "model_id": spec.model,
           "prompt_version": PROMPT_VERSION, "few_shot": k, "few_shot_stages": stages, "dataset": name,
           "records": len(ds.records),
           "run": run, "issues": len(res.verified), "recommendations": sum(r.action is not None for r in recs),
           "accepted_changes": len(accepted), "detect_f1": round(det["f1"], 4),
           **cleaning_scores(ds.cells, cleaned.cells, clean),
           "n_calls": len(calls), "call_errors": sum(c.error is not None for c in calls),
           "schema_valid_rate": round(sum(c.schema_valid for c in calls) / len(calls), 4) if calls else 0,
           "cost_usd": round(sum(costs), 4) if all(c is not None for c in costs) else "",
           "median_latency_s": round(statistics.median(latencies), 2) if latencies else "",
           "wall_s": round(time.perf_counter() - t0, 1)}
    details = {"row": row, "changes": log.entries, "authority": res.authority,
               "recommendations": [{"issue": i.id, "field": i.field, "issue_type": i.issue_type,
                                    "op": r.action.op if r.action else None, "explanation": r.explanation,
                                    "error": r.error} for i, r in zip(res.verified, recs)]}
    return row, details


# ---------------------------------------------------------------------------------- estimate
def estimate_rows(specs: list[ModelSpec], names: list[str], split: str, runs: int) -> list[dict]:
    """Detection + one recommendation per verified issue, with demo answers standing in for the model's.
    The demo verifies more issues than a real model on some data, so Stage C is an upper estimate."""
    from eval.estimate import EstimatingClient, estimate
    from eval.run_selection import Plan
    calls = {}
    for name in names:
        ds = load_eval(name, split)
        est = EstimatingClient()
        est.dataset = ds
        res = detect(ds, est, knowledge=load_knowledge(name))
        for issue in res.verified:
            recommend(ds, issue, est)
        calls[(name, True)] = est.calls
    return estimate(specs, calls, {s.name: Plan(runs=runs, knowledge=[True]) for s in specs})


# ---------------------------------------------------------------------------------- summary
def summarize(rows: list[dict]) -> str:
    def mean(rs, k):
        v = [float(r[k]) for r in rs if r.get(k) not in ("", None)]
        return statistics.mean(v) if v else None

    def fmt(x, sd=None):
        return "–" if x is None else f"{x:.3f}" + (f" ± {sd:.3f}" if sd else "")

    configs = list(dict.fromkeys(r["config"] for r in rows))
    datasets = [d for d in dict.fromkeys(r["dataset"] for r in rows) if d not in EXCLUDED]
    left_out = [d for d in dict.fromkeys(r["dataset"] for r in rows) if d in EXCLUDED]
    split = {r["records"] for r in rows}
    lines = ["# Cleaning evaluation", "",
             f"Prompt version `{PROMPT_VERSION}` · {len({r['run'] for r in rows})} run(s) · policy: accept every "
             f"suggested change · generated {time.strftime('%Y-%m-%d %H:%M')}", "",
             "Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; "
             "lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).", ""]
    lines += [f"Not reported: {d}, because {EXCLUDED[d]}. Its rows stay in the runs CSV." for d in left_out]
    lines += [""] if left_out else []
    for metric, label in [("clean_f1", "Cleaning F1 (strict)"), ("lenient_f1", "Cleaning F1 (lenient, Cocoon's rules)"),
                          ("detect_f1", "Detection F1")]:
        lines += [f"## {label}", "", "| Configuration | " + " | ".join(datasets) + " | Mean |",
                  "|---|" + "---|" * (len(datasets) + 1)]
        for c in configs:
            cells, means = [], []
            for d in datasets:
                rs = [r for r in rows if r["config"] == c and r["dataset"] == d]
                vals = [float(r[metric]) for r in rs]
                m = statistics.mean(vals) if vals else None
                cells.append(fmt(m, statistics.stdev(vals) if len(vals) > 1 else None))
                if m is not None:
                    means.append(m)
            lines.append(f"| {c} | " + " | ".join(cells) + f" | {fmt(statistics.mean(means) if means else None)} |")
        lines.append("")
    lines += ["## Precision and recall (strict), cost", "",
              "| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |",
              "|---|---|---|---|---|---|---|---|"]
    for c in configs:
        for d in datasets:
            rs = [r for r in rows if r["config"] == c and r["dataset"] == d]
            if rs:
                lines.append(f"| {c} | {d} | {fmt(mean(rs, 'clean_precision'))} | {fmt(mean(rs, 'clean_recall'))} | "
                             f"{mean(rs, 'n_changed'):.0f} | {mean(rs, 'n_wrong'):.0f} | "
                             f"{fmt(mean(rs, 'cost_usd'))} | {sum(int(r['call_errors']) for r in rs)} |")
    lines += ["", f"Records evaluated per dataset: {sorted(split)}."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------- CLI
def main() -> None:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--datasets", nargs="*", default=DATASETS)
    ap.add_argument("--split", choices=["dev", "test", "full"], default="dev")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--no-knowledge", action="store_true")
    ap.add_argument("--few-shot", type=int, default=0, metavar="K")
    ap.add_argument("--few-shot-stages", choices=["both", "find", "fix"], default="both",
                    help="which stage gets the examples: finding (B), fixing (C) or both")
    ap.add_argument("--workers", type=int, default=4, help="recommendation calls in parallel per run")
    ap.add_argument("--final", action="store_true", help="required for test/full: the one final evaluation")
    ap.add_argument("--estimate", action="store_true", help="estimate tokens and cost; no model is called")
    ap.add_argument("--tag", default="cleaning")
    args = ap.parse_args()
    for name in args.datasets:
        if SPECS.get(name, {}).get("gold") != "benchmark":
            sys.exit(f"{name}: cleaning needs a dirty/clean benchmark ({[n for n in DATASETS]})")
    if args.few_shot and args.split == "full":
        sys.exit("--few-shot takes demonstrations from records outside the evaluated ones; use dev or test")

    specs = load_models(args.models)
    if args.estimate:
        from eval.estimate import report
        rows = estimate_rows(specs, args.datasets, args.split, args.runs)
        print(report(rows, f"Cleaning estimate: {len(args.datasets)} dataset(s), split {args.split}, {args.runs} "
                           f"run(s), prompt {PROMPT_VERSION}. Stage C is an upper estimate. No model was called."))
        return
    if args.split in ("test", "full") and not args.final:
        sys.exit(f"--split {args.split} includes the test records, which are used once (final evaluation, frozen "
                 "prompts): add --final")

    specs = [s for s in specs if not (why := usable(s)) or print(f"skip {s.name}: {why}")]
    if not specs:
        sys.exit("no usable models")
    data = {name: load_eval(name, args.split) for name in args.datasets}
    rows = []
    for spec in specs:
        for name, ds in data.items():
            for run in range(args.runs):
                row, details = clean_one(spec, name, ds, run, not args.no_knowledge, args.few_shot, args.workers,
                                         args.few_shot_stages)
                out = RESULTS / "cleaning_runs" / args.tag / row["config"].replace(" ", "_") / name
                out.mkdir(parents=True, exist_ok=True)
                (out / f"run{run}.json").write_text(json.dumps(details, indent=1, default=str))
                print(f"  {row['config']:>32} {name:<14} run {run}: clean F1={row['clean_f1']} "
                      f"(lenient {row['lenient_f1']}) detect F1={row['detect_f1']} cost={row['cost_usd']} "
                      f"errors={row['call_errors']}", flush=True)
                rows.append(row)
    write_rows(RESULTS / f"{args.tag}_runs.csv", rows)
    summary = summarize(rows)
    (RESULTS / f"{args.tag}_summary.md").write_text(summary)
    print("\n" + summary)


if __name__ == "__main__":
    main()
