"""A deterministic stand-in for a real FM, so the whole pipeline can be tested offline for free.

It answers Stage A with a minimal profile, Stage B by accepting the statistical candidates of the usual kinds
(not rare patterns, and not the most common way of writing a unit) plus the rule baseline's findings that no
accepted candidate covers (and, with params {"hallucinate": true}, one issue citing an id that does not exist),
the dependency call by accepting every candidate, and Stage C with a safe recommendation. Format standardisers:
the first standardiser that reads most example values of a field. JSON repair: a few regex fixes (quotes,
literals, trailing and missing commas, unclosed brackets), so the offline demo can repair simple files.
"""
from __future__ import annotations

import json
import re

from fmclean.fm.client import FMClient


class FakeClient(FMClient):
    dataset = None  # set by the caller: the Dataset being analysed

    def _closest(self, user: str, value: str) -> str:
        """The most frequent value of the field that differs from `value` by case/spacing or one edit."""
        from collections import Counter

        from fmclean.baseline import _edit1
        m = re.search(r'"field":\s*"([^"]+)"', user)
        if self.dataset is None or not m:
            return value.strip().title()
        counts = Counter(str(v).strip() for _, v in self.dataset.values(m.group(1)) if str(v).strip())
        key = value.strip().casefold()
        for cand, _ in counts.most_common():
            c = cand.casefold()
            if cand != value and (c == key or _edit1(c, key)):
                return cand
        return value.strip().title()

    def _judge(self, user: str) -> dict:
        from fmclean.baseline import detect_rules
        marker = "Candidates found by statistics (judge every one):\n" if "Evidence:" in user else "Candidates found by statistics:\n"
        cands = json.loads(user.rsplit(marker, 1)[1]) if marker in user else []
        units = [c for c in cands if c["kind"] == "unit"]
        main_unit = max(units, key=lambda c: c["n_values_affected"])["candidate"] if units else None
        judgements, accepted = [], set()
        for c in cands:
            ok = c["kind"] not in ("pattern",) and c["candidate"] != main_unit
            judgements.append({"candidate": c["candidate"], "is_issue": ok, "issue_type": None,
                               "explanation": "Offline demo judgement by candidate kind.", "confidence": 0.7 if ok else 0.3})
            if ok:
                accepted.update(v for v in c.get("values", []) if not v.startswith("... "))
        issues = []
        if "Evidence:" in user:
            m = re.search(r'"field":\s*"([^"]+)"', user.split("Evidence:", 1)[1])
            f = m.group(1) if m else ""
            res = detect_rules(self.dataset) if self.dataset is not None else None
            for i in (res.issues if res else []):
                covered = i.selector.get("kind") == "value_in" and set(i.selector.get("values") or []) <= accepted
                if i.field == f and i.status == "verified" and not covered:
                    issues.append({"issue_type": i.issue_type, "selector": i.selector, "explanation": i.explanation,
                                   "evidence_ids": i.evidence_ids, "confidence": 0.8})
            if self.spec.params.get("hallucinate"):
                issues.append({"issue_type": "other", "selector": {**(issues[0]["selector"] if issues else {
                    "kind": "non_numeric", "field": f, "pattern": None, "values": [], "min": None, "max": None,
                    "other_field": None, "op": None, "key_fields": [], "include_empty": False})},
                    "explanation": "made up", "evidence_ids": ["no-such-record:" + f], "confidence": 0.5})
        return {"judgements": judgements, "issues": issues}

    @staticmethod
    def _format_plan(user: str) -> dict:
        from fmclean.formats import STANDARDIZERS, convert, infer_date_order
        views = json.loads(user.rsplit("then rare ones):\n", 1)[1])
        out = []
        for v in views:
            ex = [e for e in v["examples"] if e]
            pick = None
            for kind in ("boolean", "date", "time", "email", "url", "number", "phone"):
                if kind == "boolean" and not any(re.search("[a-z]", e, re.I) for e in ex):
                    continue
                target = STANDARDIZERS[kind]["targets"][0]
                opts = {"date_order": v.get("date_order_shown_by_values") or "MDY", "decimal_mark": "."}
                conv = [convert(e, kind, target, opts) for e in ex]
                if ex and sum(c is not None for c in conv) >= 0.8 * len(ex) and any(c not in (None, e) for c, e in zip(conv, ex)):
                    pick = (kind, target, opts)
                    break
            kind, target, opts = pick or (None, None, {})
            out.append({"field": v["field"], "standardizer": kind, "target": target,
                        "date_order": (opts.get("date_order") or infer_date_order(ex) or "MDY") if kind == "date" else None,
                        "country_code": None, "decimal_mark": "." if kind == "number" else None,
                        "reason": "offline demo: most example values can be read by this standardiser" if kind
                        else "offline demo: no standardiser reads these values"})
        return {"fields": out}

    @staticmethod
    def _repair(user: str) -> dict:
        part = user.split("<part>\n", 1)[1].rsplit("\n</part>", 1)[0]
        fixed, changes = part, []

        def sub(pattern, repl, what, flags=0):
            nonlocal fixed
            new = re.sub(pattern, repl, fixed, flags=flags)
            if new != fixed:
                changes.append(what)
                fixed = new

        sub(r"\b(True|False|None|undefined|NaN)\b(?=\s*[,}\]\n])",
            lambda m: {"True": "true", "False": "false"}.get(m.group(1), "null"), "literals to JSON")
        sub(r"'([^'\\\n]*)'", r'"\1"', "single quotes to double quotes")
        sub(r'([{,]\s*)([A-Za-z_][\w\-]*)\s*:', r'\1"\2":', "quoted keys")
        sub(r",(\s*[}\]])", r"\1", "removed trailing commas")
        sub(r'("|\d|true|false|null|[}\]])(\s*\n\s*)(["{\[])', r"\1,\2\3", "added missing commas")
        stack = []
        in_str = esc = False
        for ch in fixed:
            if in_str:
                esc, in_str = (False, in_str) if esc else (ch == "\\", ch != '"')
                continue
            if ch == '"':
                in_str = True
            elif ch in "{[":
                stack.append("}" if ch == "{" else "]")
            elif ch in "}]" and stack:
                stack.pop()
        if stack and "whole file" in user:
            fixed = fixed.rstrip() + "".join(reversed(stack)) + ("\n" if part.endswith("\n") else "")
            changes.append("closed unclosed brackets")
        return {"repaired": fixed, "changes": changes or ["no change found (offline demo)"]}

    def _call(self, system, user, schema, schema_name):
        from fmclean.baseline import detect_rules
        if schema_name == "ping":
            out = {"ok": True, "echo": "pong"}
            text = json.dumps(out)
            return {"text": text, "input_tokens": 30, "output_tokens": 10, "stop_reason": "end_turn"}
        if schema_name == "semantic_profile":
            fields = json.loads(user.split("letters=a):\n", 1)[1])
            out = {"dataset_description": "test", "relationships": [], "fields": [
                {"field": f["field"], "meaning": f["label"], "semantic_type": "unknown", "expected_format": None,
                 "allowed_values": [], "plausible_min": None, "plausible_max": None, "can_be_empty": True,
                 "notes": None} for f in fields]}
        elif schema_name == "format_plan":
            out = self._format_plan(user)
        elif schema_name == "dependency_proposals":
            out = {"dependencies": self.spec.params.get("propose", [])}  # the demo proposes none unless told to
        elif schema_name == "source_authority":  # the demo trusts no source unless told to
            out = self.spec.params.get("authority") or {"source_field": "", "entity_field": "", "rules": []}
        elif schema_name == "json_repair":
            out = self._repair(user)
        elif schema_name == "issue_judgements":
            out = self._judge(user)
        elif schema_name == "issues":
            m = re.search(r'"field":\s*"([^"]+)"', user.split("Evidence:", 1)[1])
            f = m.group(1) if m else ""
            res = detect_rules(self.dataset) if self.dataset is not None else None
            issues = []
            for i in (res.issues if res else []):
                if i.field == f and i.status == "verified":
                    issues.append({"issue_type": i.issue_type, "selector": i.selector, "explanation": i.explanation,
                                   "evidence_ids": i.evidence_ids, "confidence": 0.8})
            if self.spec.params.get("hallucinate"):
                issues.append({"issue_type": "other", "selector": {**(issues[0]["selector"] if issues else {
                    "kind": "non_numeric", "field": f, "pattern": None, "values": [], "min": None, "max": None,
                    "other_field": None, "op": None, "key_fields": [], "include_empty": False})},
                    "explanation": "made up", "evidence_ids": ["no-such-record:" + f], "confidence": 0.5})
            out = {"issues": issues}
        elif schema_name == "recommendation":
            issue_type = re.search(r'"issue_type":\s*"([^"]+)"', user)
            issue_type = issue_type.group(1) if issue_type else ""
            values = [v for v in re.findall(r'"value":\s*"((?:[^"\\]|\\.)*)"', user.split("Distinct affected values", 1)[-1])]
            out = {"op": "flag_only", "mapping": [], "pattern": None, "replacement": None, "case": None,
                   "explanation": "The correct value can't be inferred, so these values are flagged for review.",
                   "risk": "None: values are not changed."}
            if issue_type == "disguised_missing":
                out.update(op="set_null", explanation="These are placeholders, not real values; make them empty.",
                           risk="Loses the difference between 'unknown' and 'not entered'.")
            elif issue_type == "whitespace_or_case" and any(v != v.strip() or "  " in v for v in values):
                out.update(op="trim_whitespace", explanation="Remove stray spaces.", risk="Very low.")
            elif issue_type in ("whitespace_or_case", "typo_variant") and values:
                out.update(op="map_values", mapping=[{"from": v, "to": self._closest(user, v)} for v in values],
                           explanation="Map each variant to the closest frequent value (offline demo guess).",
                           risk="The demo can't know the right spelling; check each mapping.")
        elif schema_name == "category_proposal":
            from fmclean.baseline import _edit1
            from fmclean.standardize import norm_key
            groups = json.loads(user.rsplit("(with their variants):\n", 1)[1])
            cats: list[str] = []
            for g in groups:
                k = norm_key(g["value"])
                if g["count"] >= 3 and not any(_edit1(norm_key(c), k) or norm_key(c) == k for c in cats):
                    cats.append(g["value"].strip())
            cats = cats[:40]
            out = {"applicable": len(cats) >= 2, "reason": "frequent values used as categories (offline demo)",
                   "categories": [{"name": c, "description": ""} for c in cats], "attributes": [],
                   "unknown_label": "Unknown"}
        elif schema_name == "category_mapping":
            from fmclean.baseline import _edit1
            from fmclean.standardize import norm_key
            cats = [c["name"] for c in json.loads(re.search(r"Categories:\n(\[.*?\])\nUnknown label", user, re.S).group(1))]
            values = json.loads(user.rsplit("):\n", 1)[1])
            maps = []
            for v in values:
                k = norm_key(v["value"])
                hit = next((c for c in cats if norm_key(c) == k or _edit1(norm_key(c), k)), None)
                if hit is None:  # a category name contained as whole words, longest first
                    hit = next((c for c in sorted(cats, key=len, reverse=True)
                                if re.search(rf"\b{re.escape(norm_key(c))}\b", k)), "Unknown")
                maps.append({"value": v["value"], "category": hit, "attributes": [], "confidence": 0.6})
            out = {"mappings": maps}
        else:
            out = {"answer": "Based on the cited evidence (offline demo answer). Your comment is noted and will "
                             "be used for later suggestions.", "cited_ids": []}
        text = json.dumps(out)
        return {"text": text, "input_tokens": len(system + user) // 4, "output_tokens": len(text) // 4,
                "stop_reason": "end_turn"}
