"""One-shot repair of broken JSON structure (after Mondal, Audiffren, Dolamic, Bovet & Cudré-Mauroux 2024,
"Cleaning semi-structured errors in open data using large language models").

Mondal et al. give an LLM one example of a broken record and its repair, then the broken text. Here:

  diagnose()  Python: where the parser fails (each broken line of JSON Lines; the first error of a JSON file)
  repair()    FM:     the broken part (a JSON Lines record, the whole file if small, else a window of lines
                      around the error) -> repaired text, with the one-shot example in the prompt
              Python: splices the repair in, re-parses, repeats for the next error (bounded rounds)
  verify      Python: the content is unchanged: the words and numbers of the file (everything except quotes,
                      brackets, commas, colons and whitespace) must be the same before and after, apart from
                      literals rewritten to JSON (True -> true, None -> null); any other difference is listed
                      for the analyst, who accepts or rejects the repaired file as a whole (a diff is shown).
"""
from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from dataclasses import dataclass, field

from fmclean.fm import prompts
from fmclean.fm.client import FMClient, FMResult
from fmclean.fm.schemas import JSON_REPAIR

WHOLE_FILE_CHARS = 12_000  # files up to this size are sent whole; larger ones a window around each error
WINDOW_LINES = 15  # lines before and after the error line
LITERALS = {"True": "true", "False": "false", "None": "null", "undefined": "null", "NaN": "null"}


@dataclass
class Problem:
    line: int  # 1-based
    column: int
    message: str


@dataclass
class RepairResult:
    original: str
    repaired: str
    parsed: bool
    jsonl: bool
    steps: list[dict] = field(default_factory=list)  # {"lines": "a-b", "changes": [...], "error": ...}
    content_added: list[str] = field(default_factory=list)
    content_removed: list[str] = field(default_factory=list)
    remaining: list[Problem] = field(default_factory=list)
    calls: list[FMResult] = field(default_factory=list)

    @property
    def content_preserved(self) -> bool:
        return not self.content_added and not self.content_removed

    def diff(self, context: int = 1) -> str:
        return "".join(difflib.unified_diff(self.original.splitlines(True), self.repaired.splitlines(True),
                                            "broken", "repaired", n=context))


def is_jsonl(text: str, name: str = "") -> bool:
    return name.lower().endswith(".jsonl")


def diagnose(text: str, jsonl: bool = False) -> list[Problem]:
    """Every broken line of JSON Lines; the first parse error of a JSON document (later ones only show once it
    is fixed). Empty list = it parses."""
    if jsonl:
        out = []
        for n, line in enumerate(text.splitlines(), start=1):
            if line.strip():
                try:
                    json.loads(line)
                except json.JSONDecodeError as e:
                    out.append(Problem(n, e.colno, e.msg))
        return out
    try:
        json.loads(text)
        return []
    except json.JSONDecodeError as e:
        return [Problem(e.lineno, e.colno, e.msg)]


_TOKEN = re.compile(r"""[^\s"'{}\[\],:]+""")


def content_tokens(text: str) -> Counter:
    """Words and numbers, ignoring JSON punctuation and quoting; literals normalised to JSON."""
    unescaped = text.replace("\\n", " ").replace("\\t", " ").replace('\\"', " ").replace("\\\\", "\\")
    return Counter(LITERALS.get(t, t) for t in _TOKEN.findall(unescaped)
                   if not t.startswith("//") and not t.startswith("/*") and t != "*/")


def _ask(client: FMClient, part: str, error: str, whole: bool, before: str, after: str, stage: str,
         run: int) -> tuple[str | None, list[str], FMResult]:
    res = client.complete_json(prompts.SYSTEM_R, prompts.user_r(part, error, whole, before, after), JSON_REPAIR,
                               schema_name="json_repair", stage=stage, run=run)
    d = res.data if isinstance(res.data, dict) else {}
    fixed = d.get("repaired")
    if isinstance(fixed, str):
        fixed = re.sub(r"^```(?:json)?\n|\n?```$", "", fixed.strip("\n"))
    return (fixed if isinstance(fixed, str) else None), [str(c) for c in d.get("changes") or []], res


def repair(text: str, client: FMClient, jsonl: bool = False, max_rounds: int = 8, run: int = 0) -> RepairResult:
    out = RepairResult(original=text, repaired=text, parsed=False, jsonl=jsonl)
    if jsonl:
        lines = text.splitlines()
        for p in diagnose(text, jsonl=True)[:max_rounds * 25]:
            fixed, changes, res = _ask(client, lines[p.line - 1], f"line {p.line}: {p.message}", False, "", "",
                                       f"R:line{p.line}", run)
            out.calls.append(res)
            if fixed is not None and "\n" not in fixed.strip():
                lines[p.line - 1] = fixed.strip()
            out.steps.append({"lines": str(p.line), "changes": changes, "error": p.message,
                              "fixed": fixed is not None and not diagnose(lines[p.line - 1], jsonl=True)})
        out.repaired = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    else:
        current = text
        for rnd in range(max_rounds):
            problems = diagnose(current)
            if not problems:
                break
            p = problems[0]
            lines = current.splitlines(keepends=True)
            whole = len(current) <= WHOLE_FILE_CHARS
            lo, hi = (0, len(lines)) if whole else (max(p.line - 1 - WINDOW_LINES, 0), min(p.line + WINDOW_LINES, len(lines)))
            part = "".join(lines[lo:hi])
            before = "" if whole else "".join(lines[max(lo - 3, 0):lo])
            after = "" if whole else "".join(lines[hi:hi + 3])
            fixed, changes, res = _ask(client, part, f"line {p.line}, column {p.column}: {p.message}", whole,
                                       before, after, f"R:{rnd}", run)
            out.calls.append(res)
            out.steps.append({"lines": f"{lo + 1}-{hi}", "changes": changes, "error": p.message})
            if fixed is None:
                break
            if part.endswith("\n") and not fixed.endswith("\n"):
                fixed += "\n"
            new = "".join(lines[:lo]) + fixed + "".join(lines[hi:])
            if new == current:
                break  # no progress
            current = new
        out.repaired = current
    out.remaining = diagnose(out.repaired, jsonl)
    out.parsed = not out.remaining
    before, after = content_tokens(text), content_tokens(out.repaired)
    out.content_added = sorted((after - before).elements())
    out.content_removed = sorted((before - after).elements())
    return out
