"""Trusted sources: which source to believe when several sources disagree about the same thing.

A dependency fix normally takes the majority value, as if every source were equally reliable. But some
sources know best about some things, e.g. an organisation's own website about its own products. That is a
question of meaning, so the FM proposes: the field that names the source, the field that names the thing
(the entity), and rules saying which sources to trust for which entities.

Python then checks the proposal against the data, without labels: the sources must exist, each rule must
match some entities, and the trusted values must agree with the other sources at least as often as an
ordinary source does. A rule that clearly does worse is dropped. If the proposal is accepted, the
dependency fix uses the trusted source's value instead of the majority (structure.dependency_majorities).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import SOURCE_AUTHORITY
from fmclean.profile import as_text
from fmclean.records import Dataset

MIN_COMPARISONS = 10  # the check needs at least this many trusted values to compare with the other sources
MAX_DISTINCT_SHOWN = 60  # a field with this many distinct values or fewer is shown to the FM in full
MAX_RULES = 20


@dataclass
class Authority:
    """An accepted proposal. Among records about the same entity, values from a trusted source are believed
    (a rule's sources, for the entities its pattern matches)."""
    source_field: str
    entity_field: str
    rules: list[dict]  # {"sources": [...], "entity_pattern": str, "reason": str}
    agreement: float = 0.0  # how often trusted values agree with what most other sources say
    baseline: float = 0.0  # the same, for all other values
    comparisons: int = 0
    notes: list[str] = field(default_factory=list)

    def as_selector(self) -> dict:
        return {"source_field": self.source_field, "entity_field": self.entity_field,
                "rules": [{"sources": r["sources"], "entity_pattern": r["entity_pattern"]} for r in self.rules]}

    def describe(self) -> str:
        parts = [f"{', '.join(r['sources'])} for {self.entity_field} matching {r['entity_pattern']!r}" for r in self.rules]
        return f"trusted sources ({self.source_field}): " + "; ".join(parts)


def trusted_sources(authority: dict, entity: str) -> set[str]:
    """The sources trusted for one entity (authority: Authority.as_selector())."""
    out: set[str] = set()
    for r in authority.get("rules", []):
        try:
            if re.search(r["entity_pattern"], entity):
                out.update(r["sources"])
        except re.error:
            continue
    return out


def fields_view(ds: Dataset, semantic: dict | None) -> list[dict]:
    """What the FM sees: each field with its meaning and its values (all of them if there are few, otherwise
    examples), enough to spot a field that names sources and which source owns which entity."""
    meaning = {f.get("field"): f for f in (semantic or {}).get("fields", []) if isinstance(f, dict)}
    out = []
    for f in ds.fields:
        if "[]" in f:
            continue
        counts = Counter(t for t in (as_text(v).strip() for _, v in ds.values(f)) if t)
        m = meaning.get(f, {})
        view = {"field": f, "meaning": m.get("meaning"), "n_values": sum(counts.values()), "n_distinct": len(counts)}
        if len(counts) <= MAX_DISTINCT_SHOWN:
            view["values"] = dict(counts.most_common())
        else:
            view["examples"] = [v for v, _ in counts.most_common(12)]
        out.append(view)
    return out


def suggest(ds: Dataset, client: FMClient, semantic: dict | None, dependencies: list[tuple[str, str]], run: int = 0,
            knowledge: str | None = None, feedback: str | None = None) -> FMResult:
    """Ask the FM which sources to trust. dependencies: the (A, B) pairs the fixes use ("A determines B");
    the entity field must be one of the A's."""
    return client.complete_json(prompts.SYSTEM_S,
                                prompts.user_s(fields_view(ds, semantic), sorted({a for a, _ in dependencies}),
                                               ds.kind, knowledge, feedback),
                                SOURCE_AUTHORITY, schema_name="source_authority", stage="B:authority", run=run)


def _agreements(ds: Dataset, source_field: str, entity_field: str, dependents: list[str], rules: list[dict]):
    """For each value of a dependent field: (the rule that trusts it, or None; does it agree with the most
    common value among the other records about the same entity?). Skipped if there is no clear most common
    value (at least two records, no tie)."""
    groups = defaultdict(list)
    for (rid, f), v in ds.cells.items():
        if f == entity_field and as_text(v).strip():
            groups[as_text(v).strip()].append(rid)
    out = []
    for entity, rids in groups.items():
        trusting = [n for n, r in enumerate(rules) if re.search(r["entity_pattern"], entity)]
        for b in dependents:
            vals = [(as_text(ds.cells.get((rid, source_field))).strip(), as_text(ds.cells.get((rid, b))).strip())
                    for rid in rids]
            vals = [(s, v) for s, v in vals if v]
            for i, (s, v) in enumerate(vals):
                top = Counter(w for j, (_, w) in enumerate(vals) if j != i).most_common(2)
                if not top or top[0][1] < 2 or (len(top) > 1 and top[0][1] == top[1][1]):
                    continue
                rule = next((n for n in trusting if s in rules[n]["sources"]), None)
                out.append((rule, v == top[0][0]))
    return out


def check(ds: Dataset, res: FMResult, dependencies: list[tuple[str, str]]) -> tuple[Authority | None, list[str]]:
    """Check the FM's proposal against the data: (the accepted Authority or None, notes on what was dropped)."""
    data = res.data if isinstance(res.data, dict) else {}
    src, ent = str(data.get("source_field") or ""), str(data.get("entity_field") or "")
    if not src:
        return None, ["no source field proposed"]
    dependents = sorted({b for a, b in dependencies if a == ent and b != src})
    if src not in ds.fields or ent not in ds.fields or "[]" in src or "[]" in ent or src == ent:
        return None, [f"proposed fields do not exist at record level ({src!r}, {ent!r})"]
    if not dependents:
        return None, [f"no dependency on {ent} to apply it to"]
    present = {as_text(v).strip() for _, v in ds.values(src)}
    entities = {as_text(v).strip() for _, v in ds.values(ent)}
    notes, rules = [], []
    for r in (data.get("rules") or [])[:MAX_RULES]:
        sources = [s for s in (r.get("sources") or []) if s in present]
        missing = [s for s in (r.get("sources") or []) if s not in present]
        pattern = str(r.get("entity_pattern") or ".*")
        try:
            matched = sum(1 for e in entities if re.search(pattern, e))
        except re.error as e:
            notes.append(f"rule {pattern!r}: invalid pattern ({e})")
            continue
        if missing:
            notes.append(f"rule {pattern!r}: sources not in the data: {', '.join(map(str, missing))}")
        if not sources or not matched:
            notes.append(f"rule {pattern!r}: {'no listed source exists' if not sources else 'matches no entity'}")
            continue
        rules.append({"sources": sources, "entity_pattern": pattern, "reason": str(r.get("reason", ""))})
    if not rules:
        return None, notes + ["no usable rule"]
    pairs = _agreements(ds, src, ent, dependents, rules)
    base = [ok for n, ok in pairs if n is None]
    baseline = sum(base) / len(base) if base else 0.0
    kept = []
    for n, r in enumerate(rules):
        own = [ok for m, ok in pairs if m == n]
        if len(own) >= MIN_COMPARISONS and sum(own) / len(own) < baseline - 0.1:
            notes.append(f"rule {r['entity_pattern']!r} ({', '.join(r['sources'])}): agrees with the other sources "
                         f"in {sum(own)}/{len(own)} cases, less than an ordinary source ({baseline:.2f})")
        else:
            kept.append(n)
    trusted = [ok for n, ok in pairs if n in kept]
    a = Authority(src, ent, [rules[n] for n in kept], sum(trusted) / len(trusted) if trusted else 0.0, baseline,
                  len(trusted), notes)
    if len(trusted) < MIN_COMPARISONS:
        return None, notes + [f"too few trusted values to check against the other sources ({len(trusted)})"]
    if a.agreement < baseline:
        return None, notes + [f"trusted values agree with the other sources in {a.agreement:.2f} of cases, "
                              f"less than an ordinary source ({baseline:.2f})"]
    return a, notes
