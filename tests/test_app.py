"""The app, run without a browser and with the demo model: find issues, accept, reject, apply, undo."""
import json

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def at(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")  # force the offline demo model to be the only choice
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("FMCLEAN_DECISION_LOG", str(tmp_path / "decisions.jsonl"))
    at = AppTest.from_file("../app.py", default_timeout=120)
    at.run()
    return at


def _button(at, label_start):
    return next(b for b in at.button if b.label.startswith(label_start))


def test_review_flow(at, tmp_path):
    assert not at.exception
    assert at.session_state["ds"].name == "debug_dirty"  # default sample loads

    _button(at, "Find issues").click().run()
    assert not at.exception
    issues = at.session_state["result"].verified
    assert issues and at.metric[0].value == str(len(issues))

    at.button(key=[b.key for b in at.button if b.key and b.key.startswith("acc-")][0]).click().run()
    at.button(key=[b.key for b in at.button if b.key and b.key.startswith("rej-")][1]).click().run()
    decisions = at.session_state["decisions"]
    assert sorted(d["decision"] for d in decisions.values()) == ["accepted", "rejected"]

    before = dict(at.session_state["ds"].cells)
    _button(at, "Apply 1").click().run()
    assert not at.exception
    assert at.session_state["changes"]  # every applied cell is in the change log (flags included)
    _button(at, "Undo").click().run()
    assert at.session_state["ds"].cells == before

    log = [json.loads(line) for line in (tmp_path / "decisions.jsonl").read_text().splitlines()]
    assert [e["decision"] for e in log] == ["analysed", "accepted", "rejected", "applied"]
    assert log[0]["seconds"] >= 0 and log[0]["issues"] == len(issues)
    assert log[2]["final"] is None and log[2]["recommended"] is not None


def test_sample_knowledge_and_model_default(at):
    assert "visit_id" in at.session_state["knowledge_text"]  # debug sample pre-fills its data dictionary
    assert at.session_state["spec"].provider == "fake"  # no API keys -> offline demo model


def test_grouping_and_feedback(at):
    _button(at, "Find issues").click().run()
    assert not at.exception
    assert at.selectbox(key="std-field").options  # category-like fields were found
    prop = next(b for b in at.button if b.key and b.key.startswith("prop-"))
    fid = prop.key[len("prop-"):]
    prop.click().run()
    at.button(key=f"map-{fid}").click().run()
    assert not at.exception
    at.button(key=f"apply-{fid}").click().run()
    assert not at.exception
    assert f"{fid}_standardized" in at.session_state["ds"].fields

    next(t for t in at.text_area if t.label == "Tell the model something").input("Treat 'Doog' as Dog")  # form values are sent with the submit click
    at.button[[b.label for b in at.button].index("Add")].click().run()
    assert any(e.kind == "comment" for e in at.session_state["feedback"].entries)


def test_broken_json_repair_then_standardise_formats(at):
    at.selectbox[0].set_value("Contacts (broken JSON)").run()
    assert not at.exception and "broken" in at.session_state and "ds" not in at.session_state
    _button(at, "Repair the structure").click().run()
    assert at.session_state["broken"]["result"].parsed
    _button(at, "Use the repaired file").click().run()
    assert not at.exception and len(at.session_state["ds"].records) == 8
    at.run()  # the sidebar keeps the repaired file (it does not reload the broken one)
    assert "broken" not in at.session_state and len(at.session_state["ds"].records) == 8

    _button(at, "Find issues").click().run()
    assert not at.exception
    at.button(key="fmt-suggest").click().run()
    plans = at.session_state["formats"]["plans"]
    assert "joined" in plans and plans["joined"].standardizer == "date"
    at.button(key="fa-joined").click().run()
    assert not at.exception
    assert at.session_state["ds"].cells[("1", "joined")] == "2021-03-14"
    assert any(e["op"] == "standardize_format" for e in at.session_state["changes"])


def test_decisions_become_few_shot_examples(at):
    _button(at, "Find issues").click().run()
    acc = [b.key for b in at.button if b.key and b.key.startswith("acc-")]
    at.button(key=acc[0]).click().run()
    assert not at.exception
    rec = at.session_state["recs"][acc[0][len("acc-"):]]
    if rec.action and rec.action.op not in ("flag_only", "drop_records"):
        assert len(at.session_state["examples"]) > 0


def test_comment_then_analyse_again_with_feedback(at, tmp_path):
    _button(at, "Find issues").click().run()
    assert not at.exception and at.session_state["result_feedback_n"] == 0
    assert not any(b.key == "reanalyse" for b in at.button)  # nothing new to use yet
    form_text = next(t for t in at.text_area if t.label == "Tell the model something")
    form_text.input("Weight is always in kilograms")
    next(b for b in at.button if b.label == "Add").click().run()
    assert len(at.session_state["feedback"]) == 1
    at.button(key="reanalyse").click().run()
    assert not at.exception and "result" in at.session_state  # detection ran again by itself
    assert at.session_state["result_feedback_n"] == 1 and len(at.session_state["feedback"]) == 1
    log = [json.loads(line) for line in (tmp_path / "decisions.jsonl").read_text().splitlines()]
    assert [e["decision"] for e in log][-2:] == ["reanalysed", "analysed"]  # the new analysis is timed too



def test_app_offers_only_the_finalists_a_local_model_and_the_demo():
    """The model list is short on purpose: the four finalists (default first) and a local model; the offline demo
    is added by the app. Read from app.py without running it."""
    import ast
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    consts = {t.id: ast.literal_eval(n.value) for n in ast.parse((root / "app.py").read_text()).body
              if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(t, ast.Name) and t.id in ("OFFERED", "DEFAULT_MODEL")}
    known = {m["name"] for m in json.loads((root / "eval" / "models.json").read_text())["models"]}
    assert consts["OFFERED"][0] == consts["DEFAULT_MODEL"]
    assert set(consts["OFFERED"]) <= known
    assert not {"gemini-3.1-pro", "gpt-4o", "claude-sonnet-4-6", "gemini-4-carbon"} & set(consts["OFFERED"])


def test_grouping_summary_and_visible_apply(at):
    """The grouping tab lists the fields that could be grouped; after Apply grouping it says so, and the button
    is disabled until something changes (so it is not applied again by accident)."""
    _button(at, "Find issues").click().run()
    assert "could be grouped: 0 proposed, 0 applied" in " ".join(m.value for m in at.markdown)
    at.button(key=[b.key for b in at.button if b.key and b.key.startswith("prop-")][0]).click().run()
    at.button(key=[b.key for b in at.button if b.key and b.key.startswith("map-")][0]).click().run()
    assert not at.exception
    apply_key = [b.key for b in at.button if b.key and b.key.startswith("apply-")][0]
    at.button(key=apply_key).click().run()
    assert not at.exception
    applied = at.session_state["std_applied"]
    assert len(applied) == 1 and next(iter(applied.values()))["n_records"] > 0
    assert any("Grouping applied at" in s.value for s in at.success)
    assert at.button(key=apply_key).disabled and at.button(key=apply_key).label.startswith("Applied")
    assert "1 proposed, 1 applied" in " ".join(m.value for m in at.markdown)


def test_public_version_offers_only_the_default_model(monkeypatch):
    """With FMCLEAN_PUBLIC=1 (the online version) the app offers the default model and the offline demo only."""
    monkeypatch.setenv("FMCLEAN_PUBLIC", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "placeholder-for-the-test")  # never used: no model call is made
    at = AppTest.from_file("../app.py", default_timeout=120)
    at.run()
    assert not at.exception
    box = next(b for b in at.selectbox if b.label == "Foundation model")
    assert list(box.options) == ["gemini-3.8-flash", "Offline demo (no API)"]
    assert box.value == "gemini-3.8-flash"
