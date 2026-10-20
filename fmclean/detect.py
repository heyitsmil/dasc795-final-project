"""Stages A and B plus verification: dataset in, verified issues out.

  profile (Python) -> A: semantic profile (FM) -> B: issues per field (FM)
  -> B-cross: relationships/duplicates (FM, only if A found relationships)
  -> verify (Python): selector runs on the full data, evidence ids must exist and match.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import ISSUES, SEMANTIC_PROFILE
from fmclean.profile import as_text, overview, profile_field
from fmclean.records import CellKey, Dataset, cell_id, parse_cell_id
from fmclean.selectors import SelectorError, describe, run_selector

BROAD_SHARE = 0.5  # selectors matching more than this share of a field are flagged for the analyst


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

    @property
    def verified(self) -> list[Issue]:
        return [i for i in self.issues if i.status == "verified"]

    @property
    def dropped(self) -> list[Issue]:
        return [i for i in self.issues if i.status == "dropped"]

    def flagged_cells(self) -> dict[CellKey, set[str]]:
        """cell -> issue types predicted for it (union over verified issues)."""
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


def _sample_records(ds: Dataset, n: int = 15) -> list[dict]:
    out = []
    for rid in list(ds.records)[:n]:
        out.append({cell_id(k): as_text(v) for k, v in ds.cells.items() if k[0] == rid})
    return out


def semantic_profile(ds: Dataset, client: FMClient, run: int = 0, knowledge: str | None = None) -> FMResult:
    return client.complete_json(prompts.SYSTEM_A,
                                prompts.user_a(ds.name, ds.kind, len(ds.records), overview(ds), knowledge),
                                SEMANTIC_PROFILE, schema_name="semantic_profile", stage="A", run=run)


def detect(ds: Dataset, client: FMClient, run: int = 0, use_semantic: bool = True,
           fields: list[str] | None = None, progress=None, knowledge: str | None = None,
           feedback: str | None = None) -> DetectionResult:
    """knowledge: optional documentation of the data (data dictionary, survey questions, code tables),
    given to every FM stage. Must contain source documentation only, never ground-truth labels.
    feedback: the analyst's earlier decisions/comments in this session (Feedback.summarize())."""
    calls: list[FMResult] = []
    semantic: dict[str, Any] | None = None
    relationships: list[dict] = []
    by_field: dict[str, dict] = {}
    if use_semantic:
        a = semantic_profile(ds, client, run, knowledge)
        calls.append(a)
        if isinstance(a.data, dict):
            semantic = a.data
            by_field = {f.get("field"): f for f in a.data.get("fields", []) if isinstance(f, dict)}
            relationships = [r for r in a.data.get("relationships", []) if isinstance(r, dict)]

    issues: list[Issue] = []
    targets = fields or list(ds.fields)
    for n, f in enumerate(targets):
        if progress:
            progress(n, len(targets), f)
        rels = [r for r in relationships if f in (r.get("fields") or [])]
        res = client.complete_json(prompts.SYSTEM_B, prompts.user_b(profile_field(ds, f), by_field.get(f), rels, ds.kind, knowledge,
                                                                  feedback),
                                   ISSUES, schema_name="issues", stage=f"B:{f}", run=run)
        calls.append(res)
        issues += _issues_from(res, "fm", f"B{n + 1}", f)

    if relationships:
        res = client.complete_json(
            prompts.SYSTEM_B_CROSS,
            prompts.user_b_cross(relationships, list(ds.fields), _sample_records(ds), ds.kind, knowledge),
            ISSUES, schema_name="issues", stage="B:cross", run=run)
        calls.append(res)
        issues += [i for i in _issues_from(res, "fm", "X", None)
                   if i.issue_type in ("cross_field_violation", "duplicate_record")]

    for i in issues:
        verify(ds, i)
    return DetectionResult(dataset=ds.name, semantic=semantic, issues=issues, calls=calls)


def to_json(result: DetectionResult) -> str:
    return json.dumps({"dataset": result.dataset, "semantic": result.semantic,
                       "issues": [i.summary() for i in result.issues], "stats": result.stats()}, indent=1, default=str)
