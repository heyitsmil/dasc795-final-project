"""Feedback demo: one analyst question and one rejection with a reason, and what they change.

    python -m scripts.feedback_demo                # Beers dev, Claude Haiku 5.5 -> eval/results/feedback_demo_beers.md

What it does, as the app would in one session:
  1. detect issues and recommend a fix for each (no feedback);
  2. the analyst asks "Why?" on one recommendation and rejects it with a reason;
  3. "Update suggestions": every recommendation is asked again, now with the session's feedback in the prompt;
  4. both sets of recommendations are applied (every change accepted) and scored against the clean file,
     for the field the feedback was about and for the whole dataset.

This is a single-session demonstration on dev records, not part of the evaluation: the test run used no analyst,
and feedback is never carried across sessions or datasets. Answers are cached, so a replay is free.
"""
from __future__ import annotations

import argparse
import collections

from eval.datasets import ROOT, load_knowledge, load_split
from eval.run_cleaning import NO_CHANGE_OPS, clean_cells, cleaning_scores
from eval.run_selection import load_models
from fmclean.actions import apply
from fmclean.detect import detect
from fmclean.feedback import Feedback
from fmclean.fm.client import load_env, make_client
from fmclean.profile import as_text
from fmclean.recommend import explain, recommend

RESULTS = ROOT / "eval" / "results"


def recommend_all(ds, issues, client, sem, knowledge, feedback: Feedback | None):
    return {i.id: recommend(ds, i, client, sem.get(i.field), knowledge=knowledge,
                            feedback=(feedback.summarize(i.field) or None) if feedback else None) for i in issues}


def scores(ds, issues, recs, clean, field: str) -> tuple[dict, dict]:
    accepted = [(i.id, i.cells, recs[i.id].action) for i in issues
                if recs[i.id].action is not None and recs[i.id].action.op not in NO_CHANGE_OPS]
    cleaned, _ = apply(ds, accepted)
    keep = lambda d: {k: v for k, v in d.items() if k[1] == field}
    return (cleaning_scores(ds.cells, cleaned.cells, clean),
            cleaning_scores(keep(ds.cells), keep(cleaned.cells), keep(clean)))


def per_field(ds, issues, recs, clean) -> dict[str, tuple[int, int]]:
    """field -> (errors fixed, changes that made a value wrong)."""
    accepted = [(i.id, i.cells, recs[i.id].action) for i in issues
                if recs[i.id].action is not None and recs[i.id].action.op not in NO_CHANGE_OPS]
    cleaned, _ = apply(ds, accepted)
    t = lambda d, k: as_text(d.get(k))
    fixed = collections.Counter(k[1] for k in clean if t(ds.cells, k) != t(clean, k) and t(cleaned.cells, k) == t(clean, k))
    broke = collections.Counter(k[1] for k in cleaned.cells
                                if t(cleaned.cells, k) != t(ds.cells, k) and t(cleaned.cells, k) != t(clean, k))
    return {f: (fixed[f], broke[f]) for f in sorted(set(fixed) | set(broke))}


def run(ds, client, knowledge, clean, issue_id: str, question: str, reason: str) -> dict:
    res = detect(ds, client, knowledge=knowledge)
    sem = {f.get("field"): f for f in (res.semantic or {}).get("fields", [])}
    issues = res.verified
    before = recommend_all(ds, issues, client, sem, knowledge, None)
    target = next(i for i in issues if i.id == issue_id)
    answer = explain(target, before[target.id], client, question, knowledge)
    fb = Feedback()
    fb.add("question", target.field, target.issue_type, question)
    suggested = before[target.id].action
    fb.add("rejected", target.field, target.issue_type, reason, f"rejected suggested {suggested.op}" if suggested else "")
    after = recommend_all(ds, issues, client, sem, knowledge, fb)
    calls = res.calls + [r.call for r in [*before.values(), *after.values()] if r.call] + [answer]
    return {"issues": issues, "target": target, "before": before, "after": after,
            "answer": answer.data if isinstance(answer.data, dict) else {}, "feedback": fb.summarize(target.field),
            "scores_before": scores(ds, issues, before, clean, target.field),
            "scores_after": scores(ds, issues, after, clean, target.field), "calls": calls,
            "fields_before": per_field(ds, issues, before, clean), "fields_after": per_field(ds, issues, after, clean)}


def report(out: dict, model: str, dataset: str, spec) -> str:
    t = out["target"]
    field_issues = [i for i in out["issues"] if i.field == t.field]
    sample = lambda r: ", ".join(f"`{p['before']}` → `{p['after']}`" for p in r.preview[:3]) if r.action else (r.error or "–")
    (all_b, fld_b), (all_a, fld_a) = out["scores_before"], out["scores_after"]
    costs = [c.cost(spec) for c in out["calls"]]
    lines = [f"# Feedback demo: {dataset}, {model}", "",
             "One session on dev records: the analyst asks *Why?* on one recommendation and rejects it with a reason; "
             "*Update suggestions* asks for every recommendation again with that feedback. Every recommended change is "
             "accepted and scored against the clean file (strict). A demonstration, not part of the evaluation.",
             f"Generated by `python -m scripts.feedback_demo`. {len(out['calls'])} calls, "
             f"{sum(c.cached for c in out['calls'])} from the cache"
             + (f", ${sum(costs):.4f}." if all(c is not None for c in costs) else "."), "",
             f"## 1. The analyst asks why (issue `{t.id}`, field `{t.field}`)", "",
             f"> {out['answer'].get('answer', '(no answer)')}", "",
             "## 2. The feedback sent with the next suggestions", "", "```", out["feedback"], "```", "",
             f"## 3. Suggestions for `{t.field}` before and after", "",
             "| Issue | Cells | Before feedback | After feedback |", "|---|---|---|---|"]
    for i in field_issues:
        lines.append(f"| {i.id} | {len(i.cells)} | {out['before'][i.id].action.op if out['before'][i.id].action else '–'}: "
                     f"{sample(out['before'][i.id])} | {out['after'][i.id].action.op if out['after'][i.id].action else '–'}: "
                     f"{sample(out['after'][i.id])} |")
    row = lambda name, s: (f"| {name} | {s['clean_precision']:.3f} | {s['clean_recall']:.3f} | {s['clean_f1']:.3f} | "
                           f"{s['n_correct']}/{s['n_wrong']} |")
    lines += ["", "## 4. Effect on the cleaned data (strict cleaning scores)", "",
              "| | Precision | Recall | F1 | Errors fixed |", "|---|---|---|---|---|",
              row(f"`{t.field}`, before", fld_b), row(f"`{t.field}`, after", fld_a),
              row(f"all of {dataset}, before", all_b), row(f"all of {dataset}, after", all_a), "",
              "## 5. Per field: errors fixed / changes that made a value wrong", "",
              "Feedback is sent with every later suggestion (entries about the same field first), so it can also "
              "change suggestions for other fields.", "",
              "| Field | Before | After |", "|---|---|---|"]
    fb, fa = out["fields_before"], out["fields_after"]
    for f in sorted(set(fb) | set(fa)):
        b_, a_ = fb.get(f, (0, 0)), fa.get(f, (0, 0))
        lines.append(f"| `{f}` | {b_[0]} / {b_[1]} | {a_[0]} / {a_[1]} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--dataset", default="beers")
    ap.add_argument("--issue", default="B5-C2", help="the recommendation the analyst questions and rejects")
    ap.add_argument("--question", default="Why 12.0 and not 12?")
    ap.add_argument("--reason", default="write sizes as whole numbers without .0, e.g. 12")
    args = ap.parse_args()
    load_env()
    spec = load_models([args.model])[0]
    ds = load_split(args.dataset, "dev")
    out = run(ds, make_client(spec), load_knowledge(args.dataset), clean_cells(args.dataset, ds),
              args.issue, args.question, args.reason)
    text = report(out, args.model, args.dataset, spec)
    path = RESULTS / f"feedback_demo_{args.dataset}.md"
    path.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
