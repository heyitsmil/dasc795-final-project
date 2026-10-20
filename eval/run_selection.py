"""FM selection: run every candidate model over the selection datasets, score, and choose one FM per format.

  python -m eval.run_selection                          # all usable models, all datasets, with knowledge
  python -m eval.run_selection --knowledge both         # also without knowledge (ablation)
  python -m eval.run_selection --models claude-haiku-5-5 fake --datasets debug --runs 1

Outputs (eval/results/):
  <tag>_runs.csv          one row per model x knowledge x dataset x run
  <tag>_summary.md        results table + the model the decision rule selects for each format
  selected_models.json    {"tabular": ..., "json": ...}: the app's default model per format (tag "selection" only)
  runs/<config>/<dataset>/run<k>.json   full detection output (issues, drop reasons, semantic profile)

Knowledge = the dataset's source documentation (knowledge/*.md): field meanings, survey questions,
code tables. It never contains labelling decisions. Prompts (PROMPT_VERSION) must be frozen first.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from eval.datasets import ROOT, SPECS, load_knowledge, load_split
from eval.score import NotLabelled, load_gold, score, write_rows
from fmclean.baseline import detect_rules
from fmclean.detect import detect, to_json
from fmclean.fm.client import ModelSpec, has_credentials, load_env, make_client
from fmclean.fm.prompts import PROMPT_VERSION

RESULTS = ROOT / "eval" / "results"
SELECTED = RESULTS / "selected_models.json"
DEFAULT_DATASETS = ["petnames", "openfda", "injected_csv", "injected_json"]
FORMAT = {"petnames": "tabular", "injected_csv": "tabular", "debug": "tabular",
          "openfda": "json", "injected_json": "json"}

# Decision rule, fixed before running, applied to each format separately: the cheapest configuration
# whose F1 on that format is within F1_MARGIN of the best, with >= MIN_VALID schema-valid responses and
# median latency <= MAX_LATENCY s.
F1_MARGIN = 0.05
MIN_VALID = 0.95
MAX_LATENCY = 10.0


def load_models(names: list[str] | None) -> list[ModelSpec]:
    cfg = json.loads((ROOT / "eval" / "models.json").read_text())
    specs = [ModelSpec.from_dict(m) for m in cfg["models"]]
    specs.append(ModelSpec("fake", "fake", "fake"))
    if names:
        chosen = [s for s in specs if s.name in names]
        missing = set(names) - {s.name for s in chosen}
        if missing:
            sys.exit(f"unknown model(s): {sorted(missing)}")
        return chosen
    return [s for s in specs if s.provider != "fake"]


def usable(spec: ModelSpec) -> str | None:
    if spec.provider == "fake":
        return None
    if spec.model == "TODO":
        return "model id not set in eval/models.json"
    if not has_credentials(spec.provider):
        return f"no API key for {spec.provider}"
    return None


def config_name(spec: ModelSpec, use_knowledge: bool) -> str:
    return f"{spec.name}{'' if use_knowledge else ' (no knowledge)'}"


def run_one(spec: ModelSpec, use_knowledge: bool, name: str, ds, gold, run: int) -> dict:
    client = make_client(spec)
    if spec.provider == "fake":
        client.dataset = ds
    knowledge = load_knowledge(name) if use_knowledge else None
    t0 = time.perf_counter()
    res = detect(ds, client, run=run, knowledge=knowledge)
    stats = res.stats()
    cfg = config_name(spec, use_knowledge)
    out_dir = RESULTS / "runs" / cfg.replace(" ", "_").replace("(", "").replace(")", "") / name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"run{run}.json").write_text(to_json(res))
    costs = [c.cost(spec) for c in res.calls]
    halluc = sum(1 for i in res.dropped if "evidence" in (i.drop_reason or ""))
    row = {
        "config": cfg, "model": spec.name, "provider": spec.provider, "model_id": spec.model,
        "params": json.dumps(spec.params), "knowledge": "docs" if knowledge else "none",
        "prompt_version": PROMPT_VERSION, "dataset": name, "format": FORMAT.get(name, ""), "run": run,
        "n_records": len(ds.records), "n_calls": stats["n_calls"],
        "schema_valid_rate": round(stats["n_schema_valid"] / stats["n_calls"], 4) if stats["n_calls"] else 0,
        "call_errors": stats["n_errors"], "issues": stats["n_issues"], "verified": stats["n_verified"],
        "dropped": stats["n_dropped"], "dropped_evidence": halluc,
        "hallucination_rate": round(halluc / stats["n_issues"], 4) if stats["n_issues"] else 0,
        "input_tokens": stats["input_tokens"], "output_tokens": stats["output_tokens"],
        "cost_usd": round(sum(costs), 4) if all(c is not None for c in costs) else "",
        "median_latency_s": round(statistics.median(stats["latencies"]), 2) if stats["latencies"] else "",
        "wall_s": round(time.perf_counter() - t0, 1),
    }
    if gold is not None:
        s = score(res.flagged_cells(), gold)
        row.update({k: s[k] for k in ("precision", "recall", "f1", "tp", "fp", "fn", "type_accuracy",
                                      "recall_syntactic", "recall_semantic")})
        row["recall_by_type"] = json.dumps(s["recall_by_type"])
    return row


def baseline_rows(datasets: dict) -> list[dict]:
    rows = []
    for name, (ds, gold) in datasets.items():
        res = detect_rules(ds)
        row = {"config": "rule-baseline", "model": "rule-baseline", "provider": "rules", "knowledge": "none",
               "dataset": name, "format": FORMAT.get(name, ""), "run": 0, "issues": len(res.issues),
               "verified": len(res.verified), "cost_usd": 0}
        if gold is not None:
            s = score(res.flagged_cells(), gold)
            row.update({k: s[k] for k in ("precision", "recall", "f1", "tp", "fp", "fn", "type_accuracy",
                                          "recall_syntactic", "recall_semantic")})
        rows.append(row)
    return rows


def _vals(rows: list[dict], key: str) -> list[float]:
    return [r[key] for r in rows if r.get(key) not in (None, "")]


def _mean(xs: list[float]) -> float | None:
    return statistics.mean(xs) if xs else None


def _mean_sd(xs: list[float]) -> str:
    if not xs:
        return "–"
    m = statistics.mean(xs)
    return f"{m:.3f} ± {statistics.stdev(xs):.3f}" if len(xs) > 1 else f"{m:.3f}"


def aggregate(rows: list[dict], formats: list[str]) -> dict[str, dict]:
    agg: dict[str, dict] = {}
    for cfg in dict.fromkeys(r["config"] for r in rows):
        cr = [r for r in rows if r["config"] == cfg]
        a: dict = {"model": cr[0]["model"], "knowledge": cr[0].get("knowledge")}
        for f in formats:
            fr = [r for r in cr if r.get("format") == f]
            a[f] = {"f1": _mean(_vals(fr, "f1")), "f1_txt": _mean_sd(_vals(fr, "f1")),
                    "precision": _mean(_vals(fr, "precision")), "recall": _mean(_vals(fr, "recall")),
                    "rec_syn": _mean(_vals(fr, "recall_syntactic")), "rec_sem": _mean(_vals(fr, "recall_semantic")),
                    "valid": _mean(_vals(fr, "schema_valid_rate")),
                    "latency": statistics.median(_vals(fr, "median_latency_s")) if _vals(fr, "median_latency_s") else None,
                    "cost": _mean(_vals(fr, "cost_usd")), "halluc": _mean(_vals(fr, "hallucination_rate"))}
        agg[cfg] = a
    return agg


def select(agg: dict[str, dict], f: str) -> tuple[str | None, list[str], str]:
    """Apply the decision rule to one format. Returns (selected config, eligible configs, note)."""
    cands = {c: a[f] for c, a in agg.items() if c != "rule-baseline" and a[f]["f1"] is not None}
    if not cands:
        return None, [], "no scored runs"
    best = max(m["f1"] for m in cands.values())
    eligible = [c for c, m in cands.items()
                if m["f1"] >= best - F1_MARGIN and (m["valid"] or 0) >= MIN_VALID
                and (m["latency"] is None or m["latency"] <= MAX_LATENCY)]
    if eligible:
        pick = min(eligible, key=lambda c: cands[c]["cost"] if cands[c]["cost"] is not None else float("inf"))
        return pick, eligible, "cheapest eligible"
    pick = max(cands, key=lambda c: cands[c]["f1"])
    return pick, [], "no configuration met every condition; highest F1 chosen (report the trade-off)"


def summarize(rows: list[dict], datasets: list[str]) -> tuple[str, dict]:
    formats = sorted({FORMAT[d] for d in datasets})
    agg = aggregate(rows, formats)
    fmt = lambda x, d=3: "–" if x is None else f"{x:.{d}f}"
    lines = ["# FM selection results\n",
             f"Prompt version `{PROMPT_VERSION}` · datasets: {', '.join(datasets)} · generated {time.strftime('%Y-%m-%d %H:%M')}\n"]
    selected: dict = {}
    for f in formats:
        lines += [f"## {f.capitalize()} data\n",
                  "| Configuration | F1 | Precision | Recall | Recall (syntactic) | Recall (semantic) | Schema-valid | "
                  "Hallucinated | Cost / dataset (USD) | Median latency (s) |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for cfg, a in agg.items():
            m = a[f]
            lines.append(f"| {cfg} | {m['f1_txt']} | {fmt(m['precision'])} | {fmt(m['recall'])} | "
                         f"{fmt(m['rec_syn'])} | {fmt(m['rec_sem'])} | {fmt(m['valid'])} | "
                         f"{fmt(m['halluc'])} | {fmt(m['cost'], 4)} | {fmt(m['latency'], 1)} |")
        pick, eligible, note = select(agg, f)
        lines += ["", f"Eligible: {', '.join(eligible) or 'none'}  ", f"**Selected for {f}: {pick or '–'}** ({note})", ""]
        if pick:
            selected[f] = {"model": agg[pick]["model"], "knowledge": agg[pick]["knowledge"] == "docs",
                           "f1": round(agg[pick][f]["f1"], 4), "config": pick}
    lines += ["## Decision rule", "",
              f"Applied to each format separately: the cheapest configuration with F1 within {F1_MARGIN} of the best "
              f"on that format, schema-valid rate >= {MIN_VALID}, and median latency <= {MAX_LATENCY} s."]
    return "\n".join(lines) + "\n", selected


def main() -> None:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--datasets", nargs="*", default=DEFAULT_DATASETS)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--knowledge", choices=["docs", "none", "both"], default="docs",
                    help="give the FM the dataset's documentation (docs), not (none), or run both (ablation)")
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--tag", default="selection", help="prefix for the result files")
    args = ap.parse_args()

    datasets = {}
    for name in args.datasets:
        if name not in SPECS:
            sys.exit(f"unknown dataset {name}")
        ds = load_split(name, args.split)
        try:
            gold = load_gold(name, args.split)
        except NotLabelled as e:
            print(f"[{name}] not scored: {e}")
            gold = None
        datasets[name] = (ds, gold)
        print(f"[{name}] {len(ds.records)} records, {len(ds.cells)} cells, "
              f"{'no gold' if gold is None else f'{len(gold)} gold issue cells'}, "
              f"knowledge file: {'yes' if load_knowledge(name) else 'no'}")

    specs = []
    for spec in load_models(args.models):
        why = usable(spec)
        print(f"skip {spec.name}: {why}") if why else specs.append(spec)
    if not specs:
        sys.exit("no usable models (set model ids in eval/models.json and API keys in .env)")
    settings = {"docs": [True], "none": [False], "both": [True, False]}[args.knowledge]

    def job(spec: ModelSpec) -> list[dict]:
        out = []
        for use_k in settings:
            for name, (ds, gold) in datasets.items():
                for run in range(args.runs):
                    row = run_one(spec, use_k, name, ds, gold, run)
                    print(f"  {row['config']:>32} {name:<14} run {run}: F1={row.get('f1', '–')} "
                          f"valid={row['schema_valid_rate']} cost={row['cost_usd']} errors={row['call_errors']}")
                    out.append(row)
        return out

    by_provider: dict[str, list[ModelSpec]] = {}
    for s in specs:
        by_provider.setdefault(s.provider, []).append(s)
    rows: list[dict] = []
    # providers run in parallel; models of the same provider one after another (rate limits)
    with ThreadPoolExecutor(max_workers=len(by_provider)) as pool:
        for chunk in pool.map(lambda group: [r for s in group for r in job(s)], by_provider.values()):
            rows += chunk
    if not args.no_baseline:
        rows += baseline_rows(datasets)

    write_rows(RESULTS / f"{args.tag}_runs.csv", rows)
    summary, selected = summarize(rows, list(datasets))
    (RESULTS / f"{args.tag}_summary.md").write_text(summary)
    if args.tag == "selection" and selected:
        SELECTED.write_text(json.dumps({**selected, "prompt_version": PROMPT_VERSION,
                                        "date": time.strftime("%Y-%m-%d")}, indent=1))
        print(f"wrote {SELECTED}")
    print("\n" + summary)


if __name__ == "__main__":
    main()
