"""The FM decision rule: per-format scores, a combined score with tabular and JSON weighted equally, then
the cheapest configuration within the margin of the best wins."""
from eval.run_selection import DEFAULT_DATASETS, MARGIN, aggregate, run_one, select, summarize


def _row(cfg, dataset, fmt, f1=None, grp=None, cost=0.1, valid=1.0, latency=2.0, acc=None):
    return {"config": cfg, "model": cfg, "knowledge": "docs", "dataset": dataset, "format": fmt, "f1": f1,
            "grouping_accuracy": grp, "accuracy": acc, "precision": f1, "recall": f1, "cost_usd": cost,
            "schema_valid_rate": valid, "median_latency_s": latency, "hallucination_rate": 0}


def rows_for(cfg, tab_f1, json_f1, grp, cost, **kw):
    out = [_row(cfg, "hospital", "tabular", tab_f1, cost=cost, **kw), _row(cfg, "beers", "tabular", tab_f1, cost=cost, **kw)]
    if json_f1 is not None:
        out += [_row(cfg, "hospital_json", "json", json_f1, cost=cost, **kw),
                _row(cfg, "openfda_grouping", "json", None, grp, cost=cost, **kw)]
    return out


def test_defaults_use_only_data_with_provided_ground_truth():
    assert "injected_csv" not in DEFAULT_DATASETS and "injected_json" not in DEFAULT_DATASETS
    assert {"hospital", "beers", "flights", "movies", "hospital_json", "openfda_grouping"} <= set(DEFAULT_DATASETS)
    assert "rayyan" not in DEFAULT_DATASETS  # unreliable clean file (eval/results/rayyan_audit.md)


def test_summary_leaves_rayyan_out():
    row = {"config": "m", "model": "m", "knowledge": "docs", "format": "tabular", "f1": 0.8, "accuracy": 0.9,
           "precision": 0.8, "recall": 0.8, "schema_valid_rate": 1.0, "median_latency_s": 1.0, "cost_usd": 0.01}
    text, selected = summarize([{**row, "dataset": "beers"}, {**row, "dataset": "rayyan", "f1": 0.0}],
                               ["beers", "rayyan"])
    assert "| Configuration | beers |" in text and "Not reported: rayyan" in text
    assert selected["tabular"]["score"] == 0.8


def test_format_and_combined_scores():
    a = aggregate(rows_for("m", 0.8, 0.6, 0.9, 0.1), ["json", "tabular"])["m"]
    assert a["tabular"]["score"] == 0.8                      # tabular: detection F1 only
    assert abs(a["json"]["score"] - 0.75) < 1e-9             # JSON: mean of F1 (0.6) and grouping (0.9)
    assert abs(a["combined"]["score"] - 0.775) < 1e-9        # formats weighted equally


def test_cheapest_within_margin_of_best_combined_wins():
    rows = (rows_for("big", 0.82, 0.80, 0.90, 0.50) + rows_for("small", 0.80, 0.78, 0.88, 0.01)
            + rows_for("weak", 0.60, 0.50, 0.40, 0.001))
    a = aggregate(rows, ["json", "tabular"])
    pick, eligible, _ = select(a, "combined")
    assert pick == "small" and "weak" not in eligible


def test_margin_includes_near_ties():
    rows = rows_for("big", 0.80, 0.80, 0.80, 0.50) + rows_for("small", 0.80, 0.80, 0.80 - 2 * MARGIN + 0.002, 0.01)
    assert select(aggregate(rows, ["json", "tabular"]), "combined")[0] == "small"


def test_model_run_on_one_format_only_has_no_combined_score():
    rows = rows_for("full", 0.80, 0.80, 0.80, 0.50) + rows_for("tab_only", 0.90, None, None, 0.01)
    a = aggregate(rows, ["json", "tabular"])
    assert a["tab_only"]["combined"]["score"] is None
    assert select(a, "combined")[0] == "full" and select(a, "tabular")[0] == "tab_only"


def test_reliability_and_speed_conditions():
    rows = rows_for("fast_bad_json", 0.80, 0.80, 0.80, 0.01, valid=0.80) + rows_for("slow", 0.80, 0.80, 0.80, 0.02, latency=30)
    pick, eligible, note = select(aggregate(rows, ["json", "tabular"]), "combined")
    assert eligible == [] and "trade-off" in note


def test_summary_has_all_three_levels():
    rows = rows_for("a", 0.8, 0.7, 0.9, 0.1, acc=0.97) + rows_for("b", 0.7, 0.6, 0.8, 0.01, acc=0.95)
    text, selected = summarize(rows, ["hospital", "beers", "hospital_json", "openfda_grouping"])
    assert "## Per dataset" in text and "## Tabular data" in text and "## Json data" in text and "## Combined" in text
    assert "Accuracy" in text and "overall" in selected


def test_run_one_reports_accuracy_on_a_benchmark():
    from eval.datasets import load_split
    from eval.score import load_gold
    from fmclean.fm.client import ModelSpec
    ds = load_split("beers")
    row = run_one(ModelSpec("fake", "fake", "fake"), True, "beers", ds, load_gold("beers"), 0)
    assert 0 < row["accuracy"] <= 1 and row["f1"] > 0 and row["schema_valid_rate"] == 1.0


def test_no_proposals_reproduces_the_earlier_pilots(monkeypatch):
    """--no-proposals skips the v15/v16 calls, so cache-only re-runs of the v12/v13 pilots find every answer."""
    import eval.run_selection as rs
    from eval.datasets import load_split
    from eval.score import load_gold
    from fmclean.fm.client import ModelSpec
    seen = []
    real = rs.detect

    def spy(*a, **kw):
        seen.append(kw)
        return real(*a, **kw)

    monkeypatch.setattr(rs, "detect", spy)
    ds = load_split("beers")
    rs.run_one(ModelSpec("fake", "fake", "fake"), True, "beers", ds, load_gold("beers"), 0, proposals=False)
    assert seen[-1]["propose_dependencies"] is False and seen[-1]["source_authority"] is False
    rs.run_one(ModelSpec("fake", "fake", "fake"), True, "beers", ds, load_gold("beers"), 0)
    assert seen[-1]["propose_dependencies"] is True and seen[-1]["source_authority"] is True
