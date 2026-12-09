"""The cleaning evaluation (eval/run_cleaning.py): scoring rules, safety checks and one end-to-end run."""
import sys

import pytest

from eval.run_cleaning import cleaning_scores, clean_one, equivalent, load_eval, main, recall_by_kind, summarize
from fmclean.fm.client import ModelSpec


def test_equivalent_follows_cocoons_exceptions():
    assert equivalent("Birmingham", "birmingham ") and equivalent("7.0", "7") and equivalent("1,250", "1250")
    assert equivalent("N/A", "") and equivalent("empty", "null")
    assert not equivalent("birmingxam", "birmingham") and not equivalent("7", "8") and not equivalent("N/A", "0")


def test_cleaning_scores_count_only_changes_to_the_clean_value():
    before = {("1", "a"): "birmingxam", ("2", "a"): "7.0", ("3", "a"): "N/A", ("4", "a"): "ok", ("5", "a"): "Ok"}
    clean = {("1", "a"): "birmingham", ("2", "a"): "7", ("3", "a"): "", ("4", "a"): "ok", ("5", "a"): "ok"}
    after = {("1", "a"): "birmingham",   # fixed
             ("2", "a"): "7.0",          # left as is
             ("3", "a"): None,           # set empty: correct
             ("4", "a"): "OK",           # changed a correct value: wrong (strict), harmless (lenient)
             ("5", "a"): "Ok"}
    s = cleaning_scores(before, after, clean)
    assert (s["n_wrong"], s["n_changed"], s["n_correct"]) == (4, 3, 2)
    assert s["clean_precision"] == round(2 / 3, 4) and s["clean_recall"] == 0.5
    # lenient: "7.0", "N/A" and "Ok" are not errors; the case-only change of "ok" is not a change
    assert s["lenient_precision"] == 1.0 and s["lenient_recall"] == 1.0 and s["lenient_f1"] == 1.0


def test_offline_cleaning_run_and_summary():
    ds = load_eval("beers", "dev")
    row, details = clean_one(ModelSpec("fake", "fake", "fake"), "beers", ds, run=0, workers=2)
    assert row["records"] == 300 and row["issues"] > 0 and row["call_errors"] == 0
    assert row["n_changed"] == len({c["id"] for c in details["changes"] if "after" in c})
    assert 0 < row["n_correct"] <= row["n_changed"] and 0 < row["clean_f1"] <= 1
    changed = {c["id"] for c in details["changes"] if "after" in c}
    assert len(changed) == row["n_changed"]
    text = summarize([row])
    assert "Cleaning F1 (strict)" in text and "| fake | " in text


def test_rayyan_is_left_out_of_the_reported_results():
    from eval.run_cleaning import DATASETS
    assert "rayyan" not in DATASETS
    row = {"config": "fake", "run": 0, "records": 300, "clean_f1": 0.5, "lenient_f1": 0.5, "detect_f1": 0.5,
           "clean_precision": 0.5, "clean_recall": 0.5, "n_changed": 1, "n_wrong": 1, "cost_usd": 0,
           "call_errors": 0}
    text = summarize([{**row, "dataset": "beers"}, {**row, "dataset": "rayyan", "clean_f1": 0.0}])
    assert "| Configuration | beers | Mean |" in text and "| fake | 0.500 | 0.500 |" in text
    assert "Not reported: rayyan" in text and "rayyan_audit.md" in text


@pytest.mark.parametrize("argv,msg", [
    (["--split", "full", "--models", "fake"], "--final"),
    (["--split", "test", "--models", "fake"], "--final"),
    (["--split", "full", "--few-shot", "8", "--final"], "outside the evaluated"),
    (["--datasets", "petnames"], "dirty/clean benchmark"),
])
def test_guards(monkeypatch, argv, msg):
    monkeypatch.setattr(sys, "argv", ["run_cleaning", *argv])
    with pytest.raises(SystemExit, match=msg):
        main()


def test_estimate_needs_no_model(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["run_cleaning", "--estimate", "--models", "claude-haiku-5-5",
                                      "--datasets", "beers"])
    main()
    out = capsys.readouterr().out
    assert "No model was called" in out and "claude-haiku-5-5" in out


def test_recall_by_kind():
    before = {("1", "a"): "", ("2", "a"): "Ok ", ("3", "a"): "x", ("4", "a"): "y", ("5", "a"): "same"}
    clean = {("1", "a"): "5", ("2", "a"): "ok", ("3", "a"): "z", ("4", "a"): "w", ("5", "a"): "same"}
    after = {**before, ("1", "a"): "5", ("2", "a"): "OK", ("3", "a"): "z"}
    assert recall_by_kind(before, after, clean) == {"missing_value": (1, 1), "unclassified": (1, 2),
                                                    "whitespace_or_case": (0, 1)}


@pytest.mark.parametrize("stages,find,fix", [("both", True, True), ("find", True, False), ("fix", False, True)])
def test_few_shot_examples_go_to_the_chosen_stages(monkeypatch, stages, find, fix):
    import eval.run_cleaning as rc
    seen = {}
    real_detect, real_recommend = rc.detect, rc.recommend

    def detect(*a, **kw):
        seen["find"] = kw.get("examples") is not None
        return real_detect(*a, **kw)

    def recommend(*a, **kw):
        seen["fix"] = seen.get("fix", False) or kw.get("examples") is not None
        return real_recommend(*a, **kw)

    monkeypatch.setattr(rc, "detect", detect)
    monkeypatch.setattr(rc, "recommend", recommend)
    ds = load_eval("beers", "dev")
    row, _ = clean_one(ModelSpec("fake", "fake", "fake"), "beers", ds, run=0, few_shot=8, workers=1,
                       few_shot_stages=stages)
    assert seen["find"] is find and seen.get("fix", False) is fix
    assert row["few_shot_stages"] == stages and (stages == "both") == ("only" not in row["config"])
