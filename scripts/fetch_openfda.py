"""Download a fixed snapshot of openFDA drug adverse-event reports.

The API's contents change over time, so the saved snapshot (data/raw/openfda_events.json) is the dataset
we use. Running this again may return other reports; the query and download date are saved with the data.
"""
import argparse
import datetime as dt
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.fda.gov/drug/event.json"
SEARCH = "receivedate:[20240101 TO 20240131]"
SORT = "receivedate:asc"


def fetch(n: int, page: int = 100) -> list[dict]:
    results = []
    for skip in range(0, n, page):
        query = urllib.parse.urlencode(
            {"search": SEARCH, "sort": SORT, "limit": min(page, n - skip), "skip": skip}
        )
        with urllib.request.urlopen(f"{API}?{query}", timeout=60) as resp:
            results.extend(json.load(resp)["results"])
        time.sleep(1)  # stay well under the rate limit for users without a key
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--out", default="data/raw/openfda_events.json")
    args = ap.parse_args()

    results = fetch(args.n)
    snapshot = {
        "source": API,
        "search": SEARCH,
        "sort": SORT,
        "downloaded": dt.date.today().isoformat(),
        "n": len(results),
        "results": results,
    }
    Path(args.out).write_text(json.dumps(snapshot, indent=1))
    print(f"saved {len(results)} reports to {args.out}")


if __name__ == "__main__":
    main()
