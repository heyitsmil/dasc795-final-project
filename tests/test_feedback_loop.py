"""Analyst feedback reaches every stage (prompt v14) and the decision log becomes usefulness numbers."""
import json

from eval.decisions import read, summarize
from fmclean.detect import detect
from fmclean.fm import prompts
from fmclean.fm.client import FMClient, ModelSpec, make_client
from fmclean.loaders import load


def test_stage_a_and_cross_prompts_take_feedback_and_are_unchanged_without():
    a = ("d", "tabular", 3, [{"field": "age"}], None)
    assert prompts.user_a(*a) == prompts.user_a(*a, feedback=None) and "<feedback>" not in prompts.user_a(*a)
    assert "age is in months" in prompts.user_a(*a, feedback="- comment; analyst said: \"age is in months\"")
    x = ([], ["age"], [], "tabular", None)
    assert prompts.user_b_cross(*x) == prompts.user_b_cross(*x, feedback=None)
    assert "<feedback>" in prompts.user_b_cross(*x, feedback="keep duplicates")


class Recorder(FMClient):
    def __init__(self, inner, ds):
        super().__init__(inner.spec, inner.cache_dir, inner.log_path, use_cache=False)
        self.inner, self.seen = inner, []
        inner.dataset = ds

    def _call(self, system, user, schema, schema_name):
        self.seen.append((schema_name, user))
        return self.inner._call(system, user, schema, schema_name)


def test_detect_sends_feedback_to_the_semantic_profile(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("pet,age\ndog,3\ncat,4\n")
    ds = load(p)
    rec = Recorder(make_client(ModelSpec("demo", "fake", "fake"), cache_dir=tmp_path), ds)
    detect(ds, rec, feedback='- [age] comment; analyst said: "age is in months"')
    a = [u for name, u in rec.seen if name == "semantic_profile"]
    assert a and "age is in months" in a[0]


def _log(tmp_path, events):
    p = tmp_path / "decisions.jsonl"
    p.write_text("\n".join(json.dumps(e) for e in events) + "\nnot json\n")
    return p


def test_decision_report(tmp_path):
    m = "claude-haiku-5-5"
    d = lambda decision, t, fb, **kw: {"dataset": "pets", "model": m, "decision": decision, "issue_type": t,
                                       "feedback_items_used": fb, **kw}
    events = [
        d("accepted", "typo_variant", 0, recommended={"op": "map_values"}, final={"op": "map_values"}),
        d("rejected", "typo_variant", 0, reason="a real breed", recommended={"op": "map_values"}, final=None),
        d("modified", "disguised_missing", 1, recommended={"op": "set_null"}, final={"op": "flag_only"}),
        d("accepted", "disguised_missing", 2, recommended={"op": "set_null"}, final={"op": "set_null"}),
        {"dataset": "pets", "model": m, "decision": "asked"},
        {"dataset": "pets", "model": m, "decision": "reanalysed"},
        {"dataset": "pets", "model": m, "decision": "standardized", "n_distinct_values": 40, "n_corrected_by_analyst": 4},
        {"dataset": "pets", "model": m, "decision": "format_standardized"},
        {"dataset": "pets", "model": m, "decision": "json_repaired", "content_preserved": True},
        {"dataset": "pets", "model": "Offline demo (no API)", "decision": "accepted"},
    ]
    path = _log(tmp_path, events)
    assert len(read(path)) == 9 and len(read(path, include_demo=True)) == 10
    text, data = summarize(read(path))
    assert data["overall"] == {"n": 4, "accepted": 2, "modified": 1, "rejected": 1, "accepted_rate": 0.5,
                               "modified_rate": 0.25, "rejected_rate": 0.25, "useful_rate": 0.75}
    assert data["by_feedback"]["no earlier feedback"]["n"] == 2 and data["by_feedback"]["after feedback"]["useful_rate"] == 1.0
    assert data["modifications"] == {"operation changed (set_null -> flag_only)": 1}
    assert data["grouping"]["corrected_by_analyst"] == 4 and data["reasons_given"] == 1
    assert "50% accepted" in text and "4 of 40 value mappings corrected" in text and "Re-analysed with feedback: 1" in text
    assert "No accept" in summarize([])[0]
