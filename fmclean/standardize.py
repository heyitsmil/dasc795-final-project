"""Grouping: put free-text values that mean the same thing into one category.

The FM proposes the categories (the analyst edits them) and maps each value; rule-based code checks the
answers and adds a "<field>_standardized" column.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import CATEGORY_MAPPING, CATEGORY_PROPOSAL
from fmclean.profile import as_text, to_number
from fmclean.records import Dataset

SUFFIX = "_standardized"


def norm_key(v: str) -> str:
    """The value with capitals, spaces and punctuation ignored, so trivial variants are merged."""
    s = as_text(v).casefold().strip()
    s = re.sub(r"[^\w\s/&+-]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def pregroup(ds: Dataset, f: str) -> dict[str, Counter]:
    """Merged value -> how often each original spelling occurs (non-empty values only)."""
    groups: dict[str, Counter] = defaultdict(Counter)
    for _, v in ds.values(f):
        t = as_text(v)
        if t.strip():
            groups[norm_key(t)][t] += 1
    return dict(groups)


def candidate_fields(ds: Dataset, min_distinct: int = 5, max_avg_len: int = 60) -> list[dict]:
    """Text fields that look like categories: values repeat, are short, and are mostly not numbers.
    The FM still decides (propose() may answer that grouping does not apply)."""
    out = []
    for f in ds.fields:
        if f.endswith(SUFFIX):
            continue
        texts = [as_text(v) for _, v in ds.values(f) if as_text(v).strip()]
        if not texts:
            continue
        distinct = set(texts)
        numeric = sum(to_number(t) is not None for t in texts) / len(texts)
        avg_len = sum(map(len, texts)) / len(texts)
        groups = pregroup(ds, f)
        repeats = len(texts) / max(len(distinct), 1)
        merged = len(distinct) - len(groups)
        if numeric >= 0.5 or avg_len > max_avg_len or len(distinct) < min_distinct:
            continue
        if repeats < 1.5 and merged < 0.1 * len(distinct):
            continue  # mostly unique values with few spelling variants: names, ids, free text
        out.append({"field": f, "label": ds.labels.get(f, f), "n_values": len(texts), "n_distinct": len(distinct),
                    "n_groups": len(groups), "spelling_variants_merged": merged})
    return sorted(out, key=lambda d: -d["n_distinct"])


@dataclass
class Plan:
    field: str
    label: str
    applicable: bool
    reason: str
    categories: list[dict]
    attributes: list[dict]
    unknown_label: str
    mapping: dict[str, str] = field(default_factory=dict)  # raw value -> category
    attr_values: dict[str, dict] = field(default_factory=dict)  # raw value -> {attribute: value}
    confidence: dict[str, float] = field(default_factory=dict)  # raw value -> confidence
    problems: list[str] = field(default_factory=list)  # verification notes
    calls: list[FMResult] = field(default_factory=list)
    unmapped: list[str] = field(default_factory=list)  # values the model gave no answer for (set to Unknown)
    error: str | None = None  # the provider's error, if mapping stopped because of one

    def category_names(self) -> list[str]:
        return [c["name"] for c in self.categories] + [self.unknown_label]

    def groups(self, ds: Dataset) -> dict[str, list[tuple[str, int]]]:
        """category -> [(raw value, count)], most frequent first."""
        counts = Counter(as_text(v) for _, v in ds.values(self.field) if as_text(v).strip())
        out: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for value, n in counts.most_common():
            out[self.mapping.get(value, self.unknown_label)].append((value, n))
        return dict(out)


def _group_view(groups: dict[str, Counter], limit: int) -> list[dict]:
    ordered = sorted(groups.values(), key=lambda c: -sum(c.values()))
    return [{"value": c.most_common(1)[0][0], "count": sum(c.values()),
             **({"variants": [v for v, _ in c.most_common(5)[1:]]} if len(c) > 1 else {})}
            for c in ordered[:limit]]


def propose(ds: Dataset, f: str, client: FMClient, semantic_field: dict | None = None, knowledge: str | None = None,
            feedback: str | None = None, max_groups: int = 150, run: int = 0) -> Plan:
    groups = pregroup(ds, f)
    label = ds.labels.get(f, f)
    n_values = sum(sum(c.values()) for c in groups.values())
    res = client.complete_json(prompts.SYSTEM_S1,
                               prompts.user_s1(label, semantic_field, n_values, _group_view(groups, max_groups),
                                               len(groups), knowledge, feedback),
                               CATEGORY_PROPOSAL, schema_name="category_proposal", stage=f"S1:{f}", run=run)
    d = res.data if isinstance(res.data, dict) else {}
    cats, seen = [], set()
    for c in d.get("categories") or []:
        name = str(c.get("name", "")).strip()
        if name and name.casefold() not in seen:
            seen.add(name.casefold())
            cats.append({"name": name, "description": str(c.get("description", ""))})
    plan = Plan(field=f, label=label, applicable=bool(d.get("applicable", False)) and bool(cats),
                reason=str(d.get("reason", res.error or "")), categories=cats,
                attributes=[a for a in (d.get("attributes") or [])[:3] if isinstance(a, dict) and a.get("name")],
                unknown_label=str(d.get("unknown_label") or "Unknown"), calls=[res])
    if not isinstance(res.data, dict):
        plan.problems.append(f"no valid proposal: {res.error or 'unparseable response'}")
    return plan


MIN_SPLIT = 10  # a cut-off batch larger than this is asked again in two halves


def map_all(ds: Dataset, plan: Plan, client: FMClient, knowledge: str | None = None, feedback: str | None = None,
            batch_size: int = 100, run: int = 0, progress=None, only: list[str] | None = None) -> Plan:
    """Map every distinct value (one representative per spelling group) to a category, then verify.
    With `only`, map just those values (for example the ones left unmapped) and keep every other mapping.
    If the provider returns an error (a spending cap, an outage), stop and record it instead of retrying."""
    groups = pregroup(ds, plan.field)
    reps = {c.most_common(1)[0][0]: c for c in sorted(groups.values(), key=lambda c: -sum(c.values()))}
    if only is not None:
        wanted = set(only)
        reps = {r: c for r, c in reps.items() if r in wanted or any(v in wanted for v in c)}
        plan.problems = [p for p in plan.problems if "not mapped by the model" not in p
                         and "could not be sent" not in p]
    plan.error = None
    allowed = {n.casefold(): n for n in plan.category_names()}
    attr_names = [a["name"] for a in plan.attributes]
    rep_list = list(reps)
    n_batches = math.ceil(len(rep_list) / batch_size)
    results: dict[str, dict] = {}

    def ask(batch: list[str], attempt: int) -> None:
        if plan.error:
            return  # the provider refused a call; don't send more
        values = [{"value": r, "count": sum(reps[r].values())} for r in batch]
        res = client.complete_json(prompts.SYSTEM_S2,
                                   prompts.user_s2(plan.label, plan.categories, plan.attributes, plan.unknown_label,
                                                   values, knowledge, feedback),
                                   CATEGORY_MAPPING, schema_name="category_mapping",
                                   stage=f"S2:{plan.field}:{attempt}", run=run)
        plan.calls.append(res)
        if res.error:
            plan.error = res.error
            return
        if not isinstance(res.data, dict) and len(batch) > MIN_SPLIT:
            # The answer was cut off or unreadable, usually because a long list hit the model's output limit.
            # Asking again with the same values would return the same answer from the cache, so ask for each
            # half separately (new, shorter requests).
            half = len(batch) // 2
            ask(batch[:half], attempt)
            ask(batch[half:], attempt)
            return
        for m in (res.data or {}).get("mappings", []) if isinstance(res.data, dict) else []:
            v = str(m.get("value", ""))
            if v in batch and v not in results:
                results[v] = m

    for b in range(n_batches):
        if plan.error:
            break
        if progress:
            progress(b, n_batches)
        batch = rep_list[b * batch_size:(b + 1) * batch_size]
        ask(batch, 0)
        missing = [r for r in batch if r not in results]
        if missing:  # one retry for values the FM skipped
            ask(missing, 1)

    invalid, unmapped = [], []
    for rep, variants in reps.items():
        m = results.get(rep)
        if m is None:
            unmapped.append(rep)
            cat, conf, attrs = plan.unknown_label, 0.0, {}
        else:
            cat = allowed.get(str(m.get("category", "")).strip().casefold())
            if cat is None:
                invalid.append(f"{rep!r} -> {m.get('category')!r}")
                cat = plan.unknown_label
            conf = float(m.get("confidence") or 0)
            attrs = {a.get("name"): a.get("value") for a in m.get("attributes") or [] if a.get("name") in attr_names}
        for raw in variants:  # spelling variants share the representative's mapping
            plan.mapping[raw] = cat
            plan.confidence[raw] = conf
            plan.attr_values[raw] = attrs
    plan.unmapped = (sorted(set(getattr(plan, "unmapped", [])) - set(reps) | set(unmapped)) if only is not None
                     else unmapped)
    if plan.error:
        plan.problems.append(f"Mapping stopped: the model's provider returned an error, so {len(unmapped)} value(s) "
                             f"could not be sent and were set to {plan.unknown_label!r}. Fix the cause, then map "
                             f"the unmapped values again. Error: {plan.error[:200]}")
    elif unmapped:
        plan.problems.append(f"{len(unmapped)} value(s) not mapped by the model, set to {plan.unknown_label!r}: "
                             + ", ".join(repr(u) for u in unmapped[:10]))
    if invalid:
        plan.problems.append(f"{len(invalid)} mapping(s) to a category not on the list, set to "
                             f"{plan.unknown_label!r}: " + "; ".join(invalid[:10]))
    return plan


def derived_path(path: str, name: str = "") -> str:
    return f"{path}{SUFFIX}" if not name else f"{path}_{re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')}"


def apply_plan(ds: Dataset, plan: Plan, mode: str = "new_column") -> tuple[Dataset, list[dict]]:
    """Apply the grouping. mode "new_column": add <field>_standardized (and one column per attribute) and keep
    the original values. mode "replace": replace each value with its category. Returns (new data, change log)."""
    cells = dict(ds.cells)
    labels = dict(ds.labels)
    log = []
    for (rid, path), v in ds.values(plan.field):
        t = as_text(v)
        if not t.strip():
            continue
        cat = plan.mapping.get(t, plan.unknown_label)
        if mode == "replace":
            if cat != v:
                cells[(rid, path)] = cat
                log.append({"id": f"{rid}:{path}", "op": "standardize", "before": v, "after": cat})
        else:
            cells[(rid, derived_path(path))] = cat
            for a in plan.attributes:
                cells[(rid, derived_path(path, a["name"]))] = plan.attr_values.get(t, {}).get(a["name"])
    new = ds.with_cells(cells)
    if mode != "replace":
        new.labels[derived_path(plan.field)] = f"{plan.label} (standardized)"
        for a in plan.attributes:
            new.labels[derived_path(plan.field, a["name"])] = f"{plan.label} ({a['name']})"
        log.append({"op": "standardize", "field": plan.field, "new_column": derived_path(plan.field),
                    "n_values": sum(1 for _, v in ds.values(plan.field) if as_text(v).strip())})
    return new, log
