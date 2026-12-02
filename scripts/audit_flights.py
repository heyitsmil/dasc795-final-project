"""Audit of the Flights benchmark: what its errors are, how reliable each source is, and what voting can fix.

    python -m scripts.audit_flights           # writes eval/results/flights_audit.md

Only the dev and rest records are read (the test records stay unseen until the final evaluation).
Findings:
  * unlike Rayyan, the clean file is one consistent truth: every flight has one value per time field;
  * the errors are sources disagreeing (a different time, an empty time), plus a few format errors
    (a date stuck to the time, a note, text instead of a time);
  * sources differ hugely in accuracy, and the airlines' own websites are almost always right;
  * "trust the flight's own airline site, else the plurality of sources" beats the published cleaners
    without any labels, but only when enough records about each flight are available.
The airline-site rule here is hand-written for the audit (source name = airline code); the tool itself
asks the FM which sources are authoritative and lets Python check it (fmclean/authority.py).
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

from eval.datasets import ROOT, load_dataset, split_ids
from eval.score import benchmark_diff
from fmclean.profile import as_text
from fmclean.records import parse_cell_id

OUT = ROOT / "eval" / "results" / "flights_audit.md"
RUNS = ROOT / "eval" / "results" / "cleaning_runs"
TIMES = ["sched_dep_time", "act_dep_time", "sched_arr_time", "act_arr_time"]
DUPLICATE_RUNS = {"cleaning_dev_anthropic", "cleaning_dev_haiku", "cleaning_dev_openai"}  # merged into cleaning_dev
TIME = re.compile(r"^\d{1,2}:\d{2}\s?[ap]\.?m?\.?$", re.I)


def kind(dirty: str, clean: str) -> str:
    d = dirty.strip()
    if not d:
        return "empty -> time"
    if TIME.match(d):
        return "a valid but different time"
    if re.match(r"^\d{1,2}:\d{2}\s?[ap]\.?m?\.?\s*[A-Z][a-z]{2} \d", d):
        return "a date stuck to the time"
    if "(" in d:
        return "a note with the time"
    if not re.search(r"\d", d):
        return "text instead of a time"
    return "other format"


def own_airline(src: str, flight: str) -> bool:
    """The audit's hand-written authority rule: the source is the website of the airline flying the flight."""
    return src.lower() == flight.split("-", 1)[0].lower()


def vote(ds, records: set[str], authority: bool) -> dict[tuple, str]:
    """(flight, field) -> the value chosen from the given records: the own airline's value if one of them is
    from that airline's site (with authority), else the plurality of non-empty values."""
    by_flight = collections.defaultdict(list)
    for r in records:
        by_flight[as_text(ds.cells[(r, "flight")])].append(r)
    out = {}
    for flight, rs in by_flight.items():
        for f in TIMES:
            vals = [(as_text(ds.cells[(r, "src")]), as_text(ds.cells.get((r, f))).strip()) for r in rs]
            vals = [(s, v) for s, v in vals if v]
            if not vals:
                continue
            own = [v for s, v in vals if own_airline(s, flight)]
            if authority and own:
                out[(flight, f)] = collections.Counter(own).most_common(1)[0][0]
            else:
                out[(flight, f)] = collections.Counter(v for _, v in vals).most_common(1)[0][0]
    return out


def score(ds, diff, scored: set[str], chosen: dict) -> dict:
    """Cleaning precision/recall/F1 on the scored records' time cells if each takes the chosen value."""
    changed = correct = 0
    for r in scored:
        flight = as_text(ds.cells[(r, "flight")])
        for f in TIMES:
            k, before = (r, f), as_text(ds.cells.get((r, f))).strip()
            after = chosen.get((flight, f))
            if after is None or after == before:
                continue
            changed += 1
            truth = diff[k][1] if k in diff else before
            correct += after == truth.strip()
    errors = sum(1 for k in diff if k[0] in scored and k[1] in TIMES)
    p, rec = correct / changed if changed else 0, correct / errors if errors else 0
    return {"changed": changed, "correct": correct, "errors": errors, "precision": p, "recall": rec,
            "f1": 2 * p * rec / (p + rec) if p + rec else 0}


def audit() -> dict:
    ds, diff = load_dataset("flights"), benchmark_diff("flights")
    dev, rest = set(split_ids("flights", "dev")), set(split_ids("flights", "rest"))
    seen = dev | rest
    diff = {k: v for k, v in diff.items() if k[0] in seen}
    truth = collections.defaultdict(set)  # (flight, field) -> clean values
    for r in seen:
        flight = as_text(ds.cells[(r, "flight")])
        for f in TIMES:
            k = (r, f)
            truth[(flight, f)].add((diff[k][1] if k in diff else as_text(ds.cells.get(k))).strip())
    per_source = collections.defaultdict(lambda: [0, 0])  # src -> [right, non-empty]
    for r in seen:
        s = as_text(ds.cells[(r, "src")])
        for f in TIMES:
            v = as_text(ds.cells.get((r, f))).strip()
            if v:
                per_source[s][1] += 1
                per_source[s][0] += (r, f) not in diff
    flights = collections.Counter(as_text(ds.cells[(r, "flight")]) for r in seen)
    covered = {}
    for name, recs in (("dev only", dev), ("dev + rest", seen)):
        written = collections.defaultdict(set)
        for r in recs:
            flight = as_text(ds.cells[(r, "flight")])
            for f in TIMES:
                written[(flight, f)].add(as_text(ds.cells.get((r, f))).strip())
        dev_keys = {(as_text(ds.cells[(r, "flight")]), f) for r in dev for f in TIMES}
        covered[name] = (sum(1 for k in dev_keys if truth[k] & written[k]), len(dev_keys))
    strategies = {(name, auth): score(ds, diff, dev, vote(ds, recs, auth))
                  for name, recs in (("dev only", dev), ("dev + rest", seen)) for auth in (False, True)}
    examples = collections.defaultdict(list)
    for k, (d, c) in diff.items():
        kd = kind(d, c)
        if len(examples[kd]) < 3:
            examples[kd].append((k[1], d, c))
    return {"ds": ds, "diff": diff, "dev": dev, "records": len(seen), "flights": flights,
            "kinds": collections.Counter(kind(d, c) for d, c in diff.values()), "examples": examples,
            "inconsistent_truth": sum(1 for v in truth.values() if len(v) > 1), "truth_keys": len(truth),
            "per_source": per_source, "covered": covered, "strategies": strategies,
            "own_in_dev": sum(1 for r in dev if own_airline(as_text(ds.cells[(r, "src")]),
                                                           as_text(ds.cells[(r, "flight")])))}


def model_actions(ds, diff: dict, dev: set) -> list[dict]:
    """What each model changed on Flights' dev split (eval/run_cleaning.py run files, if present)."""
    rows = []
    for path in sorted(RUNS.glob("*/*/flights/run0.json")):
        if path.parent.parent.parent.name in DUPLICATE_RUNS:
            continue
        run = json.loads(path.read_text())
        changed = {parse_cell_id(c["id"]): c for c in run["changes"] if "after" in c}
        fixed = collections.Counter(kind(*diff[k]) for k, c in changed.items()
                                    if k in diff and as_text(c["after"]).strip() == diff[k][1].strip())
        wrong = sum(1 for k, c in changed.items()
                    if as_text(c["after"]).strip() != (diff[k][1] if k in diff else as_text(ds.cells.get(k))).strip())
        auth = run.get("authority")
        trusted = "–" if auth is None else (auth["summary"] if auth.get("accepted") else
                                           "rejected: " + "; ".join(auth.get("notes", [])[-1:]))
        rows.append({"run": path.parent.parent.parent.name, "model": path.parent.parent.name,
                     "changed": len(changed), "fixed": dict(fixed), "wrong": wrong, "trusted": trusted})
    return rows


def report() -> str:
    a = audit()
    ds, diff = a["ds"], a["diff"]
    n_cells = a["records"] * len(TIMES)
    sizes = sorted(a["flights"].values())
    lines = ["# Flights: an audit of the benchmark", "",
             f"Dev and rest records only ({a['records']} of 2376; the test records are not read): "
             f"{len(a['flights'])} flights reported by {len(a['per_source'])} sources, a median of "
             f"{sizes[len(sizes) // 2]} records per flight. {len(diff)} of {n_cells} time cells "
             f"({len(diff) / n_cells:.0%}) differ between the dirty and the clean file.",
             "Generated by `python -m scripts.audit_flights`.", "",
             "## What the differences are", "", "| Kind | Cells | Examples (field, dirty, clean) |", "|---|---|---|"]
    for kd, n in a["kinds"].most_common():
        ex = "; ".join(f"{f}: `{d or '(empty)'}` → `{c}`" for f, d, c in a["examples"][kd])
        lines.append(f"| {kd} | {n} | {ex} |")
    lines += ["", "## Finding 1: the clean file is one consistent truth", "",
              f"Every flight has exactly one clean value per time field ({a['inconsistent_truth']} of "
              f"{a['truth_keys']} flight × field pairs have more than one). Unlike Rayyan, the ground truth is sound: "
              "the errors are the sources disagreeing about the same flight, not artefacts of the clean file.", "",
              "## Finding 2: sources differ hugely in accuracy", "",
              "Share of a source's non-empty times that are right (sources with at least 40 values):", "",
              "| Source | Right | Values |", "|---|---|---|"]
    acc = sorted(((s, r / n, n) for s, (r, n) in a["per_source"].items() if n >= 40), key=lambda t: -t[1])
    for s, p, n in acc[:6] + [("…", None, None)] + acc[-5:]:
        lines.append(f"| {s} | {p:.2f} | {n} |" if p is not None else "| … | | |")
    lines += ["", "The best sources are the airlines' own websites (`aa`, `CO`, `ua`: the flight numbers start with "
                  "`AA-`, `CO-`, `UA-`). Knowing that a site belongs to the airline that flies the plane is a matter "
                  "of meaning, which is what the FM can add.", "",
              "## Finding 3: voting needs enough records about each flight", "",
              "Each strategy picks one value per flight and time field and writes it into the dev records; scored "
              "as cleaning F1 on the dev records (strict match). The voters see either only the dev records or the "
              "dev and rest records together (never the test records, never a label).", "",
              "| Records voting | True time written by at least one source | Strategy | Changes | Precision | Recall | F1 |",
              "|---|---|---|---|---|---|---|"]
    for (name, auth), s in a["strategies"].items():
        cov, tot = a["covered"][name]
        strat = "own airline's site, else plurality" if auth else "plurality of sources"
        lines.append(f"| {name} | {cov}/{tot} | {strat} | {s['changed']} | {s['precision']:.2f} | "
                     f"{s['recall']:.2f} | **{s['f1']:.2f}** |")
    lines += ["", f"Published cleaning F1 on Flights: Raha+Baran 0.70, Cocoon 0.57, HoloClean 0.47 (Zhang et al. "
                  f"2024). With dev + rest records, trusting the airline's site reaches F1 above both, with no labels. "
                  f"The 300-record dev sample alone has about 3 records per flight, and only {a['own_in_dev']} of its "
                  "records come from the flight's own airline, so the same rule gains little there.", ""]
    rows = model_actions(ds, diff, a["dev"])
    if rows:
        lines += ["## What our models changed (dev cleaning runs)", "",
                  "| Run | Model | Cells changed | Correct fixes by kind | Wrong changes | Trusted sources (v16) |",
                  "|---|---|---|---|---|---|"]
        for r in rows:
            fixed = ", ".join(f"{k}: {n}" for k, n in sorted(r["fixed"].items(), key=lambda t: -t[1])) or "–"
            lines.append(f"| {r['run']} | {r['model']} | {r['changed']} | {fixed} | {r['wrong']} | {r['trusted']} |")
        lines += ["", "The models fix the format errors and some empty cells (from the dependency "
                      "\"flight determines its times\"), but rarely a conflicting time: with ~3 records per flight "
                      "there is seldom a clear majority, and a majority of unreliable sources can be wrong. With prompt v16, "
                      "Opus and GPT-4o name the airlines' own sites as authoritative for their own flights and the "
                      "check accepts it; more conflicting times are then resolved (more correct fixes of different "
                      "times). Haiku's and Sonnet's dependencies leave too few trusted values to check, or the "
                      "check finds them no better than an ordinary source on those fields, so nothing is trusted.", ""]
    lines += ["## Consequence for the tool", "",
              "Majority voting treats all sources as equally reliable. Asking the FM which sources are authoritative "
              "for which entities (an organisation's own website for its own products), and letting Python check the "
              "answer against the data, is a dataset-agnostic way to use this. It matters most on the full data, "
              "where each entity has many records."]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT.write_text(report())
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
