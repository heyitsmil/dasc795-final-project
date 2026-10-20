"""Connection check and pre-run cost estimate (offline)."""
import json

from eval.check_models import check
from eval.estimate import DEFAULT_OUTPUT, calibration, estimate, pipeline_calls, stage_kind
from fmclean.fm.client import ModelSpec


def test_check_reports_each_failure_reason(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert "not set" in check(ModelSpec("x", "openai", "TODO"))["note"]
    assert "no API key" in check(ModelSpec("x", "anthropic", "claude-haiku-5-5"))["note"]
    ok = check(ModelSpec("demo", "fake", "fake"))
    assert ok["ok"] and ok["schema_valid"] and "prices not set" in ok["note"]
    typo = check(ModelSpec("demo", "fake", "fake"), known_ids=["something-else"])
    assert "not in your account's model list" in typo["note"]
    priced = check(ModelSpec("demo", "fake", "fake", price_in=1.0, price_out=2.0))
    assert priced["ok"] and priced["note"] == "" and priced["cost_usd"] > 0


def test_stage_kinds():
    assert [stage_kind(s) for s in ["A", "B:age", "B:cross", "S1:breed", "S2:breed:0", "C:B1-1"]] == \
        ["A", "B", "B:cross", "S1", "S2", "C"]


def test_estimate_defaults_and_prices():
    calls = {True: [("A", 1000), ("B", 500)]}
    priced = ModelSpec("m", "anthropic", "m", price_in=1.0, price_out=10.0)
    [row] = estimate([priced], calls, runs=3, log_path="/nonexistent")
    assert row["calls"] == 6 and row["input_tokens"] == 4500
    assert row["output_tokens"] == 3 * (DEFAULT_OUTPUT["A"] + DEFAULT_OUTPUT["B"])
    assert row["cost_usd"] == round((4500 * 1.0 + row["output_tokens"] * 10.0) / 1e6, 4)
    [unpriced] = estimate([ModelSpec("u", "openai", "u")], calls, runs=1, log_path="/nonexistent")
    assert unpriced["cost_usd"] is None


def test_estimate_calibrates_from_earlier_calls(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text("\n".join(json.dumps(e) for e in [
        {"name": "m", "stage": "B:age", "output_tokens": 200, "error": None},
        {"name": "m", "stage": "B:breed", "output_tokens": 400, "error": None},
        {"name": "m", "stage": "check", "output_tokens": 9999, "error": None},   # ignored
        {"name": "other", "stage": "B:age", "output_tokens": 9999, "error": None},  # other model
        {"name": "m", "stage": "B:x", "output_tokens": 0, "error": "timeout"},   # failed call
    ]))
    cal, n = calibration("m", log)
    assert cal == {"B": 300} and n == 2
    [row] = estimate([ModelSpec("m", "anthropic", "m", price_in=1, price_out=1)], {True: [("B", 100)]}, 1, log)
    assert row["output_tokens"] == 300 and "calibrated from 2" in row["output_basis"]


def test_pipeline_calls_follow_the_real_pipeline():
    from eval.datasets import load_split
    ds = load_split("injected_csv")
    calls = pipeline_calls("injected_csv", ds, use_knowledge=True)
    kinds = [k for k, _ in calls]
    assert kinds[0] == "A" and kinds.count("B") == len(ds.fields) and "B:cross" in kinds
    assert kinds.count("S1") == 4 and "S2" in kinds  # four category fields grouped
    without = pipeline_calls("injected_csv", ds, use_knowledge=False, grouping=False)
    assert "S1" not in [k for k, _ in without]
    assert calls[0][1] > without[0][1]  # the knowledge text makes prompts longer
