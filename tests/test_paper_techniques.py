"""The three techniques taken from the reference papers (offline, with the fake model):
type-specific format standardisers (CleanAgent), few-shot demonstrations (Narayan et al.) and one-shot JSON
structure repair (Mondal et al.)."""
import json
from collections import Counter

import pytest

from fmclean.actions import apply
from fmclean.detect import detect
from fmclean.examples import Example, Examples, from_decisions
from fmclean.fm import prompts
from fmclean.fm.client import FMClient, ModelSpec, make_client
from fmclean.formats import build, convert, infer_date_order, parse_date, suggest
from fmclean.json_repair import content_tokens, diagnose, repair
from fmclean.loaders import load


@pytest.fixture
def fake(tmp_path):
    return make_client(ModelSpec("demo", "fake", "fake"), cache_dir=tmp_path / "cache", log_path=tmp_path / "log.jsonl")


# ------------------------------------------------------------------ format standardisers (CleanAgent)
@pytest.mark.parametrize("kind,target,opts,value,expected", [
    ("date", "YYYY-MM-DD", {"date_order": "MDY"}, "03/04/2021", "2021-03-04"),
    ("date", "YYYY-MM-DD", {"date_order": "DMY"}, "03/04/2021", "2021-04-03"),
    ("date", "YYYY-MM-DD", {}, "2021/6/3", "2021-06-03"),
    ("date", "MM/DD/YYYY", {}, "April 9, 2021", "04/09/2021"),
    ("date", "YYYY-MM-DD", {}, "5/1/21", "2021-05-01"),
    ("date", "YYYY-MM-DD", {}, "Aug-84", None),  # no day: never filled in
    ("date", "YYYY-MM-DD", {}, "13/13/2021", None),
    ("date", "YYYY-MM-DD", {}, "Dec 2 7:10 a.m.", None),  # the time of day would be lost
    ("time", "HH:MM", {}, "9:30 a.m.", "09:30"),
    ("time", "HH:MM", {}, "12:05 AM", "00:05"),
    ("time", "h:MM AM/PM", {}, "14:00", "2:00 PM"),
    ("time", "HH:MM", {}, "1430", None),
    ("phone", "E.164", {"country_code": "1"}, "(757) 555-0101", "+17575550101"),
    ("phone", "E.164", {"country_code": "1"}, "1-757-555-0106", "+17575550106"),
    ("phone", "E.164", {"country_code": "44"}, "020 7946 0018", "+442079460018"),
    ("phone", "E.164", {}, "+44 20 7946 0018", "+442079460018"),
    ("phone", "E.164", {}, "757 555 0101", None),  # no country code: not guessed
    ("phone", "digits", {}, "757.555.0101 ext 4", None),
    ("email", "lowercase", {}, " mailto:Ana@Example.COM ", "ana@example.com"),
    ("email", "lowercase", {}, "not an address", None),
    ("url", "normalized", {}, "HTTPS://Example.COM/", "https://example.com"),
    ("url", "normalized", {}, "example.com", None),  # the scheme is unknown
    ("number", "plain", {}, "1,250.00", "1250.00"),
    ("number", "plain", {}, "$75.50", "75.50"),
    ("number", "plain", {"decimal_mark": ","}, "1.234,5", "1234.5"),
    ("number", "plain", {}, "12 oz", None),
    ("boolean", "yes/no", {}, "T", "yes"),
    ("boolean", "true/false", {}, "maybe", None),
])
def test_standardisers_rewrite_only_what_they_can_read(kind, target, opts, value, expected):
    assert convert(value, kind, target, opts) == expected


def test_date_order_comes_from_the_values_when_they_show_it():
    assert infer_date_order(["13/02/2020", "01/03/2020"]) == "DMY"
    assert infer_date_order(["02/13/2020", "01/03/2020"]) == "MDY"
    assert infer_date_order(["01/03/2020"]) is None
    assert parse_date("01/03/2020", "YMD") is None


def _csv(tmp_path, text):
    p = tmp_path / "d.csv"
    p.write_text(text)
    return load(p)


def test_build_runs_over_every_value_and_lists_unreadable_ones(tmp_path):
    ds = _csv(tmp_path, "when\n13/02/2020\n01/03/2020\n2020-03-05\nsoon\n\n")
    plan = build(ds, "when", "date", "YYYY-MM-DD", {"date_order": "MDY"})
    assert plan.unreadable == [("13/02/2020", 1), ("soon", 1)] and plan.n_already == 1
    assert plan.problems and "DMY" in plan.problems[0]  # the values contradict the chosen order
    plan = build(ds, "when", "date", "YYYY-MM-DD", {"date_order": "DMY"})
    assert plan.changes == {"1:when": "2020-02-13", "2:when": "2020-03-01"} and plan.ambiguous == 1
    new, log = apply(ds, [("F-when", plan.cells(), plan.action())])
    assert new.cells[("2", "when")] == "2020-03-01" and new.cells[("4", "when")] == "soon"
    assert {e["op"] for e in log.entries} == {"standardize_format"}
    assert build(ds, "when", "date", "ISO", {}).problems  # a target outside the menu is refused


def test_suggest_uses_the_fm_choice_and_python_builds_it(tmp_path, fake):
    ds = _csv(tmp_path, "name,paid,email\nAna,\"1,200\",A@X.ORG\nBo,300,b@x.org\nCy,\"2,000.50\",c@x.org\n")
    fake.dataset = ds
    res = suggest(ds, fake)
    by = {p.field: p for p in res.plans}
    assert by["paid"].standardizer == "number" and by["paid"].changes == {"1:paid": "1200", "3:paid": "2000.50"}
    assert by["email"].changes == {"1:email": "a@x.org"}
    assert "name" in {s["field"] for s in res.skipped}
    assert res.call.stage == "F" and res.call.schema_valid


def test_json_booleans_stay_booleans(tmp_path):
    p = tmp_path / "b.json"
    p.write_text(json.dumps([{"a": True}, {"a": "yes"}, {"a": "N"}]))
    ds = load(p)
    plan = build(ds, "a", "boolean", "true/false")
    assert plan.changes == {"2:a": True, "3:a": False} and plan.n_already == 1


# ------------------------------------------------------------------ few-shot demonstrations (Narayan et al.)
def test_prompts_are_unchanged_without_examples():
    args = ({"field": "x"}, None, [], "tabular", None, None, [])
    assert prompts.user_b(*args) == prompts.user_b(*args, examples=None)
    assert "<examples>" not in prompts.user_b(*args)
    shown = prompts.user_b(*args, examples=[{"value": "Labrdor", "verdict": "error", "corrected": "Labrador"}])
    assert "<examples>" in shown and "Labrdor" in shown and shown.index("<examples>") < shown.index("Evidence:")


def test_examples_are_balanced_deduplicated_and_per_field():
    ex = Examples()
    for i in range(10):
        ex.add(Example("breed", f"bad{i}", "error", f"good{i}", "typo_variant"))
        ex.add(Example("breed", f"ok{i}", "correct"))
    ex.add(Example("breed", "ok0", "correct"))  # duplicate
    ex.add(Example("patient.drug[0].name", "x", "correct"))  # stored under the field, not the path
    assert len(ex) == 21
    shown = ex.for_field("breed", k=6)
    assert len(shown) == 6 and sum(e["verdict"] == "error" for e in shown) == 3
    assert shown == ex.for_field("breed", k=6)  # fixed order (seeded)
    assert ex.for_field("patient.drug[].name") == [{"value": "x", "verdict": "correct"}]
    assert ex.for_field("breed", k=4, exclude={f"bad{i}" for i in range(10)}) == \
        [e for e in ex.for_field("breed", k=4, exclude={f"bad{i}" for i in range(10)}) if e["verdict"] == "correct"]


class Recorder(FMClient):
    """Fake model that keeps the prompts it receives."""
    def __init__(self, inner, ds):
        super().__init__(inner.spec, inner.cache_dir, inner.log_path, use_cache=False)
        self.inner, self.prompts = inner, []
        inner.dataset = ds

    def _call(self, system, user, schema, schema_name):
        self.prompts.append(user)
        return self.inner._call(system, user, schema, schema_name)


def test_detect_and_recommend_show_each_field_its_own_examples(tmp_path, fake):
    from fmclean.recommend import recommend
    ds = _csv(tmp_path, "pet,age\ndog,3\nDgo,4\ndog,5\ncat,N/A\ncat,2\n")
    ex = Examples()
    ex.add(Example("pet", "Cta", "error", "cat", "typo_variant"))
    ex.add(Example("age", "zzz-age", "error", "", "disguised_missing"))
    rec = Recorder(fake, ds)
    res = detect(ds, rec, examples=ex)
    b_pet = next(p for p in rec.prompts if "judge every one" in p and '"field": "pet"' in p.split("Evidence:")[-1])
    assert "Cta" in b_pet and "zzz-age" not in b_pet.split("Evidence:")[0]
    issue = next(i for i in res.verified if i.field == "pet")
    recommend(ds, issue, rec, examples=ex)
    assert "Cta" in rec.prompts[-1]


def test_examples_from_the_analysts_decisions(tmp_path, fake):
    from fmclean.recommend import recommend
    ds = _csv(tmp_path, "pet\ndog\nDgo\ndog\ndog\ncat\ncat\nN/A\n")
    fake.dataset = ds
    res = detect(ds, fake)
    issues = res.verified
    recs = {i.id: recommend(ds, i, fake) for i in issues}
    acted = [i for i in issues if recs[i.id].action and recs[i.id].action.op not in ("flag_only",)]
    decisions = {acted[0].id: {"decision": "accepted", "action": recs[acted[0].id].action}}
    if len(acted) > 1:
        decisions[acted[1].id] = {"decision": "rejected", "action": None}
    ex = from_decisions(ds, issues, decisions, recs)
    shown = ex.for_field("pet")
    assert any(e["verdict"] == "error" and e["corrected"] != e["value"] for e in shown)
    if len(acted) > 1:
        assert any(e["verdict"] == "correct" for e in shown)


def test_evaluation_demonstrations_come_only_from_records_outside_dev_and_test():
    from eval.datasets import split_ids
    from eval.few_shot import available, benchmark_examples
    from eval.score import benchmark_diff
    assert available("hospital") and not available("debug") and not available("petnames")
    ex = benchmark_examples("hospital")
    rest = set(split_ids("hospital", "rest"))
    dirty_in_rest = {d for (r, _), (d, _) in benchmark_diff("hospital").items() if r in rest}
    errors = [e for exs in ex.by_field.values() for e in exs if e.verdict == "error"]
    assert errors and all(e.value in dirty_in_rest for e in errors)


def test_few_shot_runs_need_their_own_tag(monkeypatch):
    import sys
    from eval import run_selection
    monkeypatch.setattr(sys, "argv", ["run_selection", "--few-shot", "4"])
    with pytest.raises(SystemExit, match="own --tag"):
        run_selection.main()
    monkeypatch.setattr(sys, "argv", ["run_selection", "--few-shot", "4", "--tag", "fs", "--split", "rest"])
    with pytest.raises(SystemExit, match="rest split"):
        run_selection.main()


# ------------------------------------------------------------------ JSON structure repair (Mondal et al.)
BROKEN = """[
 {'id': 1, "name": "Ana", "ok": True}
 {"id": 2, name: "Bo", "tags": ["a", "b",],},
 {"id": 3, "name": "Cy", "ok": None}
"""


def test_diagnose_finds_the_first_error_or_each_broken_line():
    assert diagnose('{"a": 1}') == []
    [p] = diagnose(BROKEN)
    assert p.line == 2
    lines = diagnose('{"a": 1}\n{"a": 2,}\n\n{b: 3}\n', jsonl=True)
    assert [p.line for p in lines] == [2, 4]


def test_repair_parses_and_keeps_the_content(fake):
    r = repair(BROKEN, fake)
    assert r.parsed and r.content_preserved, (r.remaining, r.content_added, r.content_removed)
    data = json.loads(r.repaired)
    assert [d["name"] for d in data] == ["Ana", "Bo", "Cy"] and data[0]["ok"] is True and data[2]["ok"] is None
    assert r.steps and r.calls[0].stage == "R:0" and "@@" in r.diff()


def test_repair_jsonl_line_by_line(fake):
    text = '{"a": 1}\n{"a": 2,}\n{b: 3}\n'
    r = repair(text, fake, jsonl=True)
    assert r.parsed and [json.loads(line)["a" if "a" in line else "b"] for line in r.repaired.splitlines()] == [1, 2, 3]
    assert [s["lines"] for s in r.steps] == ["2", "3"] and r.repaired.endswith("\n")


class Editor(FMClient):
    """A model that 'repairs' by also changing a value: verification must catch it."""
    def _call(self, system, user, schema, schema_name):
        return {"text": json.dumps({"repaired": '[{"id": 1, "name": "Anna"}]', "changes": ["fixed"]}),
                "input_tokens": 1, "output_tokens": 1}


def test_content_changes_are_reported(tmp_path):
    r = repair("[{'id': 1, 'name': 'Ana'}", Editor(ModelSpec("e", "fake", "e"), cache_dir=tmp_path))
    assert r.parsed and not r.content_preserved
    assert r.content_added == ["Anna"] and r.content_removed == ["Ana"]
    assert content_tokens("{'a': True, // note\n b: 'x y'}") == content_tokens('{"a": true, "b": "x y"}') + Counter({"note": 1})


def test_the_demo_sample_repairs_and_loads(tmp_path, fake):
    from pathlib import Path
    text = (Path(__file__).parents[1] / "data" / "samples" / "broken_contacts.json").read_text()
    assert diagnose(text)
    r = repair(text, fake)
    assert r.parsed and r.content_preserved
    p = tmp_path / "c.json"
    p.write_text(r.repaired)
    assert len(load(p, id_key="id").records) == 8
