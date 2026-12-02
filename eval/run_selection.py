"""FM selection: run every candidate model over the selection datasets, score, and choose one FM per format.

  python -m eval.run_selection                          # all usable models, all datasets, with knowledge
  python -m eval.run_selection --knowledge both         # also without knowledge (ablation)
  python -m eval.run_selection --models claude-haiku-5-5 fake --datasets debug --runs 1
  python -m eval.run_selection --estimate              # cost estimate only: no model is called
  python -m eval.run_selection --few-shot 8 --tag fewshot   # k demonstrations per field (eval/few_shot.py)
  python -m eval.check_models                           # one tiny request per model before a real run

Outputs (eval/results/):
  <tag>_runs.csv          one row per model x knowledge x dataset x run
  <tag>_summary.md        results table + the model the decision rule selects for each format
  selected_models.json    {"tabular": ..., "json": ...}: the app's default model per format (tag "selection" only)
  runs/<config>/<dataset>/run<k>.json   full detection output (issues, drop reasons, semantic profile,
                                        flagged cells; used by eval/check_sheet.py)

Default datasets (dev splits), all with existing ground truth:
  tabular  Raha benchmarks (hospital, flights, beers, rayyan, movies; dirty vs clean) + injected CSV
  json     Hospital as nested JSON (dirty vs clean) + injected JSON + openFDA grouping (FDA harmonised names)
Pet names and openFDA detection need hand labels; they are case studies (eval/check_sheet.py), not defaults.

Each run measures issue DETECTION (benchmark tables and Hospital-JSON, against their clean versions) and
category GROUPING (openFDA drug names, against FDA's harmonised names; eval/grouping.py). Results are
reported per dataset, per format (tabular vs JSON) and combined; the decision rule uses the combined score.
"openfda_grouping" is scored for grouping only. Synthetic (injected) datasets are no longer in the defaults.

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
from dataclasses import dataclass, field

from eval.datasets import BENCHMARKS, EXCLUDED, ROOT, SPECS, load_knowledge, load_split
from eval.few_shot import available, benchmark_examples
from eval.grouping import GROUPING_FIELDS, evaluate_grouping
from eval.score import NotLabelled, load_gold, score, write_rows
from fmclean.baseline import detect_rules
from fmclean.detect import detect, to_json
from fmclean.fm.client import ModelSpec, has_credentials, load_env, make_client
from fmclean.fm.prompts import PROMPT_VERSION
from fmclean.records import cell_id

RESULTS = ROOT / "eval" / "results"
SELECTED = RESULTS / "selected_models.json"
# Only data whose ground truth is provided (no synthetic data, no manual labels).
DEFAULT_DATASETS = [*(b for b in BENCHMARKS if b not in EXCLUDED), "hospital_json", "openfda_grouping"]
NEEDS_OUTSIDE_SOURCES = {"flights", "movies"}  # many errors can't be verified from the data alone
FORMAT = {name: spec["kind"] for name, spec in SPECS.items()}

# Decision rule, fixed before running: the selected FM is the cheapest configuration whose COMBINED score
# (tabular and JSON format scores weighted equally; see aggregate()) is within MARGIN of the best, with
# >= MIN_VALID valid-JSON responses and median latency <= MAX_LATENCY s. The best per format is reported too.
MARGIN = 0.05
MIN_VALID = 0.95
MAX_LATENCY = 10.0


KNOWLEDGE_SETTINGS = {"docs": [True], "none": [False], "both": [True, False]}


@dataclass
class Plan:
    """How much of the selection a model runs (from its "plan" in eval/models.json)."""
    runs: int = 3
    knowledge: list = field(default_factory=lambda: [True])  # True = with documentation
    formats: list | None = None  # None = every format

    def covers(self, dataset: str) -> bool:
        return self.formats is None or FORMAT.get(dataset) in self.formats

    def describe(self) -> str:
        k = {(True,): "docs", (False,): "none"}.get(tuple(self.knowledge), "both")
        return f"{self.runs} run(s), knowledge {k}" + (f", {'/'.join(self.formats)} only" if self.formats else "")


def load_plans(runs: int | None = None, knowledge: str | None = None) -> dict[str, Plan]:
    """Per-model plans; a command-line --runs or --knowledge overrides every model's plan."""
    cfg = json.loads((ROOT / "eval" / "models.json").read_text())
    plans = {}
    for m in [*cfg["models"], {"name": "fake"}]:
        p = m.get("plan") or {}
        plans[m["name"]] = Plan(runs=runs if runs is not None else int(p.get("runs", 3)),
                                knowledge=KNOWLEDGE_SETTINGS[knowledge or p.get("knowledge", "docs")],
                                formats=p.get("formats"))
    return plans


def load_models(names: list[str] | None) -> list[ModelSpec]:
    cfg = json.loads((ROOT / "eval" / "models.json").read_text())
    specs = [ModelSpec.from_dict(m) for m in cfg["models"]]
    skipped = {m["name"] for m in cfg["models"] if m.get("skip")}
    specs.append(ModelSpec("fake", "fake", "fake"))
    if names:  # explicitly named models run even if marked "skip"
        chosen = [s for s in specs if s.name in names]
        missing = set(names) - {s.name for s in chosen}
        if missing:
            sys.exit(f"unknown model(s): {sorted(missing)}")
        return chosen
    return [s for s in specs if s.provider != "fake" and s.name not in skipped]


def usable(spec: ModelSpec) -> str | None:
    if spec.provider == "fake":
        return None
    if spec.model == "TODO":
        return "model id not set in eval/models.json"
    if not has_credentials(spec.provider):
        return f"no API key for {spec.provider}"
    return None


def config_name(spec: ModelSpec, use_knowledge: bool, few_shot: int = 0) -> str:
    return f"{spec.name}{'' if use_knowledge else ' (no knowledge)'}{f' (few-shot {few_shot})' if few_shot else ''}"


def grouping_only(name: str) -> bool:
    return SPECS[name]["gold"] == "grouping"


def run_dir(cfg: str, name: str):
    return RESULTS / "runs" / cfg.replace(" ", "_").replace("(", "").replace(")", "") / name


def write_run(cfg: str, name: str, run: int, res) -> None:
    """Full detection output plus every flagged cell (for the check sheets of unlabelled data)."""
    out_dir = run_dir(cfg, name)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads(to_json(res))
    data["flagged"] = {cell_id(c): sorted(t) for c, t in res.flagged_cells().items()}
    (out_dir / f"run{run}.json").write_text(json.dumps(data, indent=1, default=str))


def run_one(spec: ModelSpec, use_knowledge: bool, name: str, ds, gold, run: int, grouping: bool = True,
            few_shot: int = 0, proposals: bool = True) -> dict:
    """few_shot: k demonstrations per field from labelled records outside the sample (eval/few_shot.py);
    datasets without such records run zero-shot (the row's few_shot column says 0).
    proposals: False skips the calls added in v15/v16 (B:propose, B:authority), reproducing earlier pilots."""
    client = make_client(spec)
    if spec.provider == "fake":
        client.dataset = ds
    knowledge = load_knowledge(name) if use_knowledge else None
    k = few_shot if few_shot and available(name) else 0
    examples = benchmark_examples(name) if k else None
    cfg = config_name(spec, use_knowledge, few_shot)
    t0 = time.perf_counter()
    res = None if grouping_only(name) else detect(ds, client, run=run, knowledge=knowledge, examples=examples,
                                                  k_examples=k or 8, propose_dependencies=proposals,
                                                  source_authority=proposals)
    group_metrics, group_calls = ({}, [])
    if grouping and name in GROUPING_FIELDS:
        group_metrics, group_calls = evaluate_grouping(name, ds, client, knowledge, run)
    detect_calls = res.calls if res else []
    all_calls = detect_calls + group_calls
    if res:
        write_run(cfg, name, run, res)
    costs = [c.cost(spec) for c in all_calls]
    detect_costs = [c.cost(spec) for c in detect_calls]
    latencies = [c.latency_s for c in all_calls if not c.cached and c.error is None]
    row = {
        "config": cfg, "model": spec.name, "provider": spec.provider, "model_id": spec.model,
        "params": json.dumps(spec.params), "knowledge": "docs" if knowledge else "none",
        "prompt_version": PROMPT_VERSION, "few_shot": k, "dataset": name, "format": FORMAT.get(name, ""), "run": run,
        "n_records": len(ds.records), "n_calls": len(all_calls),
        "schema_valid_rate": round(sum(c.schema_valid for c in all_calls) / len(all_calls), 4) if all_calls else 0,
        "call_errors": sum(c.error is not None for c in all_calls),
    }
    if res:
        stats = res.stats()
        halluc = sum(1 for i in res.dropped if "evidence" in (i.drop_reason or ""))
        row.update({"issues": stats["n_issues"], "verified": stats["n_verified"],
                    "dropped": stats["n_dropped"], "dropped_evidence": halluc,
                    "hallucination_rate": round(halluc / stats["n_issues"], 4) if stats["n_issues"] else 0})
    row.update({
        "input_tokens": sum(c.input_tokens for c in all_calls), "output_tokens": sum(c.output_tokens for c in all_calls),
        "cost_usd": round(sum(costs), 4) if all(c is not None for c in costs) else "",
        "detect_cost_usd": round(sum(detect_costs), 4) if all(c is not None for c in detect_costs) else "",
        "median_latency_s": round(statistics.median(latencies), 2) if latencies else "",
        "wall_s": round(time.perf_counter() - t0, 1),
    })
    if res and gold is not None:
        s = score(res.flagged_cells(), gold, n_cells=len(ds.cells))
        row.update({k: s[k] for k in ("accuracy", "precision", "recall", "f1", "tp", "fp", "fn", "type_accuracy",
                                      "recall_syntactic", "recall_semantic")})
        row["recall_by_type"] = json.dumps(s["recall_by_type"])
    row.update(group_metrics)
    return row


def baseline_rows(datasets: dict, grouping: bool = True) -> list[dict]:
    """Rule-based detection + string-similarity grouping (the offline demo model's grouping, which only
    merges case/spacing variants and one-edit typos)."""
    rows = []
    for name, (ds, gold) in datasets.items():
        row = {"config": "rule-baseline", "model": "rule-baseline", "provider": "rules", "knowledge": "none",
               "dataset": name, "format": FORMAT.get(name, ""), "run": 0, "cost_usd": 0}
        res = None if grouping_only(name) else detect_rules(ds)
        if res:
            write_run("rule-baseline", name, 0, res)
            row.update({"issues": len(res.issues), "verified": len(res.verified)})
        if res and gold is not None:
            s = score(res.flagged_cells(), gold, n_cells=len(ds.cells))
            row.update({k: s[k] for k in ("accuracy", "precision", "recall", "f1", "tp", "fp", "fn", "type_accuracy",
                                          "recall_syntactic", "recall_semantic")})
        if grouping and name in GROUPING_FIELDS:
            client = make_client(ModelSpec("string-similarity", "fake", "fake"))
            client.dataset = ds
            row.update(evaluate_grouping(name, ds, client)[0])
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
    """Per configuration: per-format means, a format score, and the combined score.

    Format score: tabular = mean detection F1 over its datasets; JSON = mean of detection F1
    (Hospital-JSON) and grouping accuracy (openFDA), whichever were measured. Combined = mean of the
    format scores, tabular and JSON weighted equally (only when every format was run)."""
    agg: dict[str, dict] = {}
    for cfg in dict.fromkeys(r["config"] for r in rows):
        cr = [r for r in rows if r["config"] == cfg]
        a: dict = {"model": cr[0]["model"], "knowledge": cr[0].get("knowledge"), "plan": cr[0].get("plan", "")}
        for f in formats:
            fr = [r for r in cr if r.get("format") == f]
            m = {"accuracy": _mean(_vals(fr, "accuracy")), "f1": _mean(_vals(fr, "f1")), "f1_txt": _mean_sd(_vals(fr, "f1")),
                 "precision": _mean(_vals(fr, "precision")), "recall": _mean(_vals(fr, "recall")),
                 "grp_acc": _mean(_vals(fr, "grouping_accuracy")),
                 "valid": _mean(_vals(fr, "schema_valid_rate")),
                 "latency": statistics.median(_vals(fr, "median_latency_s")) if _vals(fr, "median_latency_s") else None,
                 "cost": _mean(_vals(fr, "cost_usd")), "halluc": _mean(_vals(fr, "hallucination_rate"))}
            parts = [x for x in (m["f1"], m["grp_acc"]) if x is not None]
            m["score"] = statistics.mean(parts) if parts else None
            a[f] = m
        scores = [a[f]["score"] for f in formats]
        a["combined"] = {
            "score": statistics.mean(scores) if scores and all(x is not None for x in scores) else None,
            "valid": _mean(_vals(cr, "schema_valid_rate")),
            "latency": statistics.median(_vals(cr, "median_latency_s")) if _vals(cr, "median_latency_s") else None,
            "cost": _mean(_vals(cr, "cost_usd")),
        }
        agg[cfg] = a
    return agg


def select(agg: dict[str, dict], key: str) -> tuple[str | None, list[str], str]:
    """Apply the decision rule to one format ("tabular", "json") or to the combined score ("combined"):
    the cheapest configuration whose score is within MARGIN of the best, with valid-JSON rate >= MIN_VALID
    and median latency <= MAX_LATENCY. Returns (selected config, eligible configs, note)."""
    cands = {c: a[key] for c, a in agg.items() if c != "rule-baseline" and a.get(key, {}).get("score") is not None}
    if not cands:
        return None, [], "no scored runs"
    best = max(m["score"] for m in cands.values())
    eligible = [c for c, m in cands.items()
                if m["score"] >= best - MARGIN and (m["valid"] or 0) >= MIN_VALID
                and (m["latency"] is None or m["latency"] <= MAX_LATENCY)]
    if eligible:
        pick = min(eligible, key=lambda c: cands[c]["cost"] if cands[c]["cost"] is not None else float("inf"))
        return pick, eligible, "cheapest eligible"
    pick = max(cands, key=lambda c: cands[c]["score"])
    return pick, [], "no configuration met every condition; highest score chosen (report the trade-off)"


def summarize(rows: list[dict], datasets: list[str]) -> tuple[str, dict]:
    left_out = [d for d in datasets if d in EXCLUDED]
    datasets = [d for d in datasets if d not in EXCLUDED]
    rows = [r for r in rows if r.get("dataset") not in EXCLUDED]
    formats = sorted({FORMAT[d] for d in datasets})
    agg = aggregate(rows, formats)
    fmt = lambda x, d=3: "–" if x is None else f"{x:.{d}f}"
    lines = ["# FM selection results\n",
             f"Prompt version `{PROMPT_VERSION}` · datasets: {', '.join(datasets)} · generated {time.strftime('%Y-%m-%d %H:%M')}\n"]
    lines += [f"Not reported: {d}, because {EXCLUDED[d]}. Its rows stay in the runs CSV.\n" for d in left_out]
    selected: dict = {}

    # level 1: per dataset
    ds_cols = [d for d in datasets if any(r.get("dataset") == d for r in rows)]
    lines += ["## Per dataset (detection F1; grouping accuracy for openFDA)\n",
              "| Configuration | " + " | ".join(d + ("*" if d in NEEDS_OUTSIDE_SOURCES else "") for d in ds_cols) + " |",
              "|---|" + "---|" * len(ds_cols)]
    for cfg in agg:
        cells = []
        for d in ds_cols:
            dr = [r for r in rows if r["config"] == cfg and r.get("dataset") == d]
            v = _mean(_vals(dr, "grouping_accuracy")) if grouping_only(d) else _mean(_vals(dr, "f1"))
            cells.append(fmt(v))
        lines.append(f"| {cfg} | " + " | ".join(cells) + " |")
    if NEEDS_OUTSIDE_SOURCES & set(ds_cols):
        lines.append("\n\\* Many errors in these datasets come from conflicting sources and can't be verified from "
                     "the data alone; they lower every model's scores.\n")

    # level 2: per format
    for f in formats:
        lines += [f"## {f.capitalize()} data\n",
                  "| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | "
                  "Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for cfg, a in agg.items():
            m = a[f]
            lines.append(f"| {cfg} | {fmt(m['accuracy'])} | {fmt(m['precision'])} | {fmt(m['recall'])} | {m['f1_txt']} | "
                         f"{fmt(m['grp_acc'])} | {fmt(m['score'])} | {fmt(m['valid'])} | {fmt(m['halluc'])} | "
                         f"{fmt(m['cost'], 4)} | {fmt(m['latency'], 1)} |")
        pick, eligible, note = select(agg, f)
        lines += ["", f"Best for {f} data: **{pick or '–'}** ({note}; eligible: {', '.join(eligible) or 'none'})", ""]
        if pick:
            selected[f] = {"model": agg[pick]["model"], "knowledge": agg[pick]["knowledge"] == "docs",
                           "score": round(agg[pick][f]["score"], 4), "config": pick}

    # level 3: combined
    lines += ["## Combined (tabular and JSON weighted equally)\n",
              "| Configuration | " + " | ".join(f"{f.capitalize()} score" for f in formats) +
              " | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |",
              "|---|" + "---|" * (len(formats) + 4)]
    for cfg, a in agg.items():
        c = a["combined"]
        lines.append(f"| {cfg} | " + " | ".join(fmt(a[f]["score"]) for f in formats) +
                     f" | {fmt(c['score'])} | {fmt(c['valid'])} | {fmt(c['cost'], 4)} | {fmt(c['latency'], 1)} |")
    pick, eligible, note = select(agg, "combined")
    lines += ["", f"Eligible: {', '.join(eligible) or 'none'}  ", f"**Selected FM: {pick or '–'}** ({note})", ""]
    if pick:
        selected["overall"] = {"model": agg[pick]["model"], "knowledge": agg[pick]["knowledge"] == "docs",
                               "combined": round(agg[pick]["combined"]["score"], 4), "config": pick}
    lines += ["## Decision rule", "",
              f"Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 "
              f"(Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected "
              f"FM is the cheapest configuration whose combined score is within {MARGIN} of the best, with valid-JSON "
              f"rate >= {MIN_VALID} and median latency <= {MAX_LATENCY} s. Configurations that didn't run every "
              f"format have no combined score. The best configuration per format is reported as well. Cost includes "
              f"detection and grouping calls."]
    return "\n".join(lines) + "\n", selected


def main() -> None:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--datasets", nargs="*", default=DEFAULT_DATASETS)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--runs", type=int, default=None,
                    help="runs per dataset for every model (default: each model's plan in eval/models.json)")
    ap.add_argument("--knowledge", choices=["docs", "none", "both"], default=None,
                    help="documentation (docs), none, or both (ablation) for every model (default: each model's plan)")
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--no-grouping", action="store_true", help="skip category grouping (detection only)")
    ap.add_argument("--estimate", action="store_true", help="estimate tokens and cost without calling any model")
    ap.add_argument("--tag", default="selection", help="prefix for the result files")
    ap.add_argument("--few-shot", type=int, default=0, metavar="K",
                    help="K labelled demonstrations per field from records outside the sample (default 0: zero-shot)")
    ap.add_argument("--no-proposals", action="store_true",
                    help="skip the v15/v16 calls (proposed dependencies, trusted sources): reproduces the "
                         "v12/v13 pilots, whose saved answers are in colab/fm_cache.zip")
    args = ap.parse_args()
    if args.few_shot and args.split == "rest":
        sys.exit("--few-shot takes its demonstrations from the rest split; evaluate on dev or test")
    if args.few_shot and args.tag == "selection":
        sys.exit("--few-shot needs its own --tag (the zero-shot selection files are not overwritten)")

    datasets = {}
    for name in args.datasets:
        if name not in SPECS:
            sys.exit(f"unknown dataset {name}")
        ds = load_split(name, args.split)
        gold = None
        if not grouping_only(name):
            try:
                gold = load_gold(name, args.split)
            except NotLabelled as e:
                print(f"[{name}] not scored: {e}")
        datasets[name] = (ds, gold)
        what = ("grouping only" if grouping_only(name) else
                "no gold" if gold is None else f"{len(gold)} gold issue cells")
        print(f"[{name}] {len(ds.records)} records, {len(ds.cells)} cells, {what}, "
              f"knowledge file: {'yes' if load_knowledge(name) else 'no'}")

    plans = load_plans(args.runs, args.knowledge)
    if args.estimate:
        from eval.estimate import estimate, pipeline_calls, report
        models = load_models(args.models)
        needed = {k for s in models for k in plans[s.name].knowledge}
        calls = {(name, k): pipeline_calls(name, ds, k, not args.no_grouping)
                 for name, (ds, _) in datasets.items() for k in needed}
        rows = estimate(models, calls, plans)
        print("\n" + report(rows, f"Estimate over {len(datasets)} dataset(s), each model's plan "
                                  f"({'overridden on the command line' if args.runs or args.knowledge else 'eval/models.json'}); "
                                  f"prompt version {PROMPT_VERSION}. No model was called."))
        return

    specs = []
    for spec in load_models(args.models):
        why = usable(spec)
        print(f"skip {spec.name}: {why}") if why else specs.append(spec)
    if not specs:
        sys.exit("no usable models (set model ids in eval/models.json and API keys in .env)")

    def job(spec: ModelSpec) -> list[dict]:
        out = []
        plan = plans.get(spec.name, Plan())
        for use_k in plan.knowledge:
            for name, (ds, gold) in datasets.items():
                if not plan.covers(name):
                    continue
                for run in range(plan.runs):
                    row = run_one(spec, use_k, name, ds, gold, run, grouping=not args.no_grouping,
                                  few_shot=args.few_shot, proposals=not args.no_proposals)
                    row["plan"] = plan.describe()
                    print(f"  {row['config']:>32} {name:<14} run {run}: F1={row.get('f1', '–')} "
                          f"grouping={row.get('grouping_semantic', '–')} "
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
        rows += baseline_rows(datasets, grouping=not args.no_grouping)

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
