"""Recommendation usefulness from the analyst's decisions in the app (logs/decisions.jsonl).

    python -m eval.decisions                      # all logged sessions with a real FM
    python -m eval.decisions --dataset petnames   # one dataset
    python -m eval.decisions --include-demo       # also sessions with the offline demo model

Reports, from what the analyst actually did (nothing is re-run, no model is called):
  * usefulness of recommendations: accepted as suggested / modified / rejected, overall, per model, per issue
    type and per dataset, plus how modifications changed the suggestion (other operation vs other values)
  * learning from feedback: the same rates for suggestions made with no earlier feedback in the session vs
    suggestions made after it (feedback_items_used > 0). This is observational, not a controlled experiment:
    later suggestions are also about different issues.
  * the other review steps: questions, comments, re-analyses with feedback, category grouping (mappings the
    analyst corrected), format standardisers (applied vs skipped) and JSON repairs.

Writes eval/results/decisions_summary.md (or --out).
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "decisions.jsonl"
OUT = ROOT / "eval" / "results" / "decisions_summary.md"
DEMO = "Offline demo (no API)"
ISSUE_DECISIONS = ("accepted", "modified", "rejected")


def read(path: Path, include_demo: bool = False, dataset: str | None = None) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (include_demo or e.get("model") != DEMO) and (dataset is None or e.get("dataset") == dataset):
            out.append(e)
    return out


def rates(events: list[dict]) -> dict:
    """Shares of accepted / modified / rejected among issue decisions."""
    c = Counter(e["decision"] for e in events if e.get("decision") in ISSUE_DECISIONS)
    n = sum(c.values())
    out = {"n": n, **{k: c[k] for k in ISSUE_DECISIONS}}
    for k in ISSUE_DECISIONS:
        out[f"{k}_rate"] = round(c[k] / n, 3) if n else None
    out["useful_rate"] = round((c["accepted"] + c["modified"]) / n, 3) if n else None  # kept in some form
    return out


def modification_kind(e: dict) -> str:
    rec, fin = e.get("recommended") or {}, e.get("final") or {}
    if not rec:
        return "no suggestion"
    if rec.get("op") != fin.get("op"):
        return f"operation changed ({rec.get('op')} -> {fin.get('op')})"
    return f"values changed ({fin.get('op')})"


def by(events: list[dict], key) -> dict[str, dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for e in events:
        if e.get("decision") in ISSUE_DECISIONS:
            groups[str(key(e) or "—")].append(e)
    return {k: rates(v) for k, v in sorted(groups.items(), key=lambda x: -len(x[1]))}


def feedback_phase(e: dict) -> str:
    return "after feedback" if (e.get("feedback_items_used") or 0) > 0 else "no earlier feedback"


def _pct(x) -> str:
    return "–" if x is None else f"{x:.0%}"


def _table(title: str, groups: dict[str, dict], label: str) -> list[str]:
    if not groups:
        return []
    lines = [f"### {title}", "", f"| {label} | Decisions | Accepted | Modified | Rejected | Kept (acc. + mod.) |",
             "|---|---|---|---|---|---|"]
    for k, r in groups.items():
        lines.append(f"| {k} | {r['n']} | {_pct(r['accepted_rate'])} | {_pct(r['modified_rate'])} | "
                     f"{_pct(r['rejected_rate'])} | {_pct(r['useful_rate'])} |")
    return lines + [""]


def summarize(events: list[dict]) -> tuple[str, dict]:
    issue = [e for e in events if e.get("decision") in ISSUE_DECISIONS]
    overall = rates(issue)
    kinds = Counter(e.get("decision") for e in events)
    sessions = {(e.get("dataset"), e.get("model")) for e in events}
    data = {"overall": overall, "by_model": by(issue, lambda e: e.get("model")),
            "by_issue_type": by(issue, lambda e: e.get("issue_type")),
            "by_dataset": by(issue, lambda e: e.get("dataset")),
            "by_feedback": by(issue, feedback_phase),
            "modifications": dict(Counter(modification_kind(e) for e in issue if e["decision"] == "modified")),
            "reasons_given": sum(1 for e in issue if e["decision"] == "rejected" and e.get("reason")),
            "events": dict(kinds)}

    grouping = [e for e in events if e.get("decision") == "standardized"]
    n_map = sum(e.get("n_distinct_values") or 0 for e in grouping)
    n_fix = sum(e.get("n_corrected_by_analyst") or 0 for e in grouping)
    formats = [e for e in events if e.get("decision") in ("format_standardized", "format_rejected")]
    repairs = [e for e in events if e.get("decision") == "json_repaired"]
    data.update({"grouping": {"fields": len(grouping), "values_mapped": n_map, "corrected_by_analyst": n_fix},
                 "formats": dict(Counter(e["decision"] for e in formats)),
                 "json_repairs": {"n": len(repairs), "content_preserved": sum(bool(e.get("content_preserved")) for e in repairs)}})

    lines = ["# Recommendation usefulness (analyst decisions in the app)", "",
             f"{len(events)} logged events from {len(sessions)} dataset x model session(s); "
             f"{overall['n']} decisions on recommended fixes. Source: logs/decisions.jsonl.", ""]
    if not overall["n"]:
        lines += ["No accept / modify / reject decisions logged yet: review issues in the app first.", ""]
    else:
        lines += [f"**Overall:** {_pct(overall['accepted_rate'])} accepted as suggested, "
                  f"{_pct(overall['modified_rate'])} modified, {_pct(overall['rejected_rate'])} rejected "
                  f"(kept in some form: {_pct(overall['useful_rate'])}).", ""]
        lines += _table("By model", data["by_model"], "Model")
        lines += _table("By issue type", data["by_issue_type"], "Issue type")
        lines += _table("By dataset", data["by_dataset"], "Dataset")
        lines += _table("Learning from feedback (observational: later suggestions are about other issues)",
                        data["by_feedback"], "Suggestion made")
        if data["modifications"]:
            lines += ["### How the analyst modified suggestions", ""]
            lines += [f"- {k}: {v}" for k, v in sorted(data["modifications"].items(), key=lambda x: -x[1])] + [""]
    lines += ["### Other review steps", "",
              f"- Questions asked (\"Why?\"): {kinds.get('asked', 0)}; comments: {kinds.get('comment', 0)}; "
              f"rejections with a reason: {data['reasons_given']}",
              f"- Re-analysed with feedback: {kinds.get('reanalysed', 0)}",
              f"- Category grouping: {len(grouping)} field(s) applied, {n_fix} of {n_map} value mappings corrected "
              f"by the analyst" + (f" ({n_fix / n_map:.0%})" if n_map else ""),
              f"- Format standardisers: {data['formats'].get('format_standardized', 0)} applied, "
              f"{data['formats'].get('format_rejected', 0)} skipped",
              f"- JSON repairs used: {len(repairs)} ({data['json_repairs']['content_preserved']} with every word and "
              "number kept)", ""]
    return "\n".join(lines), data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", type=Path, default=LOG)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--dataset")
    ap.add_argument("--include-demo", action="store_true", help="include sessions with the offline demo model")
    args = ap.parse_args()
    text, _ = summarize(read(args.log, args.include_demo, args.dataset))
    args.out.write_text(text)
    print(text)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
