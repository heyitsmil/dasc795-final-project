"""Connection check and pre-run cost estimate (offline)."""
import json
from pathlib import Path

from eval.check_models import check
from eval.estimate import DEFAULT_OUTPUT, calibration, estimate, pipeline_calls, stage_kind
from eval.run_selection import Plan, load_plans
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
    calls = {("injected_csv", True): [("A", 1000), ("B", 500)]}
    priced = ModelSpec("m", "anthropic", "m", price_in=1.0, price_out=10.0)
    [row] = estimate([priced], calls, {"m": Plan(runs=3)}, log_path="/nonexistent")
    assert row["calls"] == 6 and row["input_tokens"] == 4500
    assert row["output_tokens"] == 3 * (DEFAULT_OUTPUT["A"] + DEFAULT_OUTPUT["B"])
    assert row["cost_usd"] == round((4500 * 1.0 + row["output_tokens"] * 10.0) / 1e6, 4)
    [unpriced] = estimate([ModelSpec("u", "openai", "u")], calls, {"u": Plan(runs=1)}, log_path="/nonexistent")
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
    [row] = estimate([ModelSpec("m", "anthropic", "m", price_in=1, price_out=1)], {("injected_csv", True): [("B", 100)]},
                     {"m": Plan(runs=1)}, log)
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


def test_estimate_follows_each_models_plan():
    calls = {("injected_csv", True): [("B", 100)], ("injected_csv", False): [("B", 100)],
             ("injected_json", True): [("B", 100)], ("injected_json", False): [("B", 100)]}
    specs = [ModelSpec(n, "anthropic", n, price_in=1, price_out=1) for n in ("full", "mid", "tab")]
    plans = {"full": Plan(runs=3, knowledge=[True, False]), "mid": Plan(runs=1, knowledge=[True]),
             "tab": Plan(runs=1, knowledge=[True], formats=["tabular"])}
    rows = {r["model"]: r for r in estimate(specs, calls, plans, log_path="/nonexistent")}
    assert rows["full"]["calls"] == 12 and rows["mid"]["calls"] == 2 and rows["tab"]["calls"] == 1
    assert "tabular only" in rows["tab"]["plan"]


def test_plans_come_from_models_json_and_cli_overrides_them():
    plans = load_plans()
    assert plans["claude-haiku-5-5"].knowledge == [True, False] and plans["gemini-3.8-flash"].runs == 2
    assert Plan(formats=["tabular"]).covers("hospital") and not Plan(formats=["tabular"]).covers("hospital_json")
    forced = load_plans(runs=1, knowledge="none")
    assert all(p.runs == 1 and p.knowledge == [False] for p in forced.values())


def test_skipped_models_are_listed_but_not_run_by_default():
    from eval.run_selection import load_models
    entries = json.loads((Path(__file__).parents[1] / "eval" / "models.json").read_text())["models"]
    skipped = {e["name"] for e in entries if e.get("skip")}
    names = {m.name for m in load_models(None)}
    assert not skipped & names and {"claude-haiku-5-5", "claude-sonnet-5-5"} <= names
    for name in skipped:  # still runnable by name
        assert [m.name for m in load_models([name])] == [name]


def test_cache_only_mode_never_calls_the_model(tmp_path, monkeypatch):
    from fmclean.fm.client import FMClient, make_client

    class Paid(FMClient):
        sent = 0

        def _call(self, system, user, schema, schema_name):
            Paid.sent += 1
            return {"text": '{"ok": true}', "input_tokens": 1, "output_tokens": 1}

    spec = ModelSpec("paid", "anthropic", "x")
    Paid(spec, cache_dir=tmp_path, log_path=tmp_path / "log.jsonl").complete_json("s", "u", {"type": "object"})
    monkeypatch.setenv("FMCLEAN_CACHE_ONLY", "1")
    offline = Paid(spec, cache_dir=tmp_path, log_path=tmp_path / "log.jsonl")
    hit = offline.complete_json("s", "u", {"type": "object"})
    miss = offline.complete_json("s", "other", {"type": "object"})
    assert hit.cached and hit.data == {"ok": True} and Paid.sent == 1
    assert miss.data is None and "cache-only" in miss.error and Paid.sent == 1
    assert len(list(tmp_path.glob("*.json"))) == 1  # the miss was not cached
    demo = make_client(ModelSpec("demo", "fake", "fake"), cache_dir=tmp_path, log_path=tmp_path / "log.jsonl")
    assert demo.complete_json("s", "u", {"type": "object"}, schema_name="ping").data["ok"]  # the free demo still answers
