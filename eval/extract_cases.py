"""Pull the presentation's example cases from a selection run: real errors, what the FM found, what it
recommended, and whether the result matches the correct value.

  python -m eval.extract_cases --model gpt-6-luna        # after: python -m eval.run_selection
  -> eval/results/cases_<model>.md and .json

Detection and grouping reuse the run's cached answers (same prompts, run index and knowledge setting), so
they cost nothing; only the recommendation for each case's issue is a new call (a few cents).

Cases (fixed in advance, as on the slides):
  Case 1  Beers     fields ounces, abv, ibu, city        detection -> recommendation
  Case 2  Hospital  fields type, emergency_service, owner, score
  Case 3  openFDA   drug names of three FDA groups       category grouping
For each detection field the first real error (dev split, record order) that a verified issue covers is
shown; if the FM missed every error in that field, the first error is shown as missed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from eval.datasets import ROOT, load_knowledge, load_split
from eval.grouping import grouping_truth
from eval.run_selection import load_models, load_plans
from eval.score import benchmark_diff
from fmclean.actions import preview
from fmclean.detect import detect
from fmclean.fm.client import ModelSpec, load_env, make_client
from fmclean.profile import as_text
from fmclean.recommend import recommend
from fmclean.records import cell_id
from fmclean.selectors import describe
from fmclean.standardize import map_all, propose

RESULTS = ROOT / "eval" / "results"
DETECTION_CASES = {"beers": ["ounces", "abv", "ibu", "city"],
                   "hospital": ["type", "emergency_service", "owner", "score"]}
GROUPING_CASES = {"openfda_grouping": ("patient.drug[].medicinalproduct", ["DENOSUMAB", "ZOLPIDEM TARTRATE", "EVOLOCUMAB"])}


def _client(spec: ModelSpec, ds):
    client = make_client(spec)
    if spec.provider == "fake":
        client.dataset = ds
    return client


def detection_cases(name: str, fields: list[str], spec: ModelSpec, knowledge: bool = True, run: int = 0,
                    split: str = "dev") -> list[dict]:
    ds = load_split(name, split)
    client = _client(spec, ds)
    know = load_knowledge(name) if knowledge else None
    res = detect(ds, client, run=run, knowledge=know)
    semantic = {f.get("field"): f for f in (res.semantic or {}).get("fields", [])}
    order = {r: i for i, r in enumerate(ds.records)}
    errors = sorted(((k, d, c) for k, (d, c) in benchmark_diff(name).items() if k[0] in ds.records),
                    key=lambda x: order[x[0][0]])
    out = []
    for f in fields:
        if f not in ds.fields:
            out.append({"dataset": name, "field": f, "note": "field not in this dataset"})
            continue
        field_errors = [e for e in errors if e[0][1] == f]
        if not field_errors:
            out.append({"dataset": name, "field": f, "note": "no errors in this split"})
            continue
        covered = [(e, i) for e in field_errors for i in res.verified if e[0] in set(i.cells)]
        (key, dirty, clean), issue = covered[0] if covered else (field_errors[0], None)
        row = {"dataset": name, "field": ds.labels.get(f, f), "cell": cell_id(key), "before": dirty, "correct": clean,
               "found": issue is not None, "errors_in_field": len(field_errors),
               "errors_found_in_field": len({e[0] for e, _ in covered})}
        if issue is not None:
            rec = recommend(ds, issue, client, semantic.get(f), knowledge=know, run=run)
            after = None
            if rec.action:
                after = preview(ds, [key], rec.action)[0]["after"]
            detail = ""
            if rec.action and rec.action.op == "map_values":
                detail = next((f"{m['from']!r} → {m.get('to')!r}" for m in rec.action.mapping if m["from"] == dirty), "")
            elif rec.action and rec.action.op == "regex_replace":
                detail = f"/{rec.action.pattern}/ → {rec.action.replacement!r}"
            row.update(issue_type=issue.issue_type, explanation=issue.explanation, selector=describe(issue.selector),
                       evidence=issue.evidence_ids[:3], issue_cells=len(issue.cells),
                       action=rec.action.op if rec.action else None, action_detail=detail,
                       recommendation=rec.explanation, risk=rec.risk, fm_after=after,
                       matches_correct=(as_text(after).strip() == clean.strip()) if after is not None
                       and not str(after).startswith("(") else None)
        out.append(row)
    return out


def grouping_cases(name: str, field: str, groups: list[str], spec: ModelSpec, knowledge: bool = True,
                   run: int = 0, split: str = "dev") -> list[dict]:
    ds = load_split(name, split)
    client = _client(spec, ds)
    know = load_knowledge(name) if knowledge else None
    plan = map_all(ds, propose(ds, field, client, None, know, run=run), client, know, run=run)
    truth, _ = grouping_truth(name, ds, field)
    out = []
    for g in groups:
        names = Counter(as_text(ds.cells[c]) for c, t in truth.items() if t == g)
        cats = {v: plan.mapping.get(v, plan.unknown_label) for v in names}
        out.append({"dataset": name, "fda_name": g, "raw_names": dict(names), "fm_category": cats,
                    "all_in_one_category": len(set(cats.values())) == 1 and plan.unknown_label not in cats.values()
                    if names else None,
                    "note": "" if names else "this group doesn't occur in the selection split"})
    return out


def to_markdown(model: str, det: list[dict], grp: list[dict]) -> str:
    lines = [f"# Example cases: {model}\n"]
    for name in dict.fromkeys(r["dataset"] for r in det):
        lines += [f"## {name}\n", "| Field | Before | What the FM found | Recommended action | FM result | Correct | Match |",
                  "|---|---|---|---|---|---|---|"]
        for r in (x for x in det if x["dataset"] == name):
            if "note" in r:
                lines.append(f"| {r['field']} | – | {r['note']} | | | | |")
                continue
            found = (f"{r['issue_type']}: {r['explanation']} ({r['issue_cells']} values; {r['selector']})"
                     if r["found"] else "**missed**")
            action = f"{r.get('action') or '–'} {r.get('action_detail') or ''}".strip()
            match = {True: "yes", False: "no", None: "–"}[r.get("matches_correct")]
            lines.append(f"| {r['field']} | `{r['before']}` | {found} | {action} | `{r.get('fm_after', '–')}` | "
                         f"`{r['correct']}` | {match} |")
        lines.append("")
    for r in grp:
        lines += [f"## {r['dataset']}: {r['fda_name']}\n", "| Raw name | Count | FM category |", "|---|---|---|"]
        lines += [f"| {v} | {n} | {r['fm_category'][v]} |" for v, n in r["raw_names"].items()] or [f"| {r['note']} | | |"]
        lines += ["", f"All in one category: {r['all_in_one_category']}", ""]
    return "\n".join(lines)


def main() -> None:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="a model name from eval/models.json (or fake)")
    ap.add_argument("--no-knowledge", action="store_true", help="use the run without the data's documentation")
    ap.add_argument("--run", type=int, default=0)
    ap.add_argument("--split", default="dev")
    args = ap.parse_args()
    [spec] = load_models([args.model])
    plan = load_plans().get(spec.name)
    knowledge = not args.no_knowledge and (plan is None or True in plan.knowledge)
    det = [r for name, fields in DETECTION_CASES.items()
           if plan is None or plan.covers(name)
           for r in detection_cases(name, fields, spec, knowledge, args.run, args.split)]
    grp = [r for name, (field, groups) in GROUPING_CASES.items()
           if plan is None or plan.covers(name)
           for r in grouping_cases(name, field, groups, spec, knowledge, args.run, args.split)]
    RESULTS.mkdir(parents=True, exist_ok=True)
    md = to_markdown(spec.name, det, grp)
    (RESULTS / f"cases_{spec.name}.md").write_text(md)
    (RESULTS / f"cases_{spec.name}.json").write_text(json.dumps({"detection": det, "grouping": grp}, indent=1, default=str))
    print(md)
    print(f"\nwrote eval/results/cases_{spec.name}.md and .json", file=sys.stderr)


if __name__ == "__main__":
    main()
