"""Rayyan: do real publication years agree with the dirty or the clean creation dates?

Looks up each dev/rest record's title in Crossref (title search, no key) and keeps a hit only if its title matches
closely. Test records are never read. Writes eval/results/rayyan_years.csv and prints a summary.

  ~/.venvs/cs795/bin/python -m scripts.check_rayyan_years [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
import time
import urllib.parse
import urllib.request

from eval.datasets import RAHA, ROOT, split_ids

OUT = ROOT / "eval/results/rayyan_years.csv"
UA = "dasc795-rayyan-check/1.0 (academic benchmark audit)"


def year_of(text: str) -> int | None:
    parts = text.strip().split("/")
    if len(parts) != 3 or not parts[2].isdigit():
        return None
    y = int(parts[2])
    return y + (2000 if y <= 30 else 1900) if y < 100 else y


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


def crossref(title: str) -> tuple[str, set[int]] | None:
    q = urllib.parse.urlencode({"query.bibliographic": title, "rows": 3,
                                "select": "title,issued,published-print,published-online"})
    req = urllib.request.Request(f"https://api.crossref.org/works?{q}", headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                items = json.load(r)["message"]["items"]
            break
        except Exception:
            time.sleep(3 * (attempt + 1))
    else:
        return None
    for it in items:
        t = (it.get("title") or [""])[0]
        if difflib.SequenceMatcher(None, norm(t), norm(title)).ratio() >= 0.92:
            years = {p["date-parts"][0][0] for k in ("issued", "published-print", "published-online")
                     if (p := it.get(k)) and p.get("date-parts") and p["date-parts"][0] and p["date-parts"][0][0]}
            return t, years
    return t if items else "", set()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    ids = set(split_ids("rayyan", "dev")) | set(split_ids("rayyan", "rest"))
    read = lambda f: list(csv.DictReader((RAHA / "rayyan" / f).open(encoding="utf-8", errors="replace")))
    dirty, clean = read("dirty.csv"), read("clean.csv")
    rows = []
    todo = [i for i in sorted(ids, key=int)]
    if args.limit:
        todo = todo[: args.limit]
    for n, rid in enumerate(todo, 1):
        d, c = dirty[int(rid) - 1], clean[int(rid) - 1]
        dd, cd = d["article_jcreated_at"], c["article_jcreated_at"]
        dy, cy = year_of(dd), year_of(cd)
        hit = crossref(d["article_title"]) if d["article_title"].strip() else None
        found = bool(hit and hit[1])
        years = hit[1] if found else set()
        rows.append({"record_id": rid, "title": d["article_title"][:120], "dirty_date": dd, "clean_date": cd,
                     "changed": dd != cd, "dirty_year": dy, "clean_year": cy, "found": found,
                     "crossref_years": " ".join(map(str, sorted(years))),
                     "matches_dirty": found and dy in years, "matches_clean": found and cy in years})
        if n % 25 == 0:
            print(f"{n}/{len(todo)} looked up", flush=True)
        time.sleep(0.5)
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    # Only dated records; changed dates whose year is the same either way (month == year) prove nothing.
    dated = [r for r in rows if r["dirty_year"]]
    for label, sel in [("changed dates, years differ", [r for r in dated if r["changed"] and r["dirty_year"] != r["clean_year"]]),
                       ("unchanged dates (control)", [r for r in dated if not r["changed"]])]:
        f = [r for r in sel if r["found"]]
        md, mc = sum(r["matches_dirty"] for r in f), sum(r["matches_clean"] for r in f)
        near = sum(1 for r in f if not r["matches_dirty"] and r["dirty_year"]
                   and any(abs(y - r["dirty_year"]) == 1 for y in map(int, r["crossref_years"].split())))
        print(f"{label}: {len(sel)} records, {len(f)} found in Crossref; year matches dirty {md}, clean {mc}, "
              f"dirty off by one year {near}")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
