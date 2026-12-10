"""How useful the suggestions were, from the analyst's decisions in the app (logs/decisions.jsonl).

    python -m eval.decisions --dataset petnames

Reports the share accepted, modified or rejected (overall, per model and per issue type) and the other
steps taken. Writes eval/results/decisions_summary.md.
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
    """Shares of accepted / modified / rejected among the issue decisions."""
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


IDLE_MIN = 5  # a gap of more than this many minutes with no action and no model call is a break, not work
CALLS = ROOT / "logs" / "fm_calls.jsonl"


def read_calls(path: Path) -> list[dict]:
    """Model calls (time = when the answer arrived, latency_s = how long it took)."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("time"):
            out.append(e)
    return out


def timing(events: list[dict], calls: list[dict] | None = None, idle_min: float = IDLE_MIN) -> dict:
    """Active time per round. Each "Find issues" run starts a round, at the "analysed" event's time minus its
    duration; the round lasts until the next round starts. Within a round, time counts as work while the model is
    answering (the analysis, and any model call in the log, such as grouping or a "why" question) and between
    two of the analyst's actions that are at most idle_min minutes apart. Longer gaps are breaks and are not
    counted, nor is anything after the round's last action. Waiting for the model is the time a call was running;
    the rest of the active time is the analyst's."""
    from datetime import datetime, timedelta
    t = lambda x: datetime.fromisoformat(x)
    out = {}
    for key in sorted({(e.get("dataset"), e.get("model")) for e in events}, key=str):
        ev = sorted((e for e in events if (e.get("dataset"), e.get("model")) == key and e.get("time")),
                    key=lambda e: t(e["time"]))
        starts = [t(e["time"]) - timedelta(seconds=e.get("seconds") or 0) for e in ev if e.get("decision") == "analysed"]
        runs = [e for e in ev if e.get("decision") == "analysed"]
        for i, (start, run) in enumerate(zip(starts, runs), 1):
            end = starts[i] if i < len(starts) else None
            inside = lambda x: start <= x and (end is None or x < end)
            busy = [(start, t(run["time"]))]  # the analysis itself
            busy += [(t(c["time"]) - timedelta(seconds=c.get("latency_s") or 0), t(c["time"]))
                     for c in calls or [] if c.get("model") == key[1] and inside(t(c["time"]))
                     and t(c["time"]) > t(run["time"])]
            busy.sort()
            merged = []  # model-busy time, overlaps merged
            for s_, e_ in busy:
                if merged and s_ <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], e_))
                else:
                    merged.append((s_, e_))
            points = sorted({start} | {t(e["time"]) for e in ev if inside(t(e["time"]))}
                            | {x for iv in merged for x in iv})
            covered = lambda a, b: any(s_ <= a and b <= e_ for s_, e_ in merged)
            active = sum((b - a).total_seconds() for a, b in zip(points, points[1:])
                         if covered(a, b) or (b - a).total_seconds() <= idle_min * 60)
            model = sum((e_ - s_).total_seconds() for s_, e_ in merged)
            out[f"{key[0]} / {key[1]} / round {i}"] = {
                "total_min": round(active / 60, 1), "model_min": round(model / 60, 1),
                "review_min": round(max(active - model, 0) / 60, 1), "issues": run.get("issues") or 0,
                "model_calls": (run.get("model_calls") or 0) + len(busy) - 1}
    return out


def drop_excluded(events: list[dict], calls: list[dict] | None) -> tuple[list[dict], list[dict], list[dict]]:
    """Leave out stretches of a session the analyst chose to exclude. An "excluded" event in the log gives the
    stretch (from, to) and the reason; the events and model calls inside it are kept in the logs but not counted.
    Returns (events, calls, exclusions)."""
    excl = [e for e in events if e.get("decision") == "excluded"]
    inside = lambda x: any(w["from"] <= x <= w["to"] for w in excl)
    events = [e for e in events if e.get("decision") != "excluded" and not inside(e.get("time", ""))]
    calls = [c for c in calls or [] if not inside(c.get("time", ""))]
    return events, calls, excl


def summarize(events: list[dict], calls: list[dict] | None = None) -> tuple[str, dict]:
    events, calls, excluded = drop_excluded(events, calls)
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
    data["timing"] = timing(events, calls)
    if data["timing"]:
        lines += ["### Time spent", "", "| Round | Total (min) | Waiting for the model | Reviewing | Issues | Model calls |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {k} | {v['total_min']} | {v['model_min']} | {v['review_min']} | {v['issues']} | {v['model_calls']} |"
                  for k, v in data["timing"].items()]
        tot = {x: round(sum(v[x] for v in data["timing"].values()), 1) for x in ("total_min", "model_min", "review_min")}
        n_iss = sum(v["issues"] for v in data["timing"].values())
        n_calls = sum(v["model_calls"] for v in data["timing"].values())
        lines += [f"| **All rounds** | {tot['total_min']} | {tot['model_min']} | {tot['review_min']} | {n_iss} | {n_calls} |",
                  "", f"Each Find issues run is a round. Only active time counts: model calls, and gaps of at most {IDLE_MIN} "
                  "minutes between the analyst's actions; longer gaps are breaks. Model calls include grouping and "
                  "\"why\" questions when the call log is given.", ""]
    if excluded:
        lines += ["### Excluded", ""] + [f"- {w['from']} to {w['to']}: {w.get('reason', '')}" for w in excluded] + [""]
    data["excluded"] = excluded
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
    ap.add_argument("--calls", type=Path, default=CALLS, help="model call log, for the time spent waiting")
    ap.add_argument("--include-demo", action="store_true", help="include sessions with the offline demo model")
    args = ap.parse_args()
    text, _ = summarize(read(args.log, args.include_demo, args.dataset), read_calls(args.calls))
    args.out.write_text(text)
    print(text)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
