"""Stage B: candidates from the statistics, the FM's judgements of them, the selectors built from them, and prompt rules."""
import json

import pytest

from fmclean.candidates import dataset_candidates, field_candidates
from fmclean.detect import _judged, detect, verify
from fmclean.fm.client import FMResult, ModelSpec, make_client
from fmclean.fm.prompts import PROMPT_VERSION, SYSTEM_B, SYSTEM_B_CROSS, user_b
from fmclean.fm.schemas import JUDGED_ISSUES
from fmclean.loaders import load
from fmclean.selectors import run_selector
from fmclean.structure import structural_profile


@pytest.fixture
def beers(tmp_path):
    rows = ["id,ounces,ibu,brewery_id,city"] + [
        f"{i},{oz},{ibu},{b},{city}" for i, (oz, ibu, b, city) in enumerate([
            ("12.0 oz", "N/A", 7, "Bend"), ("12.0 oz", "N/A", 7, "Bend"), ("12.0 oz.", "35", 7, "Bend"),
            ("12.0 OZ.", "40", 8, "Gary"), ("12.0 oz", "N/A", 8, "Gary"), ("12.0 oz", "50", 8, "Gary IN"),
            ("16.0 oz", "60", 9, "Hayward"), ("12.0 oz", "N/A", 9, "Hayward"), ("12.0 oz", "55", 9, "Hayward"),
            ("16.0 oz", "65", 9, "Hayward"), ("12.0 oz", "45", 8, "Gary")], start=1)]
    p = tmp_path / "beers.csv"
    p.write_text("\n".join(rows) + "\n")
    return load(p, id_column="id")


def kinds(cands):
    return {c.kind: c for c in cands}


def test_prompts_use_no_example_from_the_benchmarks():
    """v18: no example in the prompts matches benchmark data (Hospital, Beers, Movies)."""
    import fmclean.fm.prompts as P
    text = "\n".join(v for k, v in vars(P).items() if k.startswith("SYSTEM_") and isinstance(v, str))
    for hint in ['"%"', "lower case", "66,807", '"N/A"', "postal code determines", '"9.9 A."']:
        assert hint not in text, hint


def test_prompt_version_and_cross_prompt_has_no_candidates():
    assert PROMPT_VERSION == "v19"
    assert "Judge EVERY candidate" in SYSTEM_B and "candidate" not in SYSTEM_B_CROSS.lower()
    assert "Candidates found by statistics" in user_b({}, None, [], "tabular", candidates=[])


def test_field_candidates_cover_each_kind_once(beers):
    prof = structural_profile(beers)
    ibu = kinds(field_candidates(beers, "ibu", prof["fields"]["ibu"], "B3"))
    assert ibu["missing"].values == ["N/A"] and ibu["missing"].count == 4 and ibu["missing"].id.startswith("B3-C")
    oz = field_candidates(beers, "ounces", prof["fields"]["ounces"], "B2")
    units = {c.values[0][-3:]: c for c in oz if c.kind == "unit"}
    assert set(units) == {" oz", "oz.", "OZ."}  # one candidate per way of writing the unit
    values = [v for c in oz for v in c.values]
    assert len(values) == len(set(values))  # a value is asked about once


def test_accepted_candidates_get_python_selectors_that_verify(beers):
    prof = structural_profile(beers)
    cands = field_candidates(beers, "ibu", prof["fields"]["ibu"], "B3")
    res = FMResult(data={"judgements": [{"candidate": cands[0].id, "is_issue": True, "issue_type": None,
                                         "explanation": "placeholder", "confidence": 0.9}], "issues": []},
                   raw_text="", schema_valid=True)
    issue = _judged(res, cands)[0]
    assert issue.issue_type == "disguised_missing"  # the suggested type when the FM gives none
    verify(beers, issue)
    assert issue.status == "verified" and len(issue.cells) == 4
    rejected = FMResult(data={"judgements": [{"candidate": cands[0].id, "is_issue": False, "issue_type": None,
                                              "explanation": "", "confidence": 0.2}], "issues": []},
                        raw_text="", schema_valid=True)
    assert _judged(rejected, cands) == []


def test_dependency_candidate_selects_the_violating_value(beers):
    deps = dataset_candidates(beers, structural_profile(beers))
    city = next(c for c in deps if c.kind == "dependency" and c.field == "city")
    assert city.selector["kind"] == "dependency_violation" and city.selector["other_field"] == "brewery_id"
    assert run_selector(beers, city.selector) == [("6", "city")]  # 'Gary IN' where brewery 8 is 'Gary'


def test_pattern_selector(beers):
    sel = {"kind": "pattern_in", "field": "ounces", "values": ["9.9 A."], "pattern": None, "min": None, "max": None,
           "other_field": None, "op": None, "key_fields": [], "include_empty": False}
    assert run_selector(beers, sel) == [("4", "ounces")]


def test_detect_v7_with_demo_model(beers, tmp_path):
    client = make_client(ModelSpec("fake", "fake", "fake"), log_path=tmp_path / "log.jsonl")
    client.dataset = beers
    res = detect(beers, client)
    stages = [c.stage for c in res.calls]
    assert stages[0] == "A" and "B:deps" in stages and all(c.schema_valid for c in res.calls)
    flagged = res.flagged_cells()
    assert ("1", "ibu") in flagged and ("6", "city") in flagged and ("4", "ounces") in flagged
    assert ("1", "ounces") not in flagged  # the most common way of writing the unit is not an error (demo rule)
    assert all(i.status == "verified" for i in res.issues if i.id.startswith(("B", "D")) and "-C" in i.id or i.id.startswith("D"))


def test_judged_schema_is_strict():
    def strict(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"])
            for v in node.values():
                strict(v)
        elif isinstance(node, list):
            for v in node:
                strict(v)
    strict(JUDGED_ISSUES)
    json.dumps(JUDGED_ISSUES)


def test_majority_fix_for_dependency_violations(beers):
    from fmclean.detect import Issue
    from fmclean.recommend import recommend
    sel = {"kind": "dependency_violation", "field": "city", "other_field": "brewery_id", "pattern": None, "values": [],
           "min": None, "max": None, "op": None, "key_fields": [], "include_empty": False}
    issue = Issue("D1", "cross_field_violation", sel, "", ["6:city"], 0.9, "fm")
    verify(beers, issue)
    rec = recommend(beers, issue, client=None)  # no model needed
    assert rec.call is None and rec.action.op == "map_values"
    assert rec.action.cell_values == {"6:city": "Gary"}
    assert rec.preview == [{"id": "6:city", "before": "Gary IN", "after": "Gary", "changed": True}]


def test_empty_values_filled_from_dependencies(tmp_path):
    from fmclean.detect import Issue
    from fmclean.recommend import recommend
    p = tmp_path / "b.csv"
    rows = ["7,OR", "7,OR", "7,", "8,IN", "8,IN", "9,WI", "9,WI", "9,WI", "9,", "10,", "10,CO"]
    p.write_text("brewery_id,state\n" + "\n".join(rows) + "\n")
    ds = load(p)
    deps = dataset_candidates(ds, structural_profile(ds))
    d = next(c for c in deps if c.field == "state")
    assert d.suggested_type == "missing_value" and d.count == 2  # brewery 10 has one value only: no majority
    issue = Issue(d.id, "missing_value", d.selector, "", d.evidence_ids, 0.9, "fm")
    verify(ds, issue)
    assert sorted(issue.cells) == [("3", "state"), ("9", "state")]
    rec = recommend(ds, issue, client=None)
    assert rec.preview == [{"id": "3:state", "before": "", "after": "OR", "changed": True},
                           {"id": "9:state", "before": "", "after": "WI", "changed": True}]


def test_form_check_counts_forms():
    from fmclean.candidates import form_check
    beers = {"units": [{"unit": "oz.", "count": 102}, {"unit": "ounce", "count": 82}, {"unit": "oz", "count": 81}],
             "n_plain_numbers": 15}
    movies = {"units": [{"unit": "min", "count": 283}, {"unit": "hr.", "count": 2}], "n_plain_numbers": 0}
    abv = {"units": [{"unit": "%", "count": 85}], "n_plain_numbers": 210}
    assert form_check(beers)[0] and form_check(abv)[0]
    assert not form_check(movies)[0] and "convention is 'min'" in form_check(movies)[1]
    assert form_check({}) == (False, "")


def _csv(tmp_path, name, header, rows):
    p = tmp_path / name
    p.write_text("\n".join([header] + rows) + "\n", encoding="utf-8")
    return load(p, id_column="id")


def test_thousands_separators_are_one_form_and_a_candidate(tmp_path):
    counts = ["66,807", "10,446", "310", "1,605", "254,756", "21", "92,919", "1,828", "442", "100,280"]
    ds = _csv(tmp_path, "m.csv", "id,rating_count", [f"{i},\"{c}\"" for i, c in enumerate(counts, start=1)])
    prof = structural_profile(ds)["fields"]["rating_count"]
    assert prof["types"]["dominant"] == "number_with_separator" and prof["types"]["n_off_type"] == 0
    cands = kinds(field_candidates(ds, "rating_count", prof, "B2"))
    assert "off_type" not in cands  # numbers under 1,000 have nothing to separate
    assert sorted(cands["separator"].values) == sorted(c for c in counts if "," in c)


def test_broken_encoding_is_a_candidate(tmp_path):
    names = ["Friedrich L̦sel", "Gerald Voli̬re", "Ana Garc�a", "JosÃ© Silva",
             "Anna Smith", "Lena Müller", "José Silva", "Ming Li"]
    ds = _csv(tmp_path, "a.csv", "id,author", [f"{i},{n}" for i, n in enumerate(names, start=1)])
    prof = structural_profile(ds)["fields"]["author"]
    enc = kinds(field_candidates(ds, "author", prof, "B2"))["encoding"]
    assert set(enc.values) == set(names[:4])  # proper accents (Müller, José) are not broken


def test_varied_dependent_may_break_more_often(tmp_path):
    # four sources per flight; one source disagrees on the arrival time of most flights (25% of values)
    rows, i = [], 0
    for f in range(8):
        for s in range(4):
            i += 1
            arr = f"{f + 1}:00" if (s or f in (0, 6, 7)) else f"{f + 1}:15"
            rows.append(f"{i},src{s},F{f},{arr},{'yes' if (s or f > 4) else 'no'}")
    ds = _csv(tmp_path, "f.csv", "id,src,flight,arrival,ontime", rows)
    from fmclean.structure import dependencies
    pairs = {(d["determinant"], d["dependent"]): d["violation_rate"] for d in dependencies(ds)}
    assert 0.15 < pairs[("flight", "arrival")] <= 0.25  # varied dependent: kept
    assert ("flight", "ontime") not in pairs  # skewed yes/no dependent: no extra room
    assert ("flight", "arrival") not in {(d["determinant"], d["dependent"])
                                         for d in dependencies(ds, loose_rate=0.0)}


def test_issue_on_a_field_written_one_way_everywhere_is_dropped(tmp_path):
    from fmclean.detect import Issue
    ds = _csv(tmp_path, "h.csv", "id,address_2,score", [f"{i},empty,{90 + i % 5}%" for i in range(1, 13)])
    sel = {"kind": "value_in", "field": "address_2", "values": ["empty"]}
    issue = verify(ds, Issue(id="B1-1", issue_type="disguised_missing", selector=sel, explanation="",
                             evidence_ids=["1:address_2"], confidence=0.9, source="fm"))
    assert issue.status == "dropped" and "convention" in issue.drop_reason


def test_model_proposed_dependencies_are_checked_against_the_data(tmp_path):
    """v15: the FM proposes 'A determines B' from meaning; only what the data supports is kept."""
    from fmclean.detect import detect
    from fmclean.fm.client import ModelSpec, make_client
    from fmclean.recommend import recommend
    # flight -> time: 4 flights, several sources each, one source disagrees each time (a real dependency,
    # broken more often than the statistics allow). flight -> gate: no majority anywhere (not supported).
    rows = []
    for f, t in [("F1", "7:10"), ("F2", "8:20"), ("F3", "9:30"), ("F4", "10:40")]:
        rows += [(f, t, "s1", f"G{len(rows)}"), (f, t, "s2", f"G{len(rows) + 1}"), (f, "0:00", "s3", f"G{len(rows) + 2}")]
    ds = _csv(tmp_path, "f.csv", "id,flight,time,src,gate", [f"{n},{','.join(r)}" for n, r in enumerate(rows, 1)])
    spec = ModelSpec("demo", "fake", "fake", params={"propose": [
        {"determinant": "flight", "dependent": "time", "reason": "a flight has one scheduled time", "confidence": 0.9},
        {"determinant": "flight", "dependent": "gate", "reason": "made up", "confidence": 0.5},
        {"determinant": "flight", "dependent": "nope", "reason": "made up", "confidence": 0.5}]})
    client = make_client(spec, cache_dir=tmp_path / "c", log_path=tmp_path / "l")
    client.dataset = ds
    res = detect(ds, client)
    assert any(c.stage == "B:propose" for c in res.calls)
    [kept] = [i for i in res.verified if i.id.startswith("P")]
    assert kept.selector["other_field"] == "flight" and len(kept.cells) == 4
    fix = recommend(ds, kept, client)  # the majority value per flight, computed by rules
    assert fix.call is None and set(fix.action.cell_values.values()) == {"7:10", "8:20", "9:30", "10:40"}
    reasons = {i.selector["field"]: i.drop_reason for i in res.dropped if i.id.startswith("P")}
    assert "clear majority" in reasons["gate"] and "do not exist" in reasons["nope"]
    without = detect(ds, client, propose_dependencies=False)
    assert not any(c.stage == "B:propose" for c in without.calls)


def test_a_proposal_already_found_by_the_statistics_is_not_repeated():
    from fmclean.detect import Issue, proposed_dependencies
    from fmclean.fm.client import FMResult
    from fmclean.records import Dataset
    ds = Dataset(name="d", kind="tabular", records={str(i): {} for i in range(6)},
                 cells={**{(str(i), "a"): "x" for i in range(6)}, **{(str(i), "b"): "1" if i else "2" for i in range(6)}})
    res = FMResult(data={"dependencies": [{"determinant": "a", "dependent": "b", "reason": "r", "confidence": 1}]},
                   raw_text="", schema_valid=True)
    assert proposed_dependencies(ds, res, {("a", "b")}) == ([], [])


def test_labelled_examples_outrank_the_field_profile():
    """v19: when labelled examples are given, the prompt says to follow them over the field profile."""
    from fmclean.fm.prompts import _examples
    assert _examples(None) == ""
    text = _examples([{"value": "12.0 oz.", "verdict": "error", "corrected": "12"}])
    assert "disagree with the field profile" in text and "follow the examples" in text
