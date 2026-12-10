"""Audit of the Rayyan benchmark's clean file, which turns out to be unreliable (e.g. its dates were misread).

    python -m scripts.audit_rayyan    # -> eval/results/rayyan_audit.md

Reads dev and rest records only.
"""
from __future__ import annotations

import csv
import collections
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

from eval.datasets import ROOT, load_dataset, split_ids
from eval.score import benchmark_diff
from fmclean.profile import as_text
from fmclean.records import parse_cell_id

OUT = ROOT / "eval" / "results" / "rayyan_audit.md"
RUNS = ROOT / "eval" / "results" / "cleaning_runs" / "cleaning_dev"
DATE = "article_jcreated_at"
MOJIBAKE = re.compile("[̀-ͯ�]|Ã|â€")
SPREADSHEET = re.compile(r"^(\d{1,2}-[A-Z][a-z]{2}|[A-Z][a-z]{2}-\d{1,2})$")
ISSN = re.compile(r"^\d{4}-\d{3}[\dX]$")



def crossref_lines() -> list[str]:
    """The Crossref check of the publication years, from eval/results/rayyan_years.csv
    (written by scripts/check_rayyan_years.py). Empty if that file is missing."""
    path = ROOT / "eval/results/rayyan_years.csv"
    if not path.exists():
        return []
    rows = [r for r in csv.DictReader(path.open()) if r["changed"] == "True"]
    found = [r for r in rows if r["found"] == "True"]
    dirty = sum(r["matches_dirty"] == "True" for r in found)
    clean = sum(r["matches_clean"] == "True" for r in found)
    both = sum(r["matches_dirty"] == "True" and r["matches_clean"] == "True" for r in found)
    return [f"- **Publication years (Crossref).** The titles of the {len(rows)} changed dates were looked up in the "
            "Crossref API (api.crossref.org/works, title search; `python -m scripts.check_rayyan_years`). "
            f"{len(found)} were found. The Crossref year matches the dirty date for **{dirty}** of them and the clean "
            f"date for **{clean}**; {both} of these {clean} match both (the search returned more than one year), so "
            f"{clean - both} supports only the clean file. Per record: `eval/results/rayyan_years.csv`.", ""]

def misparse(text: str) -> str:
    """The clean file's date rule: 'a/b/c' read as YY/MM/DD and written as M/D/YY, if that is a valid date."""
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{1,2})", text)
    if not m:
        return text
    a, b, c = map(int, m.groups())
    try:
        dt.date(2000 + a, b, c)
    except ValueError:
        return text
    return f"{b}/{c}/{a:02d}"


def kind(field: str, dirty: str, clean: str) -> str:
    if field == DATE:
        return "date misparsed in the clean file"
    if not dirty.strip():
        return "empty -> '-1'" if clean == "-1" else "empty -> value"
    if MOJIBAKE.search(unicodedata.normalize("NFC", dirty)) or "�" in dirty:
        return "broken characters deleted or replaced by '_'"
    if SPREADSHEET.match(clean):
        return "clean value spreadsheet-mangled"
    return "other"


def _around_difference(a: str, b: str, width: int = 14) -> tuple[str, str]:
    """Short pieces of two texts around their first difference."""
    i = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    lo = max(i - width, 0)
    cut = lambda t: ("…" if lo else "") + t[lo:i + width] + ("…" if len(t) > i + width else "")
    return cut(a), cut(b)


def audit(records: set[str]) -> dict:
    ds, diff = load_dataset("rayyan"), benchmark_diff("rayyan")
    diff = {k: v for k, v in diff.items() if k[0] in records}
    cells = {k: as_text(v) for k, v in ds.cells.items() if k[0] in records}
    dates = [(k, v) for k, v in cells.items() if k[1] == DATE]
    explained = sum(misparse(v) == (diff[k][1] if k in diff else v) for k, v in dates)
    kinds = collections.Counter(kind(k[1], d, c) for k, (d, c) in diff.items())
    examples: dict[str, list] = collections.defaultdict(list)
    for k, (d, c) in sorted(diff.items()):
        kd = kind(k[1], d, c)
        if len(examples[kd]) < 3:
            examples[kd].append((k[1], *_around_difference(d, c)))
    per_field = collections.Counter(k[1] for k in diff)
    changed_dates = [(d, c) for k, (d, c) in diff.items() if k[1] == DATE]
    month_as_year = sum(1 for d, c in changed_dates
                        if len(d.split("/")) == 3 and len(c.split("/")) == 3 and int(c.split("/")[2]) == int(d.split("/")[0]))
    in_2001 = sum(1 for _, c in changed_dates if c.split("/")[-1] == "01")
    minus_one = sum(1 for k, v in cells.items() if k[1] in ("article_jissue", "article_jvolumn") and v == "-1")
    agree = [k for k in cells if k not in diff]
    suspicious = {
        "page ranges like 'Jul-93'": sum(1 for k in agree if k[1] == "article_pagination" and SPREADSHEET.match(cells[k])),
        "ISSNs not written NNNN-NNNN": sum(1 for k in agree if k[1] == "journal_issn" and cells[k] and not ISSN.match(cells[k])),
    }
    return {"records": len(records), "cells": len(cells), "wrong": len(diff), "per_field": per_field, "kinds": kinds,
            "examples": examples, "dates": len(dates), "dates_explained": explained,
            "dates_changed": sum(1 for k, _ in dates if k in diff), "minus_one_in_dirty": minus_one,
            "month_as_year": month_as_year, "in_2001": in_2001,
            "suspicious_clean": suspicious, "diff": diff}


def model_actions(diff: dict) -> list[dict]:
    """What each model changed on Rayyan's dev split (from the run_cleaning run files, if present)."""
    rows = []
    for path in sorted(RUNS.glob("*/rayyan/run0.json")):
        run = json.loads(path.read_text())
        changed = {parse_cell_id(c["id"]): c for c in run["changes"] if "after" in c}
        on_errors = collections.Counter(kind(k[1], *diff[k]) for k in changed if k in diff)
        on_correct = collections.Counter(k[1] for k in changed if k not in diff)
        fixed = sum(1 for k, c in changed.items() if k in diff and as_text(c["after"]) == diff[k][1])
        rows.append({"model": path.parent.parent.name, "changed": len(changed), "on_errors": dict(on_errors),
                     "fixed": fixed, "on_correct": dict(on_correct.most_common(5))})
    return rows


def report() -> str:
    ids = set(split_ids("rayyan", "dev")) | set(split_ids("rayyan", "rest"))
    a = audit(ids)
    dev = set(split_ids("rayyan", "dev"))
    a_dev = audit(dev)
    fixable_dev = a_dev["kinds"].get("broken characters deleted or replaced by '_'", 0)
    max_recall = fixable_dev / a_dev["wrong"] if a_dev["wrong"] else 0
    lines = ["# Rayyan: an audit of the benchmark's ground truth", "",
             f"Dev and rest records only ({a['records']} of 1000; the test records are not read). "
             f"{a['wrong']} of {a['cells']} cells ({a['wrong'] / a['cells']:.1%}) differ between the dirty and the clean file.",
             "Generated by `python -m scripts.audit_rayyan`.", "",
             "## Where the differences are", "", "| Field | Differences |", "|---|---|"]
    lines += [f"| {f} | {n} |" for f, n in a["per_field"].most_common()]
    lines += ["", "## What they are", "", "| Kind | Cells | Examples (field, dirty, clean) |", "|---|---|---|"]
    for kd, n in a["kinds"].most_common():
        ex = "; ".join(f"{f}: `{d}` → `{c}`" for f, d, c in a["examples"][kd])
        lines.append(f"| {kd} | {n} | {ex} |")
    lines += ["", "## Finding 1: the clean dates are a parsing bug", "",
              f"All {a['dates']} creation dates (changed or not) follow one rule: **{a['dates_explained']} of {a['dates']}** "
              "match it exactly. The dirty text `a/b/c` was read as year/month/day and printed back as month/day/year, "
              "when that gives a valid date; otherwise it was left as it was.", "",
              "- `1/1/13` (1 January 2013, month first like the field's other dates, e.g. `5/20/09`) became `1/13/01` (13 January 2001).",
              "- `5/20/09` was left alone: read as year/month/day, month 20 is not valid.", "",
              f"So {a['dates_changed']} \"errors\" ({a['dates_changed'] / a['wrong']:.0%} of all differences) are cells where "
              "the **dirty value is correct and the clean value is wrong**. Nothing in the data points to the rule; a "
              "cleaner can only reproduce it by learning it from labelled examples.", "",
              f"A consequence that shows the rule is a bug: in **{a['month_as_year']} of {a['dates_changed']}** changed "
              f"dates the clean year is the dirty month (`8/1/14`, August 2014, becomes `1/14/08`, 2008), so "
              f"{a['in_2001']} of the {a['dates_changed']} articles are dated to 2001, the year of every dirty date in January.", "",
              "### Checks outside the data (2026-12-02)", "",
              *crossref_lines(),
              "- **The files are the official ones.** `dirty.csv` and `clean.csv` are byte-identical (git blob hashes "
              "`161b58a8…`, `bf5bd10e…`) to `datasets/rayyan/` in github.com/BigDaMa/raha, both at the cited commit "
              "`7be1334b` and at `master`. Since they were added (commit `8c1c5d6b`, 2019-11-12) they changed once "
              "(`ac66835e`, 2019-11-15), and only in the header (`article_languange` → `article_language`): the date "
              "rule has been in the clean file from the start.",
              "- **Not reported before (as far as we can tell).** None of the repository's issues or pull requests "
              "(checked 2026-12-02) mentions Rayyan, dates or the ground truth.", "",
              "## Finding 2: the other differences follow conventions the data does not show", "",
              f"- Missing issue and volume numbers become `-1` in the clean file. `-1` appears **{a['minus_one_in_dirty']} "
              "times** in the dirty data, so no cleaner can discover it.",
              "- Broken characters (`G̩raldine`) are deleted or replaced by `_` (`Graldine`, `L_sel`), never restored "
              "(`Géraldine`, `Lösel`). A cleaner that restores the letter is scored wrong.",
              "- Page ranges and ISSNs are spreadsheet-mangled in the clean file (`93-7` → `Jul-93`, `Mar-22` → `22-Mar`).", "",
              "## Finding 3: the clean file itself is not clean", ""]
    lines += [f"- {label}: {n} values where dirty and clean agree" for label, n in a["suspicious_clean"].items()]
    lines += ["", "## What any cleaner could score on the dev split", "",
              f"Without labelled examples, the only differences a cleaner could match are the {fixable_dev} broken-character "
              f"values, and only by deleting characters instead of restoring them: recall at most "
              f"**{max_recall:.2f}** of {a_dev['wrong']} differences, so cleaning F1 at most "
              f"**{2 * max_recall / (1 + max_recall):.2f}** even with perfect precision.", ""]
    rows = model_actions(a_dev["diff"])
    if rows:
        lines += ["## What our models changed (dev, cleaning run, prompt v14)", "",
                  "| Model | Cells changed | Correct fixes | Changes on real differences | Changes on cells the clean file keeps (top 5) |",
                  "|---|---|---|---|---|"]
        for r in rows:
            lines.append(f"| {r['model']} | {r['changed']} | {r['fixed']} | {r['on_errors'] or '–'} | {r['on_correct']} |")
        lines += ["", "Most changes are reasonable cleaning the benchmark does not expect (issue `0` → empty, `English` "
                      "→ `eng`, page ranges written out), so they count as wrong.", ""]
    lines += ["## Consequence for the evaluation", "",
              "Rayyan's scores measure agreement with the clean file's artefacts, not cleaning quality. Report it with "
              "this audit, and do not treat published Rayyan scores as a target without checking how they were scored."]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT.write_text(report())
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
