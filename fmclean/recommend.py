"""Stage C (recommendation) and the "Why?" follow-up."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from fmclean.actions import Action, preview
from fmclean.detect import Issue
from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import EXPLANATION, RECOMMENDATION
from fmclean.profile import as_text
from fmclean.records import RECORD_PATH, Dataset


@dataclass
class Recommendation:
    issue_id: str
    action: Action | None
    explanation: str
    risk: str
    preview: list[dict]
    call: FMResult | None
    error: str | None = None


def _issue_view(issue: Issue) -> dict:
    return {"issue_type": issue.issue_type, "selector": issue.selector, "explanation": issue.explanation,
            "evidence_ids": issue.evidence_ids, "confidence": issue.confidence}


def recommend(ds: Dataset, issue: Issue, client: FMClient, semantic_field: dict | None = None,
              run: int = 0, max_values: int = 60, knowledge: str | None = None,
              feedback: str | None = None) -> Recommendation:
    counts = Counter(as_text(ds.cells.get(k)) if k[1] != RECORD_PATH else f"record {k[0]}" for k in issue.cells)
    affected = [{"value": v, "count": c} for v, c in counts.most_common(max_values)]
    res = client.complete_json(prompts.SYSTEM_C, prompts.user_c(_issue_view(issue), semantic_field, affected,
                                                                len(issue.cells), knowledge, feedback),
                               RECOMMENDATION, schema_name="recommendation", stage=f"C:{issue.id}", run=run)
    if not isinstance(res.data, dict) or "op" not in res.data:
        return Recommendation(issue.id, None, "", "", [], res, error=res.error or "no valid recommendation")
    action = Action.from_dict(res.data)
    try:
        prev = preview(ds, issue.cells, action)
    except Exception as e:  # e.g. an invalid regex from the FM: show the issue, but no action
        return Recommendation(issue.id, None, res.data.get("explanation", ""), res.data.get("risk", ""), [], res,
                              error=f"recommended action failed: {e}")
    return Recommendation(issue.id, action, res.data.get("explanation", ""), res.data.get("risk", ""), prev, res)


def explain(issue: Issue, rec: Recommendation, client: FMClient, question: str = "Why is this recommended?",
            knowledge: str | None = None, feedback: str | None = None) -> FMResult:
    """Answer the analyst's question or comment about one recommendation (the "Why?" / ask box)."""
    action = rec.action.__dict__ if rec.action else None
    return client.complete_json(prompts.SYSTEM_WHY,
                                prompts.user_why(_issue_view(issue), {"action": action, "explanation": rec.explanation,
                                                                      "risk": rec.risk}, rec.preview[:10], question,
                                                    knowledge, feedback),
                                EXPLANATION, schema_name="explanation", stage=f"why:{issue.id}")
