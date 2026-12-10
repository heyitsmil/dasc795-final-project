"""The case-study timing: total time, time waiting for the model and review time, from the logged events."""
from eval.decisions import summarize, timing


def test_timing_splits_model_wait_from_review():
    events = [
        {"time": "2026-12-09T10:05:00", "dataset": "pets", "model": "m", "decision": "analysed", "seconds": 300,
         "issues": 7, "model_calls": 12},
        {"time": "2026-12-09T10:10:00", "dataset": "pets", "model": "m", "decision": "accepted"},
        {"time": "2026-12-09T10:20:00", "dataset": "pets", "model": "m", "decision": "applied"},
        {"time": "2026-12-09T09:00:00", "dataset": "other", "model": "m", "decision": "asked"},  # no analysis: skipped
    ]
    t = timing(events)
    assert list(t) == ["pets / m / round 1"]
    # 10:00-10:05 analysis, 10:05-10:10 review; the 10-minute gap before the apply is a break
    assert t["pets / m / round 1"] == {"total_min": 10.0, "model_min": 5.0, "review_min": 5.0, "issues": 7,
                                       "model_calls": 12}
    text, _ = summarize(events)
    assert "### Time spent" in text and "| pets / m / round 1 | 10.0 | 5.0 | 5.0 | 7 | 12 |" in text


def test_timing_does_not_count_breaks_between_rounds():
    events = [
        {"time": "2026-12-09T10:05:00", "dataset": "p", "model": "m", "decision": "analysed", "seconds": 300},
        {"time": "2026-12-09T10:10:00", "dataset": "p", "model": "m", "decision": "applied"},
        # a 50-minute break, then round 2 (analysis 10:58-11:00)
        {"time": "2026-12-09T11:00:00", "dataset": "p", "model": "m", "decision": "analysed", "seconds": 120},
        {"time": "2026-12-09T11:03:00", "dataset": "p", "model": "m", "decision": "accepted"},
    ]
    t = timing(events)
    assert [v["total_min"] for v in t.values()] == [10.0, 5.0]
    assert [v["model_min"] for v in t.values()] == [5.0, 2.0]


def test_timing_counts_a_long_model_call_but_not_idle_time():
    """A long gap is work if the model was answering (e.g. mapping categories), a break otherwise."""
    events = [
        {"time": "2026-12-09T10:05:00", "dataset": "p", "model": "m", "decision": "analysed", "seconds": 300},
        {"time": "2026-12-09T10:06:00", "dataset": "p", "model": "m", "decision": "accepted"},
        {"time": "2026-12-09T10:20:00", "dataset": "p", "model": "m", "decision": "standardized"},
        {"time": "2026-12-09T10:40:00", "dataset": "p", "model": "m", "decision": "applied"},  # after a break
    ]
    calls = [{"time": "2026-12-09T10:18:00", "model": "m", "latency_s": 600}]  # mapping 10:08-10:18
    t = timing(events, calls)["p / m / round 1"]
    # 5 analysis + 1 review + 2 (10:06-10:08) + 10 mapping + 2 (10:18-10:20) = 20; the 20-minute gap is a break
    assert t["total_min"] == 20.0 and t["model_min"] == 15.0 and t["review_min"] == 5.0
    assert t["model_calls"] == 1


def test_excluded_stretch_is_not_counted():
    """Events and model calls inside an "excluded" stretch are left out of the counts and the time."""
    from eval.decisions import summarize
    ev = [{"time": "2026-01-01T10:00:00", "dataset": "D", "model": "m", "decision": "analysed", "seconds": 60},
          {"time": "2026-01-01T10:02:00", "dataset": "D", "model": "m", "decision": "standardized",
           "n_distinct_values": 5, "n_corrected_by_analyst": 0},
          {"time": "2026-01-01T10:20:00", "dataset": "D", "model": "m", "decision": "standardized",
           "n_distinct_values": 5, "n_corrected_by_analyst": 0},
          {"time": "2026-01-01T11:00:00", "dataset": "D", "model": "m", "decision": "excluded",
           "from": "2026-01-01T10:03:00", "to": "2026-01-01T10:30:00", "reason": "interrupted"}]
    calls = [{"time": "2026-01-01T10:19:00", "model": "m", "latency_s": 600}]
    text, data = summarize(ev, calls)
    assert data["grouping"]["fields"] == 1
    assert data["timing"]["D / m / round 1"]["total_min"] == 3.0  # 10:00 to 10:02 plus the 1-minute analysis
    assert "interrupted" in text
