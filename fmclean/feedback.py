"""Session feedback: what the analyst accepted, rejected, changed, asked or said, passed on to later suggestions.

Each of these becomes an entry. summarize() turns the entries into a short text that is added to later FM
prompts, so a correction such as "keep mixed breeds as their own category" shapes what comes next.

Feedback lasts for one session (one dataset) and is never carried to another dataset: in the evaluation
that would leak information from dev to test.
"""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from dataclasses import field as dc_field


@dataclass
class FeedbackEntry:
    kind: str  # accepted | rejected | modified | question | comment | categories
    field: str = ""
    issue_type: str = ""
    text: str = ""  # the analyst's own words (reason, question, comment)
    detail: str = ""  # what changed, e.g. "mapping 'Lab' -> 'Labrador Retriever' (suggested: 'Lab')"
    time: str = dc_field(default_factory=lambda: time.strftime("%H:%M:%S"))


@dataclass
class Feedback:
    entries: list[FeedbackEntry] = dc_field(default_factory=list)

    def add(self, kind: str, field_: str = "", issue_type: str = "", text: str = "", detail: str = "") -> FeedbackEntry:
        e = FeedbackEntry(kind, field_, issue_type, (text or "").strip(), (detail or "").strip())
        self.entries.append(e)
        return e

    def __len__(self) -> int:
        return len(self.entries)

    def summarize(self, focus_field: str | None = None, max_entries: int = 25) -> str:
        """The feedback as a short text. The analyst's own words and changes come first, then plain decisions;
        entries about focus_field come before the rest."""
        if not self.entries:
            return ""
        weight = {"comment": 0, "modified": 1, "categories": 1, "rejected": 2, "question": 3, "accepted": 4}
        ordered = sorted(self.entries, key=lambda e: (e.field != focus_field if focus_field else 0,
                                                      weight.get(e.kind, 5)))
        lines = []
        for e in ordered[:max_entries]:
            where = f"[{e.field}{', ' + e.issue_type if e.issue_type else ''}] " if e.field else ""
            parts = [f"{e.kind}"]
            if e.text:
                parts.append(f'analyst said: "{e.text}"')
            if e.detail:
                parts.append(e.detail)
            lines.append(f"- {where}{'; '.join(parts)}")
        if len(self.entries) > max_entries:
            lines.append(f"- … {len(self.entries) - max_entries} earlier entries omitted")
        return "\n".join(lines)

    def to_dicts(self) -> list[dict]:
        return [asdict(e) for e in self.entries]


def action_diff(recommended, final) -> str:
    """In words: how the analyst's final fix differs from the recommended one."""
    if recommended is None or final is None:
        return ""
    if recommended.op != final.op:
        return f"changed operation from {recommended.op} to {final.op}"
    if final.op == "map_values":
        rec = {m["from"]: m.get("to") for m in recommended.mapping}
        changes = [f"'{m['from']}' -> {m.get('to')!r} (suggested {rec.get(m['from'])!r})"
                   for m in final.mapping if rec.get(m["from"]) != m.get("to")]
        dropped = [f"'{f}'" for f in rec if f not in {m["from"] for m in final.mapping}]
        out = []
        if changes:
            out.append("changed mappings: " + "; ".join(changes[:10]))
        if dropped:
            out.append("removed mappings for " + ", ".join(dropped[:10]))
        return "; ".join(out)
    diffs = [f"{k} {getattr(recommended, k)!r} -> {getattr(final, k)!r}" for k in ("pattern", "replacement", "case")
             if getattr(recommended, k) != getattr(final, k)]
    return "changed " + ", ".join(diffs) if diffs else ""
