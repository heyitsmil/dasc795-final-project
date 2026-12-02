"""Pre-run cost estimate for the FM selection: no model is called.

The real prompts are built for every dataset (with the offline demo model standing in for the FM, so
the number of calls follows the same pipeline), and their size gives the input tokens. Output tokens
can't be known in advance: they come from your earlier calls in logs/fm_calls.jsonl when there are any
for that model (calibrated), otherwise from conservative per-stage defaults that allow for reasoning
tokens (billed as output). Run the debug check once per model first and the estimate becomes calibrated.

Token counts differ between providers' tokenizers (roughly +/-30%); treat the result as a range.
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from pathlib import Path

from eval.datasets import ROOT, SPECS, load_knowledge
from eval.grouping import GROUPING_FIELDS, evaluate_grouping
from fmclean.detect import detect
from fmclean.fm.client import ModelSpec
from fmclean.fm.fake import FakeClient

CHARS_PER_TOKEN = 3.5  # compact JSON is token-dense; errs on the high side
# Output tokens per call by stage, including reasoning tokens. Deliberately generous.
DEFAULT_OUTPUT = {"A": 3000, "B": 1500, "B:cross": 1500, "B:deps": 1500, "S1": 2500, "S2": 4000, "C": 800, "B:propose": 600, "B:authority": 500}
LOG = ROOT / "logs" / "fm_calls.jsonl"


def stage_kind(stage: str) -> str:
    if stage.startswith("B:cross"):
        return "B:cross"
    if stage.startswith("B:deps"):
        return "B:deps"
    if stage.startswith("B:propose"):
        return "B:propose"
    if stage.startswith("B:authority"):
        return "B:authority"
    return re.split(r"[:]", stage, maxsplit=1)[0] or "?"


class EstimatingClient(FakeClient):
    """Runs the pipeline with demo answers and records each call's stage and prompt size."""

    def __init__(self):
        super().__init__(ModelSpec("estimate", "fake", "fake"), use_cache=False, log_path=os.devnull)
        self.calls: list[tuple[str, int]] = []

    def complete_json(self, system, user, schema, *, schema_name="output", stage="", run=0):
        self.calls.append((stage_kind(stage), round((len(system) + len(user)) / CHARS_PER_TOKEN)))
        return super().complete_json(system, user, schema, schema_name=schema_name, stage=stage, run=run)


def pipeline_calls(name: str, ds, use_knowledge: bool, grouping: bool = True) -> list[tuple[str, int]]:
    """(stage kind, input tokens) for one run of one dataset."""
    client = EstimatingClient()
    client.dataset = ds
    knowledge = load_knowledge(name) if use_knowledge else None
    if SPECS[name]["gold"] != "grouping":  # grouping-only datasets skip detection
        detect(ds, client, knowledge=knowledge)
    b = [t for k, t in client.calls if k == "B"]
    if b:  # a real FM usually finds relationships -> one cross-field call (the demo never does)
        client.calls.append(("B:cross", max(b)))
    if grouping and name in GROUPING_FIELDS:
        evaluate_grouping(name, ds, client, knowledge)
    return client.calls


def calibration(model_name: str, log_path: Path = LOG) -> tuple[dict[str, float], int]:
    """Mean output tokens per stage kind from earlier successful calls of this model."""
    if not Path(log_path).exists():
        return {}, 0
    seen: dict[str, list[int]] = defaultdict(list)
    for line in Path(log_path).read_text().splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("name") == model_name and not e.get("error") and e.get("output_tokens") and e.get("stage") != "check":
            seen[stage_kind(e["stage"])].append(e["output_tokens"])
    return {k: sum(v) / len(v) for k, v in seen.items()}, sum(len(v) for v in seen.values())


def estimate(specs: list[ModelSpec], calls: dict[tuple[str, bool], list[tuple[str, int]]], plans: dict,
             log_path: Path = LOG) -> list[dict]:
    """calls: (dataset, knowledge on/off) -> the calls of one run. plans: model name -> Plan (runs,
    knowledge settings, formats), as in eval/run_selection.py."""
    rows = []
    for spec in specs:
        plan = plans[spec.name]
        cal, n_cal = calibration(spec.name, log_path)
        n_calls = in_tok = out_tok = 0
        for (dataset, use_k), dataset_calls in calls.items():
            if use_k not in plan.knowledge or not plan.covers(dataset):
                continue
            for kind, t in dataset_calls:
                n_calls += plan.runs
                in_tok += t * plan.runs
                # a recommendation (C) not yet calibrated for this model: like its Stage B answers
                fallback = cal.get("B") if kind == "C" and "B" in cal else DEFAULT_OUTPUT.get(kind, 1500)
                out_tok += cal.get(kind, fallback) * plan.runs
        cost = None
        if spec.price_in is not None and spec.price_out is not None:
            cost = (in_tok * spec.price_in + out_tok * spec.price_out) / 1e6
        rows.append({"model": spec.name, "model_id": spec.model, "plan": plan.describe(), "calls": n_calls,
                     "input_tokens": round(in_tok),
                     "output_tokens": round(out_tok), "cost_usd": None if cost is None else round(cost, 4),
                     "output_basis": f"calibrated from {n_cal} calls" if n_cal else "defaults (no earlier calls)"})
    return rows


def report(rows: list[dict], header: str) -> str:
    lines = [header, "", f"{'model':<20} {'plan':<38} {'calls':>6} {'output tok':>11} {'est. cost':>11}  output basis"]
    for r in rows:
        cost = "price not set" if r["cost_usd"] is None else f"${r['cost_usd']:.2f}"
        if r["model_id"] == "TODO":
            cost = "id not set"
        lines.append(f"{r['model']:<20} {r.get('plan', ''):<38} {r['calls']:>6} {r['output_tokens']:>11,} "
                     f"{cost:>11}  {r['output_basis']}")
    known = [r["cost_usd"] for r in rows if r["cost_usd"] is not None and r["model_id"] != "TODO"]
    if known:
        lines += ["", f"Total for priced models: ${sum(known):.2f}  (likely range ${sum(known) * 0.7:.2f}"
                      f"–${sum(known) * 1.3:.2f}; re-runs of cached calls are free)"]
    return "\n".join(lines)
