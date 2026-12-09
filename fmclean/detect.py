"""Finding issues (Stages A and B) and checking them: data in, verified issues out.

In order:
  1. Python counts: profile and statistics (profile.py, structure.py).
  2. A: the FM says what each field means.
  3. B: for each field, the FM judges the candidates the statistics found, and may add issues they missed.
  4. B-deps: the FM judges dependencies and duplicate records, if the statistics found any.
  5. B-propose: the FM suggests dependencies from what the fields mean; Python checks each one in the data.
  6. B-authority: if there are dependency issues, the FM says which sources to trust for which entities;
     Python checks this against the other sources (authority.py).
  7. B-cross: relationships between fields and duplicates, only if A found relationships.
  8. Verify (Python): each issue's selector is run on the full data, and the cited cells must exist and match.
For an accepted candidate, Python builds the selector (candidates.py), not the FM.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.candidates import Candidate, dataset_candidates, field_candidates
from fmclean.fm.schemas import DEPENDENCY_PROPOSALS, ISSUES, JUDGED_ISSUES, SEMANTIC_PROFILE
from fmclean.profile import as_text, overview, profile_field
from fmclean.records import CellKey, Dataset, cell_id, parse_cell_id
from fmclean.selectors import SelectorError, describe, run_selector
from fmclean.structure import _majority, dependency_groups, dependency_violations, scope_of, structural_profile

BROAD_SHARE = 0.5  # an issue covering more than half of a field gets a warning for the analyst


@dataclass
class Issue:
    id: str
    issue_type: str
    selector: dict
    explanation: str
    evidence_ids: list[str]
    confidence: float
    source: str  # "fm" | "baseline"
    status: str = "pending"  # verified | dropped
    drop_reason: str | None = None
    broad: bool = False
    cells: list[CellKey] = field(default_factory=list)

    @property
    def field(self) -> str:
        return self.selector.get("field", "")

    def summary(self) -> dict:
        d = asdict(self)
        d["cells"] = len(self.cells)
        d["selector_text"] = describe(self.selector)
        return d


@dataclass
class DetectionResult:
    dataset: str
    semantic: dict | None
    issues: list[Issue]
    calls: list[FMResult]
    authority: dict | None = None  # {"accepted": Authority as dict or None, "notes": [...]} (B:authority)

    @property
    def verified(self) -> list[Issue]:
        return [i for i in self.issues if i.status == "verified"]

    @property
    def dropped(self) -> list[Issue]:
        return [i for i in self.issues if i.status == "dropped"]

    def flagged_cells(self) -> dict[CellKey, set[str]]:
        """For each cell, the issue types the verified issues give it."""
        out: dict[CellKey, set[str]] = {}
        for i in self.verified:
            for c in i.cells:
                out.setdefault(c, set()).add(i.issue_type)
        return out

    def stats(self) -> dict:
        calls = self.calls
        return {
            "n_calls": len(calls),
            "n_schema_valid": sum(c.schema_valid for c in calls),
            "n_errors": sum(c.error is not None for c in calls),
            "input_tokens": sum(c.input_tokens for c in calls),
            "output_tokens": sum(c.output_tokens for c in calls),
            "latencies": [c.latency_s for c in calls if not c.cached and c.error is None],
            "n_issues": len(self.issues),
            "n_verified": len(self.verified),
            "n_dropped": len(self.dropped),
            "drop_reasons": [i.drop_reason for i in self.dropped],
        }


FIELD_WIDE_KINDS = {"dependency_violation", "duplicate_records", "missing_key"}  # these are not about how a field's values are written


def _whole_field_convention(ds: Dataset, issue: Issue, matched: set) -> bool:
    """True if an issue selects every non-empty value of its field and they are all written the same way
    (e.g. every value 'kg'). That is the field's convention, not a problem: the prompt says so, and Python
    makes sure."""
    if issue.selector.get("kind") in FIELD_WIDE_KINDS or not issue.field:
        return False
    values = [(k, as_text(v).strip()) for k, v in ds.values(issue.field)]
    filled = [(k, t) for k, t in values if t]
    return len(filled) >= 10 and len({t for _, t in filled}) == 1 and all(k in matched for k, _ in filled)


def verify(ds: Dataset, issue: Issue) -> Issue:
    try:
        cells = run_selector(ds, issue.selector)
    except SelectorError as e:
        issue.status, issue.drop_reason = "dropped", f"invalid selector: {e}"
        return issue
    if not cells:
        issue.status, issue.drop_reason = "dropped", "selector matches no cells"
        return issue
    matched = set(cells)
    cited = [parse_cell_id(e) for e in issue.evidence_ids]
    cited = [c for c in cited if c is not None]
    if issue.evidence_ids and not cited:
        issue.status, issue.drop_reason = "dropped", "evidence ids malformed"
        return issue
    if cited:
        exists = [c for c in cited if c in ds.cells or (c[1] == "*" and c[0] in ds.records)
                  or (issue.selector.get("kind") == "missing_key" and c[0] in ds.records)]
        if not exists:
            issue.status, issue.drop_reason = "dropped", "evidence ids do not exist (hallucinated)"
            return issue
        if not any(c in matched for c in exists):
            issue.status, issue.drop_reason = "dropped", "evidence not matched by selector"
            return issue
    else:
        issue.status, issue.drop_reason = "dropped", "no evidence cited"
        return issue
    if _whole_field_convention(ds, issue, matched):
        issue.status, issue.drop_reason = "dropped", "every value of the field is written this way: its convention"
        return issue
    issue.cells = cells
    n_field = len(ds.fields.get(issue.field, [])) or len(ds.records)
    issue.broad = len(cells) > BROAD_SHARE * n_field
    issue.status = "verified"
    return issue


def _issues_from(res: FMResult, source: str, prefix: str, default_field: str | None) -> list[Issue]:
    if not isinstance(res.data, dict):
        return []
    out = []
    for n, raw in enumerate(res.data.get("issues") or []):
        if not isinstance(raw, dict) or not isinstance(raw.get("selector"), dict):
            continue
        sel = dict(raw["selector"])
        if not sel.get("field") and default_field:
            sel["field"] = default_field
        out.append(Issue(
            id=f"{prefix}-{n + 1}", issue_type=str(raw.get("issue_type", "other")), selector=sel,
            explanation=str(raw.get("explanation", "")),
            evidence_ids=[str(e) for e in raw.get("evidence_ids") or []],
            confidence=float(raw.get("confidence") or 0), source=source,
        ))
    return out


def _judged(res: FMResult, candidates: list[Candidate]) -> list[Issue]:
    """The candidates the FM accepted, turned into issues (Python builds their selector and evidence)."""
    if not isinstance(res.data, dict):
        return []
    by_id = {c.id: c for c in candidates}
    out = []
    for j in res.data.get("judgements") or []:
        c = by_id.get(str(j.get("candidate")))
        if c is None or not j.get("is_issue"):
            continue
        out.append(Issue(id=c.id, issue_type=str(j.get("issue_type") or c.suggested_type), selector=dict(c.selector),
                         explanation=str(j.get("explanation", "")), evidence_ids=list(c.evidence_ids),
                         confidence=float(j.get("confidence") or 0), source="fm"))
    return out


def _sample_records(ds: Dataset, n: int = 15) -> list[dict]:
    out = []
    for rid in list(ds.records)[:n]:
        out.append({cell_id(k): as_text(v) for k, v in ds.cells.items() if k[0] == rid})
    return out


MIN_GROUPS = 3  # a suggested dependency needs at least 3 entities that appear in 2 or more records
MIN_CLEAR_SHARE = 0.5  # ... and at least half of them must have one clear majority value (otherwise the data contradicts it)


def _field_counts(ds: Dataset, semantic: dict | None) -> list[dict]:
    meaning = {f.get("field"): f for f in (semantic or {}).get("fields", []) if isinstance(f, dict)}
    out = []
    for f in ds.fields:
        texts = [as_text(v).strip() for _, v in ds.values(f) if as_text(v).strip()]
        m = meaning.get(f, {})
        out.append({"field": f, "label": ds.labels.get(f, f), "meaning": m.get("meaning"),
                    "semantic_type": m.get("semantic_type"), "n_values": len(texts), "n_distinct": len(set(texts))})
    return out


def proposed_dependencies(ds: Dataset, res: FMResult, covered: set) -> tuple[list[Issue], list[Issue]]:
    """Check the dependencies the FM suggested. Returns (issues to verify, suggestions the data does not
    support, as dropped issues). Python keeps a suggestion only if both fields are in the same record (or JSON
    list), enough entities appear in several records, at least half of these have a clear majority value, and
    some values break it.
    covered: (A, B) pairs that are already accepted."""
    from fmclean.candidates import _selector
    keep, rejected = [], []
    props = res.data.get("dependencies") or [] if isinstance(res.data, dict) else []
    for n, d in enumerate(props[:10]):
        a, b = str(d.get("determinant", "")), str(d.get("dependent", ""))
        sel = _selector("dependency_violation", b, other_field=a)
        issue = Issue(id=f"P{n + 1}", issue_type="cross_field_violation", selector=sel,
                      explanation=str(d.get("reason", "")), evidence_ids=[], confidence=float(d.get("confidence") or 0),
                      source="fm")
        why = None
        if a not in ds.fields or b not in ds.fields or a == b:
            why = "proposed fields do not exist"
        elif scope_of(a) != scope_of(b):
            why = "fields are not in the same record or array"
        elif (a, b) in covered:
            continue  # already found by the statistics and accepted
        else:
            multi = [g for g in dependency_groups(ds, a, b, include_empty=True).values()
                     if len([v for _, v in g if v]) >= 2]
            clear = sum(_majority(g) is not None for g in multi)
            cells = dependency_violations(ds, a, b)
            if len(multi) < MIN_GROUPS:
                why = f"too few entities with several values to check ({len(multi)})"
            elif clear < MIN_CLEAR_SHARE * len(multi):
                why = f"the data does not support it: a clear majority value in only {clear} of {len(multi)} groups"
            elif not cells:
                why = "no value breaks it"
            else:
                issue.evidence_ids = [cell_id(c) for c in cells[:3]]
                if all(not as_text(ds.cells.get(c)).strip() for c in cells):
                    issue.issue_type = "missing_value"
                keep.append(issue)
                continue
        issue.status, issue.drop_reason = "dropped", f"proposed dependency: {why}"
        rejected.append(issue)
    return keep, rejected


def semantic_profile(ds: Dataset, client: FMClient, run: int = 0, knowledge: str | None = None,
                     feedback: str | None = None) -> FMResult:
    return client.complete_json(prompts.SYSTEM_A,
                                prompts.user_a(ds.name, ds.kind, len(ds.records), overview(ds), knowledge, feedback),
                                SEMANTIC_PROFILE, schema_name="semantic_profile", stage="A", run=run)


def detect(ds: Dataset, client: FMClient, run: int = 0, use_semantic: bool = True,
           fields: list[str] | None = None, progress=None, knowledge: str | None = None,
           feedback: str | None = None, examples=None, k_examples: int = 8,
           propose_dependencies: bool = True, source_authority: bool = True) -> DetectionResult:
    """Find and verify the issues in a dataset.
    knowledge: optional documentation of the data (data dictionary, survey questions, code tables), given to
        every FM stage. Only the source's own documentation, never the answers.
    feedback: the analyst's earlier decisions and comments in this session (Feedback.summarize()).
    examples: optional few-shot examples (examples.Examples), up to k_examples per field in Stage B. They
        must come from other records than the ones being judged."""
    calls: list[FMResult] = []
    semantic: dict[str, Any] | None = None
    relationships: list[dict] = []
    by_field: dict[str, dict] = {}
    if use_semantic:
        a = semantic_profile(ds, client, run, knowledge, feedback)
        calls.append(a)
        if isinstance(a.data, dict):
            semantic = a.data
            by_field = {f.get("field"): f for f in a.data.get("fields", []) if isinstance(f, dict)}
            relationships = [r for r in a.data.get("relationships", []) if isinstance(r, dict)]

    issues: list[Issue] = []
    structure = structural_profile(ds)
    targets = fields or list(ds.fields)
    for n, f in enumerate(targets):
        if progress:
            progress(n, len(targets), f)
        rels = [r for r in relationships if f in (r.get("fields") or [])]
        cands = field_candidates(ds, f, structure["fields"][f], f"B{n + 1}")
        res = client.complete_json(prompts.SYSTEM_B,
                                   prompts.user_b(profile_field(ds, f), by_field.get(f), rels, ds.kind, knowledge,
                                                  feedback, [c.view() for c in cands],
                                                  examples.for_field(f, k_examples) if examples else None),
                                   JUDGED_ISSUES, schema_name="issue_judgements", stage=f"B:{f}", run=run)
        calls.append(res)
        issues += _judged(res, cands) + _issues_from(res, "fm", f"B{n + 1}", f)

    deps = [] if fields else dataset_candidates(ds, structure)
    if deps:
        res = client.complete_json(prompts.SYSTEM_DEPENDENCIES,
                                   prompts.user_dependencies([c.view() for c in deps],
                                                             (semantic or {}).get("fields", []), ds.kind, knowledge,
                                                             feedback),
                                   JUDGED_ISSUES, schema_name="issue_judgements", stage="B:deps", run=run)
        calls.append(res)
        issues += _judged(res, deps)

    rejected: list[Issue] = []
    if propose_dependencies and semantic and not fields:
        res = client.complete_json(prompts.SYSTEM_P, prompts.user_p(_field_counts(ds, semantic), ds.kind, knowledge,
                                                                    feedback),
                                   DEPENDENCY_PROPOSALS, schema_name="dependency_proposals", stage="B:propose", run=run)
        calls.append(res)
        covered = {(i.selector.get("other_field"), i.field) for i in issues
                   if i.selector.get("kind") == "dependency_violation"}
        found, rejected = proposed_dependencies(ds, res, covered)
        issues += found

    authority_info = None
    dep_issues = [i for i in issues if i.selector.get("kind") == "dependency_violation"]
    if source_authority and semantic and not fields and dep_issues:
        from fmclean import authority as auth
        pairs = [(i.selector.get("other_field"), i.field) for i in dep_issues]
        res = auth.suggest(ds, client, semantic, pairs, run, knowledge, feedback)
        calls.append(res)
        accepted, notes = auth.check(ds, res, pairs)
        authority_info = {"accepted": asdict(accepted) if accepted else None, "notes": notes,
                          "summary": accepted.describe() if accepted else None}
        if accepted:
            for i in dep_issues:
                if i.selector.get("other_field") == accepted.entity_field and i.field != accepted.source_field:
                    i.selector["authority"] = accepted.as_selector()

    if relationships:
        res = client.complete_json(
            prompts.SYSTEM_B_CROSS,
            prompts.user_b_cross(relationships, list(ds.fields), _sample_records(ds), ds.kind, knowledge, feedback),
            ISSUES, schema_name="issues", stage="B:cross", run=run)
        calls.append(res)
        issues += [i for i in _issues_from(res, "fm", "X", None)
                   if i.issue_type in ("cross_field_violation", "duplicate_record")]

    for i in issues:
        verify(ds, i)
    issues += rejected  # shown with their reason among the dropped issues
    return DetectionResult(dataset=ds.name, semantic=semantic, issues=issues, calls=calls, authority=authority_info)


def to_json(result: DetectionResult) -> str:
    return json.dumps({"dataset": result.dataset, "semantic": result.semantic,
                       "issues": [i.summary() for i in result.issues], "authority": result.authority,
                       "stats": result.stats()}, indent=1, default=str)
