"""Rule-based detector: the "no FM" baseline.

It uses only simple rules that need no understanding of what a field means, so comparing it with the FM
shows what that understanding adds. Its issues have the same form as the FM's, so they are checked and
scored the same way.
"""
from __future__ import annotations

import re
from collections import Counter

from fmclean.detect import DetectionResult, Issue, verify
from fmclean.profile import NULL_LIKE, as_text, json_type, shape, to_number
from fmclean.records import Dataset, cell_id

MINORITY_SHARE = 0.05  # a pattern is rare if under 5% of values use it while one pattern covers 80% or more
DOMINANT_SHARE = 0.80
MAX_CATEGORIES = 30  # a field with this many distinct values or fewer is treated as a list of categories


def _edit1(a: str, b: str) -> bool:
    """True if a and b differ by one letter: added, removed, replaced, or two neighbours swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]]
                                  and a[diff[1]] == b[diff[0]])
    if len(a) > len(b):
        a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def _issue(n: list[int], issue_type: str, sel: dict, why: str, evidence: list[str]) -> Issue:
    n[0] += 1
    base = {"pattern": None, "values": [], "min": None, "max": None, "other_field": None, "op": None,
            "key_fields": [], "include_empty": False}
    return Issue(id=f"R{n[0]}", issue_type=issue_type, selector={**base, **sel}, explanation=why,
                 evidence_ids=evidence, confidence=1.0, source="baseline")


def detect_rules(ds: Dataset) -> DetectionResult:
    n = [0]
    issues: list[Issue] = []
    for f in ds.fields:
        vals = ds.values(f)
        texts = [(k, as_text(v)) for k, v in vals]
        non_empty = [(k, t) for k, t in texts if t.strip()]
        if not non_empty:
            continue

        ph = sorted({t for _, t in non_empty if t.strip().lower() in NULL_LIKE})
        if ph:
            ev = [cell_id(k) for k, t in non_empty if t in ph][:3]
            issues.append(_issue(n, "disguised_missing", {"kind": "value_in", "field": f, "values": ph},
                                 "placeholder value standing in for missing", ev))

        ws = [(k, t) for k, t in non_empty if t != t.strip() or "  " in t]
        if ws:
            issues.append(_issue(n, "whitespace_or_case", {"kind": "regex_match", "field": f, "pattern": r"^\s|\s$|\s\s"},
                                 "leading, trailing or repeated whitespace", [cell_id(ws[0][0])]))

        counts = Counter(t.strip() for _, t in non_empty)
        groups: dict[str, list[str]] = {}
        for t in counts:
            groups.setdefault(t.casefold(), []).append(t)
        minority_case = [v for g in groups.values() if len(g) > 1 for v in sorted(g, key=lambda x: -counts[x])[1:]]
        if minority_case:
            ex = [cell_id(k) for k, t in non_empty if t.strip() in minority_case][:3]
            issues.append(_issue(n, "whitespace_or_case", {"kind": "value_in", "field": f,
                                                          "values": sorted({t for _, t in non_empty if t.strip() in minority_case})},
                                 "same value with different capitalisation", ex))

        nums = [(k, to_number(v)) for k, v in vals if as_text(v).strip()]
        numeric = [x for _, x in nums if x is not None]
        if len(numeric) / len(non_empty) >= 0.9:
            bad = [k for k, x in nums if x is None]
            if bad:
                issues.append(_issue(n, "type_mismatch", {"kind": "non_numeric", "field": f},
                                     "non-numeric value in a numeric field", [cell_id(bad[0])]))
            xs = sorted(numeric)
            if len(xs) >= 8:
                q1, q3 = xs[len(xs) // 4], xs[(3 * len(xs)) // 4]
                lo, hi = q1 - 3 * (q3 - q1), q3 + 3 * (q3 - q1)
                far = [k for k, x in nums if x is not None and (x < lo or x > hi)]
                if far and q3 > q1:
                    issues.append(_issue(n, "outlier", {"kind": "range_outside", "field": f, "min": lo, "max": hi},
                                         "value far outside the interquartile range (3×IQR)", [cell_id(far[0])]))
        else:
            shapes = Counter(shape(t) for _, t in non_empty)
            top, top_n = shapes.most_common(1)[0]
            if top_n / len(non_empty) >= DOMINANT_SHARE:
                rare_shapes = {s for s, c in shapes.items() if c / len(non_empty) < MINORITY_SHARE}
                odd = sorted({t for _, t in non_empty if shape(t) in rare_shapes})
                if odd:
                    ev = [cell_id(k) for k, t in non_empty if t in odd][:3]
                    issues.append(_issue(n, "format_inconsistency", {"kind": "value_in", "field": f, "values": odd},
                                         f"value shape differs from the dominant shape {top!r}", ev))

        if 1 < len(counts) <= MAX_CATEGORIES or (len(counts) <= len(non_empty) * 0.2 and len(counts) > 1):
            wordy = lambda v: len(v) >= 3 and re.search(r"[A-Za-z]{2}", v)  # numbers are not typos
            frequent = [v for v, c in counts.items() if c >= 5 and wordy(v)]
            typos = sorted({v for v, c in counts.items() if c <= 2 and wordy(v)
                            for fv in frequent if _edit1(v.casefold(), fv.casefold()) and v.casefold() != fv.casefold()})
            if typos:
                ev = [cell_id(k) for k, t in non_empty if t.strip() in typos][:3]
                vals_raw = sorted({t for _, t in non_empty if t.strip() in typos})
                issues.append(_issue(n, "typo_variant", {"kind": "value_in", "field": f, "values": vals_raw},
                                     "rare value one edit away from a frequent value", ev))

        if ds.kind == "json":
            types = Counter(json_type(v) for _, v in vals)
            if len(types) > 1:
                minority = min(types, key=types.get)
                ks = [k for k, v in vals if json_type(v) == minority]
                if minority == "string" and types.get("number"):
                    issues.append(_issue(n, "type_mismatch", {"kind": "json_type", "field": f, "values": ["string"]},
                                         "number stored as string where most values are numbers", [cell_id(ks[0])]))
    for i in issues:
        verify(ds, i)
    return DetectionResult(dataset=ds.name, semantic=None, issues=issues, calls=[])
