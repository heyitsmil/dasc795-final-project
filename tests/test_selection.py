"""The FM decision rule: detection F1 and semantic grouping must both be near the best, then cheapest wins."""
from eval.run_selection import GROUPING_MARGIN, run_one, select
from fmclean.fm.client import ModelSpec


def _m(f1, grp, cost, valid=1.0, latency=2.0):
    return {"f1": f1, "grp_sem": grp, "cost": cost, "valid": valid, "latency": latency}


def agg(**configs):
    return {name: {"model": name, "knowledge": "docs", "tabular": m} for name, m in configs.items()}


def test_cheapest_model_good_at_both_wins():
    a = agg(big=_m(0.82, 0.90, 0.50), small=_m(0.80, 0.88, 0.01), tiny=_m(0.79, 0.40, 0.001))
    pick, eligible, _ = select(a, "tabular")
    assert pick == "small" and "tiny" not in eligible  # tiny is cheapest but poor at grouping


def test_good_grouping_cannot_rescue_poor_detection():
    a = agg(big=_m(0.82, 0.90, 0.50), small=_m(0.70, 0.92, 0.01))
    assert select(a, "tabular")[0] == "big"


def test_grouping_margin_is_inclusive_of_near_ties():
    a = agg(big=_m(0.80, 0.90, 0.50), small=_m(0.80, 0.90 - GROUPING_MARGIN + 0.001, 0.01))
    assert select(a, "tabular")[0] == "small"


def test_without_grouping_results_detection_alone_decides():
    a = agg(big=_m(0.82, None, 0.50), small=_m(0.80, None, 0.01))
    assert select(a, "tabular")[0] == "small"


def test_config_missing_grouping_is_not_eligible_when_others_have_it():
    a = agg(big=_m(0.82, 0.90, 0.50), small=_m(0.81, None, 0.01))
    assert select(a, "tabular")[0] == "big"


def test_trade_off_when_nobody_qualifies():
    a = agg(fast=_m(0.80, 0.90, 0.01, latency=30), slow=_m(0.60, 0.95, 0.02, latency=40))
    pick, eligible, note = select(a, "tabular")
    assert eligible == [] and pick == "fast" and "trade-off" in note


def test_run_one_measures_grouping_on_injected_data():
    from eval.datasets import load_split
    from eval.score import load_gold
    ds = load_split("injected_csv")
    row = run_one(ModelSpec("fake", "fake", "fake"), True, "injected_csv", ds, load_gold("injected_csv"), 0)
    assert row["f1"] > 0 and 0 <= row["grouping_semantic"] < row["grouping_syntactic"] == 1.0
    assert row["n_calls"] > 0 and row["schema_valid_rate"] == 1.0
