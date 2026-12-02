"""Stage C (recommendation) and the "Why?" follow-up."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from fmclean.actions import Action, preview
from fmclean.detect import Issue
from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import EXPLANATION, RECOMMENDATION
from fmclean.profile import as_text, is_null_like
from fmclean.records import RECORD_PATH, Dataset, cell_id
from fmclean.structure import dependency_majorities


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


def majority_fix(ds: Dataset, issue: Issue) -> Recommendation:
    """A dependency violation's fix needs no FM (after Baran's and Cocoon's dependency repair): each value, or
    empty value, becomes the one that the other records sharing its determining value agree on. Set per cell,
    since the same wrong value can need different fixes in different groups."""
    other = issue.selector.get("other_field") or ""
    authority = issue.selector.get("authority")
    targets = dependency_majorities(ds, other, issue.field, authority=authority)
    cell_values = {cell_id(k): targets[k] for k in issue.cells if k in targets}
    action = Action(op="map_values", cell_values=cell_values)
    n_empty = sum(1 for k in issue.cells if k in targets and not as_text(ds.cells.get(k)).strip())
    explanation = (f"Each value becomes the one that the other records with the same {other} have"
                   + (f" (or, where one comes from a trusted source in {authority['source_field']}, that "
                      f"source's value)" if authority else "")
                   + (f"; {n_empty} empty value(s) are filled the same way." if n_empty else "."))
    risk = f"Assumes {other} is correct; if {other} itself is wrong, the change spreads its error."
    if authority:
        risk += " Trusts the sources the model named as authoritative; check them in the analysis summary."
    return Recommendation(issue.id, action if cell_values else None, explanation, risk,
                          preview(ds, issue.cells, action) if cell_values else [], None,
                          None if cell_values else "no value has a clear fix")


def emptied_values(prev: list[dict], action: Action) -> list[str]:
    """Values the action would make empty although they are not placeholders for missing. Only set_null and an
    explicit mapping to empty are meant to empty a value; anything else doing so is a broken suggestion (e.g. a
    regex that matches the whole value), which would silently delete data."""
    if action.op == "set_null":
        return []
    meant = {m.get("from") for m in action.mapping if m.get("to") in (None, "")} if action.op == "map_values" else set()
    out = []
    for r in prev:
        before, after = r["before"], r["after"]
        if (r["changed"] and as_text(after).strip() == "" and as_text(before).strip() and not is_null_like(before)
                and as_text(before) not in meant):
            out.append(as_text(before))
    return out


def recommend(ds: Dataset, issue: Issue, client: FMClient, semantic_field: dict | None = None,
              run: int = 0, max_values: int = 60, knowledge: str | None = None,
              feedback: str | None = None, examples=None, k_examples: int = 8) -> Recommendation:
    """examples: optional few-shot demonstrations (fmclean.examples.Examples) for the issue's field."""
    if issue.selector.get("kind") == "dependency_violation":
        return majority_fix(ds, issue)
    counts = Counter(as_text(ds.cells.get(k)) if k[1] != RECORD_PATH else f"record {k[0]}" for k in issue.cells)
    affected = [{"value": v, "count": c} for v, c in counts.most_common(max_values)]
    res = client.complete_json(prompts.SYSTEM_C, prompts.user_c(_issue_view(issue), semantic_field, affected,
                                                                len(issue.cells), knowledge, feedback,
                                                                examples.for_field(issue.field, k_examples)
                                                                if examples and issue.field else None),
                               RECOMMENDATION, schema_name="recommendation", stage=f"C:{issue.id}", run=run)
    if not isinstance(res.data, dict) or "op" not in res.data:
        return Recommendation(issue.id, None, "", "", [], res, error=res.error or "no valid recommendation")
    action = Action.from_dict(res.data)
    try:
        prev = preview(ds, issue.cells, action)
    except Exception as e:  # e.g. an invalid regex from the FM: show the issue, but no action
        return Recommendation(issue.id, None, res.data.get("explanation", ""), res.data.get("risk", ""), [], res,
                              error=f"recommended action failed: {e}")
    lost = emptied_values(prev, action)
    if lost:  # Python's guard: never offer a fix that deletes real values by accident
        return Recommendation(issue.id, None, res.data.get("explanation", ""), res.data.get("risk", ""), [], res,
                              error=f"the suggested {action.op} would empty {len(lost)} value(s) that are not "
                                    f"placeholders for missing (e.g. {lost[0]!r}), so it is not offered")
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
