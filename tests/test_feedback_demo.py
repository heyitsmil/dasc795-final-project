"""The feedback demo passes the session's feedback to every recommendation after the rejection (offline)."""
from eval.datasets import load_knowledge, load_split
from eval.run_cleaning import clean_cells
from fmclean.fm.client import ModelSpec, make_client
from fmclean.detect import detect
import scripts.feedback_demo as demo


def test_feedback_reaches_the_updated_suggestions(monkeypatch):
    ds = load_split("beers", "dev")
    client = make_client(ModelSpec("fake", "fake", "fake"))
    client.dataset = ds
    target = detect(ds, client, knowledge=load_knowledge("beers")).verified[0]
    seen = []
    real = demo.recommend

    def spy(*args, **kwargs):
        seen.append(kwargs.get("feedback"))
        return real(*args, **kwargs)
    monkeypatch.setattr(demo, "recommend", spy)
    out = demo.run(ds, client, load_knowledge("beers"), clean_cells("beers", ds), target.id, "Why?", "use whole numbers")
    n = len(out["issues"])
    assert seen[:n] == [None] * n  # before: no feedback
    assert all(f and 'analyst said: "use whole numbers"' in f for f in seen[n:])  # after: every suggestion sees it
    assert set(out["scores_after"][0]) >= {"clean_f1", "n_correct"} and out["fields_after"] is not None
    text = demo.report(out, "fake", "beers", ModelSpec("fake", "fake", "fake"))
    assert "## 5. Per field" in text and "use whole numbers" in text
