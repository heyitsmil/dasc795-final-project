"""The analyst's app: upload data, review the suggested fixes, and apply only the ones you approve.

    streamlit run app.py

Without an API key it runs the offline demo model. Every decision is saved to logs/decisions.jsonl
(see eval/decisions.py).
"""
from __future__ import annotations

import hashlib
from collections import Counter
import json
import os
import tempfile
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from fmclean.actions import Action, apply, export, preview
from fmclean.detect import detect
from fmclean.examples import Examples, from_decisions
from fmclean.feedback import Feedback, action_diff
from fmclean.formats import STANDARDIZERS, build as build_format, suggest as suggest_formats
from fmclean.json_repair import diagnose, repair
from fmclean.fm.client import ModelSpec, has_credentials, load_env, make_client
from fmclean.fm.schemas import ACTION_OPS
from fmclean.loaders import detect_kind, load
from fmclean.profile import as_text
from fmclean.recommend import explain, recommend
from fmclean.selectors import describe
from fmclean.standardize import apply_plan, candidate_fields, map_all, propose
from eval.datasets import OPENFDA_FIELDS, load_split

ROOT = Path(__file__).resolve().parent
DECISION_LOG = Path(os.environ.get("FMCLEAN_DECISION_LOG", ROOT / "logs" / "decisions.jsonl"))
KNOWLEDGE = ROOT / "knowledge"
SELECTED = ROOT / "eval" / "results" / "selected_models.json"
# The default model, chosen on dev by the rule in the paper (best mean cleaning F1, ties within 0.02 go to the
# cheaper model) and confirmed on test with prompt v19. Claude Haiku 5.5 is the cheaper, faster option.
DEFAULT_MODEL = "gemini-3.8-flash"
SAMPLES = {  # name -> (file, loader options, documentation file)
    "Debug set (vet visits, CSV)": (ROOT / "data/injected/debug_dirty.csv", {"id_column": "visit_id"}, "vet_visits.md"),
    "Vet visits (nested JSON)": (ROOT / "data/injected/vet_visits_dirty.json", {"id_key": "visit_id"}, "vet_visits.md"),
    "Pet names (TSV)": (ROOT / "data/raw/PetNames.tsv", {}, "petnames.md"),
    "openFDA reports (JSON)": (ROOT / "data/raw/openfda_events.json",
                               {"records_key": "results", "id_key": "safetyreportid", "keep_fields": OPENFDA_FIELDS},
                               "openfda.md"),
    "Contacts (broken JSON)": (ROOT / "data/samples/broken_contacts.json", {"id_key": "id"}, None),
}
# Benchmark splits, loaded as the evaluation loads them (same record ids, so the same prompts and cached answers).
SPLIT_SAMPLES = {"Beers (benchmark, dev records)": ("beers", "dev")}
FAKE = ModelSpec("Offline demo (no API)", "fake", "fake")
STATUS_STYLE = {"accepted": ("✅", "green"), "modified": ("✏️", "orange"), "rejected": ("✖", "red")}

st.set_page_config(page_title="FM data cleaner", page_icon="🧹", layout="wide")
load_env()


def secrets_to_env() -> None:
    """On Streamlit Community Cloud the API keys are in the app's Secrets, not in a .env file."""
    try:
        items = dict(st.secrets)
    except Exception:  # no secrets file: running locally
        return
    for k, v in items.items():
        if isinstance(v, str) and k.isupper() and not os.environ.get(k):
            os.environ[k] = v


secrets_to_env()
ss = st.session_state
# The public online version (FMCLEAN_PUBLIC=1 in its Secrets) offers only the default model, takes smaller files
# and limits what one session can spend; after that the offline demo model takes over. Run locally for more.
PUBLIC = os.environ.get("FMCLEAN_PUBLIC") == "1"
PUBLIC_MODELS = ["gemini-3.8-flash"]
PUBLIC_MAX_RECORDS = 2000
PUBLIC_SESSION_USD = 1.0


# ---------------------------------------------------------------------------------- helpers
# The models offered to the analyst: the four finalists of the evaluation, default first, then a local model
# (data never leaves the computer). The offline demo is added last. eval/models.json keeps every model tested.
OFFERED = ["gemini-3.8-flash", "claude-haiku-5-5", "claude-opus-5-5", "gpt-6-luna", "llama-3.1-8b"]


def models() -> list[ModelSpec]:
    cfg = json.loads((ROOT / "eval" / "models.json").read_text())
    specs = {m["name"]: ModelSpec.from_dict(m) for m in cfg["models"]}
    offered = [specs[n] for n in (PUBLIC_MODELS if PUBLIC else OFFERED) if n in specs]
    return [s for s in offered if s.model != "TODO" and has_credentials(s.provider)] + [FAKE]


def reset_review() -> None:
    for k in ("result", "recs", "decisions", "why", "editing", "applied", "changes", "std", "std_applied", "formats"):
        ss.pop(k, None)


def load_input(src_key: str, path: Path, opts: dict, name: str, knowledge_file: str | None = None) -> None:
    if ss.get("src_key") == src_key:
        return
    path = ss.get("repaired_files", {}).get(src_key, path)  # a broken JSON file the analyst has repaired
    try:
        ds = load(path, **opts)
    except json.JSONDecodeError as e:  # broken JSON: offer the one-shot repair (main area)
        for k in ("ds", "result"):
            ss.pop(k, None)
        ss.src_key = src_key
        ss.broken = {"src_key": src_key, "path": path, "opts": opts, "name": name, "error": f"line {e.lineno}, column {e.colno}: {e.msg}",
                     "knowledge_file": knowledge_file, "jsonl": path.suffix.lower() == ".jsonl"}
        ss.knowledge_text = ""
        return
    ss.pop("broken", None)
    if PUBLIC and len(ds.records) > PUBLIC_MAX_RECORDS:
        st.error(f"The online version takes files of up to {PUBLIC_MAX_RECORDS:,} records; this one has "
                 f"{len(ds.records):,}. Run the app on your own computer for larger files (see the README).")
        return
    ds.name = name
    ss.src_key, ss.ds, ss.history, ss.calls = src_key, ds, [], []
    kf = KNOWLEDGE / knowledge_file if knowledge_file else None
    ss.knowledge_text = kf.read_text() if kf and kf.exists() else ""
    ss.feedback = Feedback()  # feedback belongs to this dataset's session only
    ss.examples = Examples()  # and so do the labelled examples from the analyst's decisions
    reset_review()


def fb_text(field: str | None = None) -> str | None:
    """The analyst's feedback so far, as text for the next prompts (entries about `field` first)."""
    fb = ss.get("feedback")
    return fb.summarize(field) or None if fb else None


def examples() -> Examples | None:
    """Labelled examples from the analyst's decisions in this session (after Narayan et al.), if switched on."""
    ex = ss.get("examples")
    return ex if ss.get("use_examples", True) and ex is not None and len(ex) else None


def knowledge_text() -> str | None:
    return ss.get("knowledge_text") or None


def client_for(d):
    if PUBLIC and ss.spec.provider != "fake" and (session_cost() or 0) >= PUBLIC_SESSION_USD:
        st.warning("This session has used its share of the online model, so the offline demo model takes over. "
                   "To keep using a real model, run the app on your own computer with your own API key.")
        client = make_client(FAKE)
        client.dataset = d
        return client
    client = make_client(ss.spec)
    if ss.spec.provider == "fake":
        client.dataset = d
    return client


def log_event(entry: dict) -> None:
    DECISION_LOG.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "dataset": ss.ds.name, "model": ss.spec.name, **entry}
    with DECISION_LOG.open("a") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")


def unmapped_count(plan) -> int:
    """Distinct values the model gave no category for (they are set to the unknown label with confidence 0)."""
    return sum(1 for v, c in plan.mapping.items() if c == plan.unknown_label and not plan.confidence.get(v))


def data_format(ds) -> str:
    """Which screening pick applies: JSON data, or tables and text."""
    return "json" if ds.kind == "json" else "tabular"


def selected_models() -> dict:
    try:
        return json.loads(SELECTED.read_text())
    except (OSError, ValueError):
        return {}


def decide(issue, decision: str, action: Action | None = None, reason: str = "") -> None:
    rec = ss.recs.get(issue.id)
    if decision == "rejected":
        action = None
    else:
        action = action or (rec.action if rec else None)
    ss.decisions[issue.id] = {"decision": decision, "action": action}
    ss.editing.discard(issue.id)
    suggested = rec.action if rec else None
    detail = {"modified": action_diff(suggested, action),
              "accepted": f"accepted suggested {action.op}" if action else "",
              "rejected": f"rejected suggested {suggested.op}" if suggested else ""}[decision]
    ss.feedback.add(decision, issue.field, issue.issue_type, reason, detail)
    for f, exs in from_decisions(ss.ds, [issue], {issue.id: ss.decisions[issue.id]}, ss.recs).by_field.items():
        for e in exs:
            ss.examples.add(e)
    log_event({"issue_id": issue.id, "field": issue.field, "issue_type": issue.issue_type,
               "n_cells": len(issue.cells), "confidence": issue.confidence, "decision": decision,
               "reason": reason or None, "recommended": suggested.__dict__ if suggested else None,
               "final": action.__dict__ if action else None, "feedback_items_used": ss.get("recs_feedback_n", 0)})


def refresh_recommendations(pending: list) -> None:
    """Suggest fixes again for the issues not yet reviewed, now with the analyst's feedback."""
    client = client_for(ss.ds)
    sem = {f.get("field"): f for f in (ss.result.semantic or {}).get("fields", [])}
    for issue in pending:
        r = recommend(ss.ds, issue, client, sem.get(issue.field), knowledge=knowledge_text(),
                      feedback=fb_text(issue.field), examples=examples())
        ss.recs[issue.id] = r
        if r.call:
            ss.calls.append(r.call)
    ss.recs_feedback_n = len(ss.feedback)


def session_cost() -> float | None:
    costs = [c.cost(ss.spec) for c in ss.get("calls", [])]
    return sum(costs) if costs and all(c is not None for c in costs) else None


def show(v) -> str:
    """Make invisible differences visible: quote values with spaces at the ends or double spaces."""
    t = as_text(v)
    if v is None:
        return "(empty)"
    return f'"{t}"' if t != t.strip() or "  " in t or t == "" else t


def as_frame(rows: list[dict]) -> pd.DataFrame:
    markers = ("(flagged, unchanged)", "(removed)")
    return pd.DataFrame([{k: show(v) if k in ("before", "after") and v not in markers else v
                          for k, v in r.items()} for r in rows])


def data_table(d, n_records: int, n_fields: int = 12) -> pd.DataFrame:
    """One row per record; list fields (JSON arrays) show their values joined with ' | '."""
    keep = set(list(d.records)[:n_records])
    fields = list(d.fields)[:n_fields]
    rows: dict[str, dict] = {r: {"record": r} for r in keep}
    for f in fields:
        for (r, _), v in d.values(f):
            if r in keep:
                label = d.labels.get(f, f)
                prev = rows[r].get(label)
                rows[r][label] = as_text(v) if prev is None else f"{prev} | {as_text(v)}"
    return pd.DataFrame([rows[r] for r in d.records if r in keep])


# ---------------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🧹 FM data cleaner")
    st.caption("The model recommends. You decide.")
    upload = st.file_uploader("Upload a dataset", type=["csv", "tsv", "xlsx", "json", "jsonl", "html", "htm", "txt"])
    sample = st.selectbox("…or try a sample", ["—", *SAMPLES, *SPLIT_SAMPLES], index=0 if upload else 1)

    json_opts: dict = {}
    if upload is not None:
        data = upload.getvalue()
        suffix = Path(upload.name).suffix
        if detect_kind(upload.name) == "json":
            json_opts["records_key"] = st.text_input("Where the records are (key)", help="e.g. results for openFDA") or None
            json_opts["id_key"] = st.text_input("Record id field (optional)") or None
        tmp = Path(tempfile.gettempdir()) / f"fmclean_{hashlib.sha1(data).hexdigest()[:12]}{suffix}"
        tmp.write_bytes(data)
        try:
            load_input(f"up:{tmp.name}:{json.dumps(json_opts)}", tmp, json_opts, Path(upload.name).stem)
        except Exception as e:
            st.error(f"Couldn't read this file: {e}")
    elif sample in SPLIT_SAMPLES and ss.get("src_key") != f"sample:{sample}":
        name, split = SPLIT_SAMPLES[sample]
        ss.src_key, ss.ds, ss.history, ss.calls = f"sample:{sample}", load_split(name, split), [], []
        ss.pop("broken", None)
        ss.knowledge_text = ""
        ss.feedback, ss.examples = Feedback(), Examples()
        reset_review()
    elif sample != "—" and sample in SAMPLES:
        path, opts, kfile = SAMPLES[sample]
        load_input(f"sample:{sample}", path, opts, path.stem, kfile)

    if "ds" in ss:
        with st.expander("Knowledge for the model", expanded=False):
            st.caption("Documentation of this data: what each field means, codes, units, valid values "
                       "(a data dictionary or the survey questions). Given to the model in every step. "
                       "Describe the data; don't list the errors you want it to find.")
            kup = st.file_uploader("Add a documentation file", type=["md", "txt"], key="kup")
            if kup is not None and ss.get("kup_name") != kup.name:
                ss.kup_name = kup.name
                ss.knowledge_text = (ss.get("knowledge_text", "") + "\n\n" + kup.getvalue().decode("utf-8", "replace")).strip()
            st.text_area("Knowledge", key="knowledge_text", height=220, label_visibility="collapsed",
                         placeholder="e.g. age is in years; state is a two-letter US code; 801 means years")

    fmt = data_format(ss.ds) if "ds" in ss else "tabular"
    picked = selected_models().get(fmt, {})
    with st.expander("Advanced settings"):
        options = models()
        names = [m.name for m in options]
        # the default model if its key is set, else the screening's pick for this format, else the offline demo
        # (a local model is slow; choose it on purpose)
        first = next((m for m in (DEFAULT_MODEL, picked.get("model")) if m in names), FAKE.name)
        choice = st.selectbox("Foundation model", names, index=names.index(first), key=f"model-{fmt}",
                              help="Default: the best cleaner in the final evaluation for its cost. Change it for a "
                                   "reason, e.g. a cheaper or faster model, or a local one so data never leaves your "
                                   "computer.")
        st.caption(f"Default: {DEFAULT_MODEL}, level with the best model in the final evaluation at a quarter of "
                   "its cost" + ("" if DEFAULT_MODEL in names else " (not available: no API key)") + ". "
                   + ("The online version offers this model only." if PUBLIC
                      else "Cheaper and faster, slightly lower: claude-haiku-5-5."))
        spec = options[names.index(choice)]
        if ss.get("spec") is None or ss.spec.name != spec.name:
            ss.spec = spec
            reset_review()
        if spec.provider == "fake":
            st.caption("Offline demo: rule-based stand-in for the FM, for trying the interface without an API key.")
        st.checkbox("Learn from my decisions (few-shot examples)", value=True, key="use_examples",
                    help="Values you accepted, changed or rejected in this session are shown to the model as "
                         "labelled examples of their field when it checks the data again or updates suggestions "
                         "(after Narayan et al.). Not carried to other datasets.")

    if "ds" in ss:
        ds = ss.ds
        st.divider()
        st.markdown(f"**{ds.name}** · {ds.kind}")
        st.caption(f"{len(ds.records):,} records · {len(ds.fields)} fields")
        stage = "Review" if "result" in ss else "Ready"
        st.caption(f"Stage: {stage}")
        cost = session_cost()
        n_calls = len(ss.get("calls", []))
        st.caption(f"Session: {n_calls} model calls" + (f" · ${cost:.4f}" if cost is not None else ""))

if "ds" not in ss and "broken" in ss:
    b = ss.broken
    st.subheader(b["name"])
    st.error(f"This file is not valid JSON ({b['error']}), so it can't be loaded as it is.")
    st.caption("The model can repair the file's STRUCTURE (quotes, commas, brackets, literals) from one worked "
               "example (after Mondal et al.). Python checks that the repaired file parses and that every word "
               "and number is unchanged; you see every change before the file is used.")
    if st.button("Repair the structure", type="primary"):
        with st.spinner("Repairing…"):
            b["result"] = repair(Path(b["path"]).read_text(encoding="utf-8", errors="replace"), client_for(None),
                                 jsonl=b["jsonl"])
        ss.calls = ss.get("calls", []) + b["result"].calls
        st.rerun()
    r = b.get("result")
    if r is not None:
        if r.parsed:
            st.success(f"The repaired file parses ({len(r.steps)} model call(s)).")
        else:
            st.warning("The repaired file still doesn't parse: "
                       + "; ".join(f"line {p.line}: {p.message}" for p in r.remaining[:5]))
        if r.content_preserved:
            st.caption("Content check: every word and number of the original is kept, and nothing was added.")
        else:
            st.warning("The repair changed content, not only structure. "
                       f"Removed: {', '.join(r.content_removed[:15]) or 'nothing'}. "
                       f"Added: {', '.join(r.content_added[:15]) or 'nothing'}.")
        for step in r.steps:
            st.caption(f"Lines {step['lines']}: " + "; ".join(step["changes"]))
        st.code(r.diff() or "(no change)", language="diff")
        if r.parsed and st.button("Use the repaired file", disabled=not r.parsed):
            fixed = Path(tempfile.gettempdir()) / f"fmclean_repaired_{Path(b['path']).name}"
            fixed.write_text(r.repaired, encoding="utf-8")
            ss.setdefault("repaired_files", {})[b["src_key"]] = fixed
            ss.pop("broken")
            ss.pop("src_key", None)
            load_input(b["src_key"], fixed, b["opts"], b["name"], b["knowledge_file"])
            log_event({"decision": "json_repaired", "steps": len(r.steps), "content_preserved": r.content_preserved})
            st.rerun()
    st.stop()

if "ds" not in ss:
    st.info("Upload a dataset or pick a sample in the sidebar to start.")
    st.stop()

ds = ss.ds

# ---------------------------------------------------------------------------------- detection
if "result" not in ss:
    st.subheader(ds.name)
    st.dataframe(data_table(ds, 200), width="stretch", height=320, hide_index=True)
    if st.button("Find issues", type="primary") or ss.pop("auto_analyse", False):
        client = make_client(ss.spec)
        if ss.spec.provider == "fake":
            client.dataset = ds
        started = time.time()  # the analysis time is logged, so the case study can report it
        with st.status("Analysing…", expanded=True) as status:
            st.write("Profiling fields and understanding what they mean…")
            bar = st.progress(0.0)
            knowledge = knowledge_text()
            res = detect(ds, client, knowledge=knowledge, feedback=fb_text(), examples=examples(),
                         progress=lambda i, n, f: bar.progress((i + 1) / n, text=f"Checking {ds.labels.get(f, f)[:60]}"))
            ss.calls += res.calls
            st.write(f"Verifying {len(res.issues)} candidate issues against all {len(ds.records):,} records…")
            sem = {f.get("field"): f for f in (res.semantic or {}).get("fields", [])}
            recs = {}
            for i, issue in enumerate(res.verified):
                bar.progress((i + 1) / max(len(res.verified), 1), text=f"Recommending a fix for issue {i + 1}")
                recs[issue.id] = recommend(ds, issue, client, sem.get(issue.field), knowledge=knowledge,
                                           feedback=fb_text(issue.field), examples=examples())
                if recs[issue.id].call:
                    ss.calls.append(recs[issue.id].call)
            errors = [c.error for c in res.calls if c.error]
            if errors:
                st.warning(f"{len(errors)} model call(s) failed: {errors[0][:200]}")
            status.update(label="Done", state="complete", expanded=False)
        log_event({"decision": "analysed", "seconds": round(time.time() - started, 1),
                   "issues": len(res.verified), "model_calls": len(res.calls) + sum(1 for r in recs.values() if r.call)})
        ss.result, ss.recs, ss.decisions, ss.why, ss.editing = res, recs, {}, {}, set()
        ss.result_knowledge = knowledge
        ss.recs_feedback_n = ss.result_feedback_n = len(ss.feedback)
        st.rerun()
    st.stop()

res = ss.result
issues = sorted(res.verified, key=lambda i: (-len(i.cells), i.id))
if (ss.get("knowledge_text") or None) != ss.get("result_knowledge"):
    kc1, kc2 = st.columns([4, 1])
    kc1.info("The knowledge text changed since this analysis. Analyse again to use it (this clears the review).")
    if kc2.button("Analyse again"):
        reset_review(); st.rerun()
reviewed = sum(1 for i in issues if i.id in ss.decisions)
since_analysis = [e for e in ss.feedback.entries[ss.get("result_feedback_n", 0):] if e.kind != "accepted"]
if since_analysis:
    rc1, rc2 = st.columns([4, 1])
    unapplied = sum(1 for i in issues if i.id in ss.decisions and i.id not in ss.get("applied", set()))
    rc1.caption(f"{len(since_analysis)} comment(s), correction(s) or rejection(s) since this analysis. Analyse again "
                "so the field profile and issue detection use them too. Your feedback and applied changes are kept"
                + (f"; your {unapplied} decision(s) not yet applied are cleared (apply them first to keep them)."
                   if unapplied else "."))
    if rc2.button("Analyse again with my feedback", key="reanalyse"):
        log_event({"decision": "reanalysed", "feedback_items": len(ss.feedback),
                   "new_feedback_items": len(since_analysis)})
        reset_review()
        ss.auto_analyse = True
        st.rerun()

# ---------------------------------------------------------------------------------- summary
c1, c2, c3, c4 = st.columns(4)
c1.metric("Issues found", len(issues))
c2.metric("Values affected", f"{len({c for i in issues for c in i.cells}):,}")
c3.metric("Dropped by verification", len(res.dropped), help="Model-reported issues whose evidence didn't check out")
c4.metric("Reviewed", f"{reviewed} / {len(issues)}")
auth = getattr(res, "authority", None) or {}
if auth.get("accepted"):
    a = auth["accepted"]
    st.info(f"Several sources report on the same {a['entity_field']}. Fixes from other records trust the "
            f"model's {auth['summary']}. Checked against the data: their values agree with the other sources in "
            f"{a['agreement']:.0%} of cases, an ordinary source in {a['baseline']:.0%}. "
            + " ".join(f"{r['sources']}: {r['reason']}" for r in a["rules"]))

pending = [i for i in issues if i.id not in ss.decisions]
new_feedback = len(ss.feedback) - ss.get("recs_feedback_n", 0)
if new_feedback > 0 and pending:
    fc1, fc2 = st.columns([4, 1])
    fc1.info(f"You've given {new_feedback} new piece(s) of feedback. Update the {len(pending)} suggestion(s) "
             "you haven't reviewed yet so they take it into account.")
    if fc2.button("Update suggestions"):
        with st.spinner("Updating suggestions with your feedback…"):
            refresh_recommendations(pending)
        st.rerun()

tab_review, tab_groups, tab_formats, tab_feedback, tab_profile, tab_dropped, tab_data = st.tabs(
    ["Review", "Group categories", "Standardise formats", "Feedback", "What the model understood", "Dropped", "Data"])

# ---------------------------------------------------------------------------------- review
with tab_review:
    if not issues:
        st.success("No verified issues found.")
    for issue in issues:
        rec = ss.recs.get(issue.id)
        dec = ss.decisions.get(issue.id)
        label = ds.labels.get(issue.field, issue.field) if issue.field else "whole records"
        with st.container(border=True):
            head, right = st.columns([5, 2])
            badge = issue.issue_type.replace("_", " ")
            head.markdown(f"**{label[:80]}** &nbsp; :violet-background[{badge}]")
            if dec:
                icon, color = STATUS_STYLE[dec["decision"]]
                right.markdown(f":{color}[{icon} {dec['decision'].capitalize()}]")
            else:
                right.caption(f"{len(issue.cells)} values · confidence {issue.confidence:.0%}")
            st.write(issue.explanation)
            st.caption(f"Selected by: {describe(issue.selector)}" + ("  ·  ⚠️ affects most of this field" if issue.broad else ""))

            if rec and rec.action:
                action = dec["action"] if dec and dec.get("action") else rec.action
                st.markdown(f"**Recommended:** `{action.op}` — {rec.explanation}")
                if rec.risk:
                    st.caption(f"Risk: {rec.risk}")
                rows = preview(ds, issue.cells, action, limit=8)
                st.dataframe(as_frame(rows)[["id", "before", "after"]], width="stretch", hide_index=True)
                if len(issue.cells) > 8:
                    st.caption(f"…and {len(issue.cells) - 8} more")
            else:
                st.warning(f"No usable recommendation{': ' + rec.error if rec and rec.error else ''}. "
                           "You can still choose an action with Modify.")

            disabled = issue.id in ss.get("applied", set())
            note = st.text_input("Comment, question or reason", key=f"note-{issue.id}", label_visibility="collapsed",
                                 placeholder="Optional: ask a question, or say why (used for later suggestions)")
            b1 = b2 = b3 = b4 = st.container(horizontal=True)
            if b1.button("Accept", key=f"acc-{issue.id}", disabled=disabled or not (rec and rec.action)):
                decide(issue, "accepted", reason=note); st.rerun()
            if b2.button("Modify", key=f"mod-{issue.id}", disabled=disabled):
                ss.editing.add(issue.id); st.rerun()
            if b3.button("Reject", key=f"rej-{issue.id}", disabled=disabled):
                decide(issue, "rejected", reason=note); st.rerun()
            if b4.button("Ask" if note.strip() else "Why?", key=f"why-{issue.id}"):
                question = note.strip() or "Why is this recommended?"
                if note.strip():
                    ss.feedback.add("question" if question.endswith("?") else "comment", issue.field,
                                    issue.issue_type, question)
                r = explain(issue, rec, client_for(ds), question, knowledge_text(), fb_text(issue.field)) if rec else None
                if r:
                    ss.calls.append(r)
                answer = (r.data or {}).get("answer") if r and r.data else "No explanation available."
                ss.why.setdefault(issue.id, []).append((question, answer))
                log_event({"issue_id": issue.id, "field": issue.field, "decision": "asked", "question": question})
            for q, a in ss.why.get(issue.id, []):
                st.info(f"**{q}**\n\n{a}")

            if issue.id in ss.editing:
                base = (dec or {}).get("action") or (rec.action if rec and rec.action else Action("flag_only"))
                with st.form(f"edit-{issue.id}"):
                    op = st.selectbox("Operation", ACTION_OPS, index=ACTION_OPS.index(base.op), key=f"op-{issue.id}")
                    st.caption("map_values uses the table; regex_replace uses pattern and replacement; "
                               "change_case uses case.")
                    distinct = sorted({as_text(ds.cells.get(c)) for c in issue.cells if c[1] != "*"})[:100]
                    known = {m["from"]: m["to"] for m in base.mapping}
                    table = st.data_editor(pd.DataFrame({"from": distinct, "to": [known.get(v, v) for v in distinct]}),
                                           key=f"map-{issue.id}", hide_index=True, width="stretch",
                                           disabled=["from"])
                    p1, p2, p3 = st.columns(3)
                    pattern = p1.text_input("Pattern", base.pattern or "", key=f"pat-{issue.id}")
                    repl = p2.text_input("Replacement", base.replacement or "", key=f"rep-{issue.id}")
                    cases = ["(none)", "lower", "upper", "title"]
                    case = p3.selectbox("Case", cases, index=cases.index(base.case or "(none)"), key=f"case-{issue.id}")
                    case = None if case == "(none)" else case
                    if st.form_submit_button("Save and approve", type="primary"):
                        mapping = [{"from": r["from"], "to": (None if r["to"] in ("", None) else r["to"])}
                                   for r in table.to_dict("records") if r["to"] != r["from"]]
                        decide(issue, "modified", Action(op, mapping=mapping, pattern=pattern or None,
                                                         replacement=repl or None, case=case or None),
                               reason=ss.get(f"note-{issue.id}", ""))
                        st.rerun()

    st.divider()
    approved = [i for i in issues if ss.decisions.get(i.id, {}).get("decision") in ("accepted", "modified")
                and i.id not in ss.get("applied", set())]
    a1 = a2 = st.container(horizontal=True)
    a3 = st
    if a1.button(f"Apply {len(approved)} approved change(s)", type="primary", disabled=not approved):
        new, log = apply(ds, [(i.id, i.cells, ss.decisions[i.id]["action"]) for i in approved])
        ss.history.append(ds)
        ss.ds = new
        ss.applied = ss.get("applied", set()) | {i.id for i in approved}
        ss.changes = ss.get("changes", []) + log.entries
        log_event({"decision": "applied", "n_issues": len(approved), "n_cells": len(log.entries)})
        st.rerun()
    if a2.button("Undo last apply", disabled=not ss.history):
        ss.ds = ss.history.pop()
        reset_review()
        st.rerun()
    if ss.get("changes"):
        a3.caption(f"{len(ss.changes)} change(s) applied. Undo restores the data before the last apply "
                   "(and clears this review).")
        suffix = ".json" if ds.kind == "json" else ".csv"
        out = export(ss.ds, Path(tempfile.gettempdir()) / f"{ds.name}_cleaned{suffix}")
        st.download_button("Download cleaned data", out.read_bytes(), file_name=out.name)
        st.download_button("Download change log", json.dumps(ss.changes, indent=1, default=str),
                           file_name=f"{ds.name}_changes.json")
        if st.button("Check the cleaned data again"):
            reset_review(); st.rerun()

# ---------------------------------------------------------------------------------- group categories
with tab_groups:
    st.caption("Group values that mean the same thing (abbreviations, synonyms, misspellings) into meaningful "
               "categories using the model's general knowledge. You review the categories and every mapping "
               "before anything is written.")
    cands = candidate_fields(ss.ds)
    plans = ss.setdefault("std", {})
    applied_std = ss.setdefault("std_applied", {})
    if not cands:
        st.info("No category-like text fields found in this data.")
    else:
        # one row per field that could be grouped, so the analyst sees what is done and what is left
        summary = []
        for c in cands:
            e, a = plans.get(c["field"]), applied_std.get(c["field"])
            p_ = e["plan"] if e else None
            n_unmapped = unmapped_count(p_) if e and e["mapped"] else None
            if a:
                status = f"Applied at {a['time']} ({a['short']})"
            elif e and e["mapped"]:
                status = "Mapped, not applied yet"
            elif e and not p_.applicable:
                status = "Model: not a category field"
            elif e:
                status = "Categories proposed, not mapped yet"
            else:
                status = "Not asked yet"
            summary.append({"field": c["label"][:60], "distinct values": c["n_distinct"],
                            "categories": str(len(p_.categories)) if p_ else "–",
                            "not mapped": "–" if n_unmapped is None else str(n_unmapped), "status": status})
        n_prop = sum(1 for c in cands if c["field"] in plans)
        st.markdown(f"**{len(cands)} field(s) could be grouped: {n_prop} proposed, {len(applied_std)} applied.**")
        st.dataframe(pd.DataFrame(summary), width="stretch", hide_index=True)
        options = {f"{c['label'][:70]}  ·  {c['n_distinct']} distinct values": c["field"] for c in cands}
        f = options[st.selectbox("Field", list(options), key="std-field")]
        if st.button("Propose categories", key=f"prop-{f}"):
            sem = {x.get("field"): x for x in (res.semantic or {}).get("fields", [])}
            with st.spinner("Asking the model for a category list…"):
                plan = propose(ss.ds, f, client_for(ss.ds), sem.get(f), knowledge_text(), fb_text(f))
            ss.calls += plan.calls
            plans[f] = {"plan": plan, "proposed": [c["name"] for c in plan.categories], "mapped": {}}
            st.rerun()
        entry = plans.get(f)
        if entry:
            plan = entry["plan"]
            if not plan.applicable:
                st.warning(f"The model doesn't see this as a category field: {plan.reason or 'no reason given'}. "
                           "You can still edit the list below and map.")
            elif plan.reason:
                st.caption(f"Model: {plan.reason}")
            for prob in plan.problems:
                st.warning(prob)
            st.markdown("**1. Categories** (edit, add or delete rows)")
            cat_df = st.data_editor(pd.DataFrame(plan.categories or [{"name": "", "description": ""}],
                                                 columns=["name", "description"]),
                                    num_rows="dynamic", key=f"cats-{f}", width="stretch", hide_index=True)
            unk = st.text_input("Label for values that can't be determined", plan.unknown_label, key=f"unk-{f}")
            if plan.attributes:
                st.caption("Extra columns the model will also fill: "
                           + "; ".join(f"{a['name']} ({a['description']})" for a in plan.attributes))
            if st.button("Map all values to these categories", type="primary", key=f"map-{f}"):
                cats = [{"name": str(r["name"]).strip(), "description": str(r.get("description") or "")}
                        for r in cat_df.to_dict("records") if str(r.get("name") or "").strip()]
                names = [c["name"] for c in cats]
                added = [n for n in names if n not in entry["proposed"]]
                removed = [n for n in entry["proposed"] if n not in names]
                if added or removed:
                    ss.feedback.add("categories", f, "", "", f"edited the category list: added {added[:10]}, "
                                                            f"removed {removed[:10]}")
                plan.categories, plan.unknown_label = cats, unk.strip() or "Unknown"
                plan.mapping, plan.attr_values, plan.confidence, plan.problems = {}, {}, {}, []
                n_before = len(plan.calls)
                bar = st.progress(0.0)
                map_all(ss.ds, plan, client_for(ss.ds), knowledge_text(), fb_text(f),
                        progress=lambda b, n: bar.progress((b + 1) / n, text=f"Mapping values: batch {b + 1} of {n}"))
                ss.calls += plan.calls[n_before:]
                entry["mapped"] = dict(plan.mapping)
                st.rerun()

            done = applied_std.get(f)
            if done:
                st.success(f"✅ Grouping applied at {done['time']}: {done['n_records']:,} records grouped into "
                           f"{done['n_categories']} categories, written to {done['where']}. "
                           "See the Data tab; Undo last apply takes it back.")
                if done.get("preview"):
                    st.dataframe(pd.DataFrame(done["preview"]), width="stretch", hide_index=True)
            if entry["mapped"] and unmapped_count(plan):
                st.error(f"{unmapped_count(plan)} of {len(plan.mapping)} distinct values could not be mapped by the "
                         f"model and are set to '{plan.unknown_label}'. Map just these again (your category list "
                         "and the other mappings are kept), or check them in the table below.")
                if st.button(f"Map the {unmapped_count(plan)} unmapped values again", key=f"remap-{f}"):
                    todo = [v for v, c in plan.mapping.items()
                            if c == plan.unknown_label and not plan.confidence.get(v)]
                    n_before = len(plan.calls)
                    bar = st.progress(0.0)
                    map_all(ss.ds, plan, client_for(ss.ds), knowledge_text(), fb_text(f), only=todo,
                            progress=lambda b, n: bar.progress((b + 1) / n,
                                                               text=f"Mapping unmapped values: batch {b + 1} of {n}"))
                    ss.calls += plan.calls[n_before:]
                    entry["mapped"] = dict(plan.mapping)
                    log_event({"field": f, "decision": "remapped", "n_values": len(todo),
                               "still_unmapped": unmapped_count(plan)})
                    st.rerun()
            if entry["mapped"]:
                groups = plan.groups(ss.ds)
                st.markdown("**2. Result by category**")
                st.dataframe(pd.DataFrame([{"category": c, "distinct values": len(items),
                                            "records": sum(n for _, n in items),
                                            "examples": ", ".join(show(v) for v, _ in items[:6])}
                                           for c, items in sorted(groups.items(), key=lambda x: -sum(n for _, n in x[1]))]),
                             width="stretch", hide_index=True)
                st.markdown("**3. Check the mappings** (change any category; low confidence first)")
                low_only = st.checkbox("Show only low-confidence mappings (below 0.7)", key=f"low-{f}")
                rows = [{"value": show(v), "_raw": v, "records": n, "category": c,
                         "confidence": round(plan.confidence.get(v, 0.0), 2)}
                        for c, items in groups.items() for v, n in items]
                rows.sort(key=lambda r: (r["confidence"], -r["records"]))
                if low_only:
                    rows = [r for r in rows if r["confidence"] < 0.7]
                edited = st.data_editor(
                    pd.DataFrame(rows, columns=["value", "_raw", "records", "category", "confidence"]),
                    key=f"maptable-{f}", width="stretch", hide_index=True, height=360,
                    disabled=["value", "records", "confidence"],
                    column_config={"_raw": None, "category": st.column_config.SelectboxColumn(
                        "category", options=plan.category_names(), required=True)})
                mode = st.radio("Write the result to", ["A new column (keep the original values)",
                                                        "The original column (replace values)"],
                                key=f"mode-{f}", horizontal=True)
                sig = hash((mode, tuple(sorted((r["_raw"], r["category"]) for r in edited.to_dict("records"))),
                            tuple(sorted(plan.mapping.items()))))
                same = bool(done) and done.get("sig") == sig
                if st.button("Applied ✓ (change a mapping or the target to apply again)" if same else "Apply grouping",
                             type="primary", key=f"apply-{f}", disabled=same):
                    changed = []
                    for r in edited.to_dict("records"):
                        if plan.mapping.get(r["_raw"]) != r["category"]:
                            changed.append(f"'{r['_raw']}' -> '{r['category']}' "
                                           f"(model said '{entry['mapped'].get(r['_raw'])}')")
                            plan.mapping[r["_raw"]] = r["category"]
                    if changed:
                        ss.feedback.add("modified", f, "category_mapping", "",
                                        "corrected category mappings: " + "; ".join(changed[:15]))
                    replace = mode.startswith("The original")
                    new, log = apply_plan(ss.ds, plan, "replace" if replace else "new_column")
                    n_records = len(log) if replace else (log[-1].get("n_values", 0) if log else 0)
                    top = Counter(v for _, v in ss.ds.values(f) if as_text(v).strip()).most_common()
                    preview = [{"original": show(v), "category": plan.mapping.get(as_text(v), plan.unknown_label),
                                "records": n} for v, n in top if plan.mapping.get(as_text(v)) != as_text(v)][:8]
                    applied_std[f] = {"time": time.strftime("%H:%M"), "n_records": n_records,
                                      "n_categories": len(set(plan.mapping.values())), "sig": sig,
                                      "where": "the original column" if replace
                                      else f"a new column '{ss.ds.labels.get(f, f)} (standardized)'",
                                      "short": "original column" if replace else "new column", "preview": preview}
                    ss.history.append(ss.ds)
                    ss.ds = new
                    ss.changes = ss.get("changes", []) + log
                    log_event({"field": f, "decision": "standardized", "n_categories": len(plan.categories),
                               "n_distinct_values": len(plan.mapping), "n_corrected_by_analyst": len(changed),
                               "mode": mode, "categories": plan.category_names()})
                    st.rerun()

# ---------------------------------------------------------------------------------- standardise formats
with tab_formats:
    st.caption("Rewrite dates, times, phone numbers, e-mail addresses, web addresses, numbers and yes/no answers "
               "into one format with type-specific standardisers (after CleanAgent). The model only chooses the "
               "standardiser and target format per field; Python rewrites every value, and values it can't read "
               "are left unchanged and listed. Nothing changes until you apply a field.")
    if st.button("Suggest standardisers", key="fmt-suggest"):
        with st.spinner("Asking the model which fields have a standard format…"):
            out = suggest_formats(ss.ds, client_for(ss.ds), (res.semantic or {}).get("fields"), knowledge_text(),
                                  fb_text())
        if out.call:
            ss.calls.append(out.call)
            if out.call.error:
                st.warning(f"The model call failed: {out.call.error[:200]}")
        ss.formats = {"plans": {p.field: p for p in out.plans}, "skipped": out.skipped}
        st.rerun()
    fmt_state = ss.get("formats")
    if fmt_state:
        if not fmt_state["plans"]:
            st.info("The model found no field that a standardiser fits.")
        for f, plan in list(fmt_state["plans"].items()):
            label = ss.ds.labels.get(f, f)
            with st.container(border=True):
                st.markdown(f"**{label[:80]}** &nbsp; :blue-background[{plan.describe()}]")
                if plan.reason:
                    st.caption(f"Model: {plan.reason}")
                with st.expander("Change the standardiser"):
                    kinds = list(STANDARDIZERS)
                    kind = st.selectbox("Standardiser", kinds, index=kinds.index(plan.standardizer), key=f"fk-{f}")
                    targets = STANDARDIZERS[kind]["targets"]
                    target = st.selectbox("Target format", targets,
                                          index=targets.index(plan.target) if plan.target in targets else 0, key=f"ft-{f}")
                    opts = {}
                    if kind == "date":
                        orders = ["MDY", "DMY", "YMD"]
                        opts["date_order"] = st.radio("Numeric dates are written", orders, horizontal=True,
                                                      index=orders.index(plan.options.get("date_order", "MDY")),
                                                      key=f"fo-{f}")
                    if kind == "phone":
                        opts["country_code"] = st.text_input("Country code for numbers written without one",
                                                             plan.options.get("country_code", ""), key=f"fc-{f}")
                    if kind == "number":
                        opts["decimal_mark"] = st.radio("Decimal mark", [".", ","], horizontal=True,
                                                        index=[".", ","].index(plan.options.get("decimal_mark", ".")),
                                                        key=f"fd-{f}")
                    if st.button("Rebuild", key=f"fr-{f}"):
                        new_plan = build_format(ss.ds, f, kind, target, opts, plan.reason)
                        ss.feedback.add("modified", f, "format", "", f"changed the standardiser from "
                                        f"{plan.describe()} to {new_plan.describe()}")
                        fmt_state["plans"][f] = new_plan
                        st.rerun()
                for prob in plan.problems:
                    st.warning(prob)
                m1, m2, m3 = st.columns(3)
                m1.metric("Will change", plan.n_changed)
                m2.metric("Already in format", plan.n_already)
                m3.metric("Can't read (unchanged)", sum(n for _, n in plan.unreadable))
                if plan.ambiguous:
                    st.caption(f"{plan.ambiguous} numeric date(s) would read differently in the other day/month "
                               "order: check the order above.")
                if plan.n_changed:
                    st.dataframe(pd.DataFrame(plan.examples(ss.ds, 10)), width="stretch", hide_index=True)
                if plan.unreadable:
                    st.caption("Left unchanged: " + ", ".join(f"{show(v)} ({n})" for v, n in plan.unreadable[:12]))
                c_apply, c_skip = st.columns(2)
                if c_apply.button(f"Apply to {plan.n_changed} value(s)", key=f"fa-{f}", type="primary",
                                  disabled=not plan.n_changed):
                    new, log = apply(ss.ds, [(f"format:{f}", plan.cells(), plan.action())])
                    ss.history.append(ss.ds)
                    ss.ds = new
                    ss.changes = ss.get("changes", []) + log.entries
                    ss.feedback.add("accepted", f, "format", "", f"applied the {plan.describe()} standardiser")
                    log_event({"field": f, "decision": "format_standardized", "standardizer": plan.standardizer,
                               "target": plan.target, "options": plan.options, "n_changed": plan.n_changed,
                               "n_unreadable": sum(n for _, n in plan.unreadable)})
                    fmt_state["plans"].pop(f)
                    st.rerun()
                if c_skip.button("Skip", key=f"fs-{f}"):
                    ss.feedback.add("rejected", f, "format", "", f"rejected the {plan.describe()} standardiser")
                    log_event({"field": f, "decision": "format_rejected", "standardizer": plan.standardizer})
                    fmt_state["plans"].pop(f)
                    st.rerun()
        if fmt_state["skipped"]:
            with st.expander(f"Fields without a standardiser ({len(fmt_state['skipped'])})"):
                st.dataframe(pd.DataFrame([{"field": ss.ds.labels.get(x["field"], x["field"])[:60],
                                            "why": x["reason"]} for x in fmt_state["skipped"]]),
                             width="stretch", hide_index=True)

# ---------------------------------------------------------------------------------- feedback
with tab_feedback:
    st.caption("Everything you decide, change, ask or say in this session is given to the model with its next "
               "suggestions (detection, recommendations, categories). It is not carried to other datasets.")
    with st.form("general-comment", clear_on_submit=True):
        fields = ["(whole dataset)", *[ss.ds.labels.get(x, x)[:70] for x in ss.ds.fields]]
        which = st.selectbox("About", fields)
        text = st.text_area("Tell the model something", placeholder="e.g. Keep mixed breeds as their own category; "
                                                                    "'Lab' means Labrador Retriever")
        if st.form_submit_button("Add") and text.strip():
            fid = "" if which == fields[0] else list(ss.ds.fields)[fields.index(which) - 1]
            ss.feedback.add("comment", fid, "", text)
            log_event({"field": fid, "decision": "comment", "text": text})
            st.rerun()
    if len(ss.feedback):
        st.dataframe(pd.DataFrame([{"time": e.time, "kind": e.kind, "field": ss.ds.labels.get(e.field, e.field)[:40],
                                    "your words": e.text, "detail": e.detail} for e in reversed(ss.feedback.entries)]),
                     width="stretch", hide_index=True)
        with st.expander("What the model receives"):
            st.code(ss.feedback.summarize() or "", language=None)
    else:
        st.write("No feedback yet.")

# ---------------------------------------------------------------------------------- other tabs
with tab_profile:
    sem = res.semantic or {}
    st.write(sem.get("dataset_description", "No semantic profile."))
    if sem.get("fields"):
        st.dataframe(pd.DataFrame([{"field": ds.labels.get(f["field"], f["field"])[:60], "meaning": f["meaning"],
                                    "type": f["semantic_type"], "expected format": f["expected_format"],
                                    "allowed values": ", ".join(f["allowed_values"][:10]),
                                    "may be empty": f["can_be_empty"]} for f in sem["fields"]]),
                     width="stretch", hide_index=True)
    for r in sem.get("relationships", []):
        st.caption(f"Relationship: {', '.join(r['fields'])} — {r['description']}")

with tab_dropped:
    st.caption("Issues the model reported that failed verification. They are not shown for review.")
    if res.dropped:
        st.dataframe(pd.DataFrame([{"field": i.field, "type": i.issue_type, "reason": i.drop_reason,
                                    "selector": describe(i.selector), "evidence": ", ".join(i.evidence_ids[:3])}
                                   for i in res.dropped]), width="stretch", hide_index=True)
    else:
        st.write("None.")

with tab_data:
    cur = ss.ds
    st.dataframe(data_table(cur, 500), width="stretch", height=420, hide_index=True)
