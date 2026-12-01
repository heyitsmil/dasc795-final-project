"""Few-shot demonstrations (after Narayan, Chami, Orr & Ré 2022, "Can foundation models wrangle your data?").

Narayan et al. show an FM a handful of labelled values ("is there an error in this value? yes/no", with the
correction) before asking about a new one. Here a demonstration is one value of a field with a person's verdict:

  {"value": "Labrador retriver", "verdict": "error", "issue_type": "typo_variant", "corrected": "Labrador Retriever"}
  {"value": "Beagle", "verdict": "correct"}

Where demonstrations may come from (never from the values being judged):
  * the analyst's decisions in THIS session (from_decisions): accepted or modified changes are errors with
    their correction, rejected issues are correct values. Like feedback, they are not carried across datasets.
  * labelled records outside the evaluation sample (eval/few_shot.py: the "rest" split of a benchmark).

Stage B and C prompts include the demonstrations of the field they are about (prompts._examples); with no
demonstrations the prompts are unchanged.
"""
from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass, field

from fmclean.profile import as_text
from fmclean.records import field_of


@dataclass
class Example:
    field: str
    value: str
    verdict: str  # "error" | "correct"
    corrected: str | None = None
    issue_type: str | None = None

    def view(self) -> dict:
        out = {"value": self.value, "verdict": self.verdict}
        if self.verdict == "error":
            out["issue_type"] = self.issue_type
            out["corrected"] = self.corrected
        return out


@dataclass
class Examples:
    """Demonstrations per field (field ids as in Dataset.fields, e.g. "patient.drug[].medicinalproduct")."""
    by_field: dict[str, list[Example]] = field(default_factory=lambda: defaultdict(list))

    def add(self, ex: Example) -> None:
        f = field_of(ex.field)
        known = {(e.value, e.verdict) for e in self.by_field[f]}
        if (ex.value, ex.verdict) not in known:
            self.by_field[f].append(Example(f, ex.value, ex.verdict, ex.corrected, ex.issue_type))

    def __len__(self) -> int:
        return sum(len(v) for v in self.by_field.values())

    def for_field(self, f: str, k: int = 8, seed: int = 795, exclude: set[str] | None = None) -> list[dict]:
        """Up to k demonstrations for one field, errors and correct values balanced, in a fixed order.
        exclude: values that are being judged right now (a demonstration never shows the answer itself)."""
        pool = [e for e in self.by_field.get(field_of(f), []) if not exclude or e.value not in exclude]
        errors = [e for e in pool if e.verdict == "error"]
        correct = [e for e in pool if e.verdict == "correct"]
        rng = random.Random(f"{seed}:{f}")
        rng.shuffle(errors)
        rng.shuffle(correct)
        n_err = min(len(errors), max(k - min(len(correct), k // 2), 0))
        chosen = errors[:n_err] + correct[:k - n_err]
        rng.shuffle(chosen)
        return [e.view() for e in chosen]


def from_decisions(ds, issues: list, decisions: dict, recs: dict, per_issue: int = 3) -> Examples:
    """Demonstrations from the analyst's decisions: an accepted or modified change shows its before -> after
    values (errors with their correction), a rejected issue shows its values as correct."""
    from fmclean.actions import preview
    out = Examples()
    for issue in issues:
        dec = decisions.get(issue.id)
        if not dec or not issue.field:
            continue
        if dec["decision"] == "rejected":
            seen = []
            for k in issue.cells:
                v = as_text(ds.cells.get(k))
                if v.strip() and v not in seen:
                    seen.append(v)
            for v in seen[:per_issue]:
                out.add(Example(issue.field, v, "correct"))
            continue
        action = dec.get("action")
        if action is None or action.op in ("flag_only", "drop_records"):
            continue
        shown = 0
        for row in preview(ds, issue.cells, action):
            if row["changed"] and shown < per_issue:
                after = row["after"]
                out.add(Example(issue.field, as_text(row["before"]), "error",
                                None if after is None else as_text(after), issue.issue_type))
                shown += 1
    return out
