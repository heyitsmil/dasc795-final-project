"""The whole pipeline, offline: no API keys or network (the demo model stands in for the FM)."""
import csv
import json

import pytest

from eval.inject import inject, make_clean, write
from eval.score import score
from fmclean.actions import Action, apply, export, preview
from fmclean.baseline import detect_rules
from fmclean.detect import Issue, detect, verify
from fmclean.fm.client import ModelSpec, make_client
from fmclean.loaders import load
from fmclean.records import RECORD_PATH
from fmclean.selectors import SelectorError, run_selector

NULLS = {"pattern": None, "values": [], "min": None, "max": None, "other_field": None, "op": None,
         "key_fields": [], "include_empty": False}


def sel(**kw):
    return {**NULLS, **kw}


@pytest.fixture
def pets(tmp_path):
    p = tmp_path / "pets.csv"
    p.write_text("Kind of pet,Age,Breed\nDog,5,Beagle\ndog,5ish,Beagle \nCat,unknown,\nDog,250,Lab\nDog,5,Beagle\n")
    return load(p)


@pytest.fixture
def visits(tmp_path):
    data = [{"id": "a", "pet": {"age": 3, "w": "4.5"}, "dates": {"start": "20240105", "end": "20240101"},
             "drug": [{"name": "ASPIRIN."}, {"name": "ASPIRIN"}]},
            {"id": "b", "pet": {"age": 4, "w": 5.0}, "dates": {"start": "20240101", "end": "20240102"},
             "drug": [{"name": "UNK"}]}]
    p = tmp_path / "v.json"
    p.write_text(json.dumps(data))
    return load(p, id_key="id")


def test_tabular_loader(pets):
    assert pets.kind == "tabular" and list(pets.records) == ["1", "2", "3", "4", "5"]
    assert list(pets.fields) == ["kind_of_pet", "age", "breed"]
    assert pets.cells[("2", "breed")] == "Beagle "  # whitespace preserved
    assert pets.labels["kind_of_pet"] == "Kind of pet"


def test_json_loader_paths_and_types(visits):
    assert visits.cells[("a", "drug[0].name")] == "ASPIRIN."
    assert visits.cells[("a", "pet.w")] == "4.5" and visits.cells[("b", "pet.w")] == 5.0
    assert "drug[].name" in visits.fields


def test_html_and_text_loaders(tmp_path):
    h = tmp_path / "t.html"
    h.write_text("<table><tr><th>Name</th><th>Age</th></tr><tr><td>Max</td><td>3</td></tr></table>")
    assert load(h).cells[("1", "name")] == "Max"
    h2 = tmp_path / "p.html"
    h2.write_text("<p>Hello &amp; welcome</p><ul><li>Item <b>one</b></li></ul>")
    assert load(h2).cells[("2", "text")] == "Item <b>one</b>"
    t = tmp_path / "x.txt"
    t.write_text("line one\n\n line two \n")
    assert load(t).cells[("2", "text")] == " line two "


def test_selectors(pets, visits):
    assert run_selector(pets, sel(kind="value_in", field="kind_of_pet", values=["dog"])) == [("2", "kind_of_pet")]
    assert run_selector(pets, sel(kind="regex_match", field="breed", pattern=r"\s$")) == [("2", "breed")]
    assert run_selector(pets, sel(kind="range_outside", field="age", max=30)) == [("4", "age")]
    assert {k[0] for k in run_selector(pets, sel(kind="non_numeric", field="age"))} == {"2", "3"}
    assert run_selector(pets, sel(kind="null_like", field="age")) == [("3", "age")]
    assert run_selector(pets, sel(kind="duplicate_records", key_fields=["kind_of_pet", "age", "breed"])) == [("5", RECORD_PATH)]
    assert run_selector(visits, sel(kind="json_type", field="pet.w", values=["string"])) == [("a", "pet.w")]
    assert run_selector(visits, sel(kind="compare_fields", field="dates.end", other_field="dates.start", op="<")) == [("a", "dates.end")]
    with pytest.raises(SelectorError):
        run_selector(pets, sel(kind="regex_match", field="nope", pattern="x"))


def test_verify_drops_hallucinated_and_unmatched(pets):
    good = Issue("1", "outlier", sel(kind="range_outside", field="age", max=30), "", ["4:age"], 0.9, "fm")
    fake_id = Issue("2", "outlier", sel(kind="range_outside", field="age", max=30), "", ["99:age"], 0.9, "fm")
    unmatched = Issue("3", "outlier", sel(kind="range_outside", field="age", max=30), "", ["1:age"], 0.9, "fm")
    none = Issue("4", "outlier", sel(kind="range_outside", field="age", max=1000), "", ["4:age"], 0.9, "fm")
    assert verify(pets, good).status == "verified" and good.cells == [("4", "age")]
    assert "hallucinated" in verify(pets, fake_id).drop_reason
    assert "not matched" in verify(pets, unmatched).drop_reason
    assert "no cells" in verify(pets, none).drop_reason


def test_actions_preview_apply_export(pets, visits, tmp_path):
    cells = [("2", "kind_of_pet")]
    act = Action("map_values", mapping=[{"from": "dog", "to": "Dog"}])
    assert preview(pets, cells, act)[0]["after"] == "Dog"
    new, log = apply(pets, [("i1", cells, act), ("i2", [("5", RECORD_PATH)], Action("drop_records"))])
    assert new.cells[("2", "kind_of_pet")] == "Dog" and pets.cells[("2", "kind_of_pet")] == "dog"  # original intact
    assert "5" not in new.records and log.dropped_records == {"5"}
    out = export(new, tmp_path / "clean.csv")
    assert list(csv.reader(out.open()))[2][0] == "Dog"
    new2, _ = apply(visits, [("i3", [("a", "drug[0].name")], Action("regex_replace", pattern=r"\.$", replacement=""))])
    data = json.loads(export(new2, tmp_path / "clean.json").read_text())
    assert data[0]["drug"][0]["name"] == "ASPIRIN" and data[0]["pet"]["age"] == 3


def test_score():
    gold = {("1", "a"): {"typo_variant"}, ("2", "a"): {"outlier"}}
    pred = {("1", "a"): {"typo_variant"}, ("3", "a"): {"outlier"}}
    s = score(pred, gold)
    assert (s["precision"], s["recall"], s["f1"], s["type_accuracy"]) == (0.5, 0.5, 0.5, 1.0)


@pytest.mark.parametrize("fmt", ["csv", "json"])
def test_injector_gold_matches_written_data(tmp_path, fmt):
    recs, gold = inject(make_clean(80, seed=1), rate=0.1, seed=5, fmt=fmt, min_per_type=1)
    write(recs, gold, tmp_path / f"d.{fmt}", tmp_path / "g.csv", fmt)
    ds = load(tmp_path / f"d.{fmt}", **({"id_column": "visit_id"} if fmt == "csv" else {"id_key": "visit_id"}))
    for g in gold:
        key = (g["record_id"], g["path"])
        if g["path"] == RECORD_PATH:
            assert g["record_id"] in ds.records
        elif g["dirty"] is None:  # missing key
            assert key not in ds.cells
        else:
            assert str(ds.cells[key]) == str(g["dirty"])
    assert len({g["issue_type"] for g in gold}) >= 12


def test_fake_pipeline_end_to_end(pets, tmp_path):
    client = make_client(ModelSpec("fake", "fake", "fake", {"hallucinate": True}),
                         cache_dir=tmp_path / "c", log_path=tmp_path / "log.jsonl")
    client.dataset = pets
    res = detect(pets, client)
    assert res.calls[0].stage == "A" and all(c.schema_valid for c in res.calls)
    assert res.verified and any("hallucinated" in (i.drop_reason or "") for i in res.dropped)
    assert (tmp_path / "log.jsonl").read_text().count("\n") == len(res.calls)
    rules = detect_rules(pets)
    # everything the rules find, plus what the statistics add ("5ish" is not a number; row 5 repeats row 1)
    assert set(rules.flagged_cells()) <= set(res.flagged_cells())
    assert set(res.flagged_cells()) - set(rules.flagged_cells()) == {("2", "age"), ("5", "*")}


def test_knowledge_reaches_every_stage():
    from fmclean.fm import prompts
    k = "801 means years"
    assert k in prompts.user_a("d", "json", 1, [], k)
    assert k in prompts.user_b({"field": "x"}, None, [], "json", k)
    assert k in prompts.user_b_cross([], [], [], "json", k)
    assert k in prompts.user_c({}, None, [], 0, k)
    assert "<knowledge>" not in prompts.user_b({"field": "x"}, None, [], "json", None)


def test_feedback_summary_and_diff():
    from fmclean.feedback import Feedback, action_diff
    fb = Feedback()
    fb.add("accepted", "breed", "typo_variant")
    fb.add("comment", "breed", "", "Keep mixed breeds as their own category")
    fb.add("rejected", "age", "outlier", "puppies can be 0")
    text = fb.summarize("breed")
    assert text.index("Keep mixed breeds") < text.index("accepted")  # own words first, focus field first
    assert "puppies can be 0" in text
    rec = Action("map_values", mapping=[{"from": "Lab", "to": "Lab"}])
    fin = Action("map_values", mapping=[{"from": "Lab", "to": "Labrador Retriever"}])
    assert "Labrador Retriever" in action_diff(rec, fin)


def test_feedback_reaches_prompts():
    from fmclean.fm import prompts
    fb = "- [breed] comment; analyst said: \"Lab means Labrador\""
    assert "Lab means Labrador" in prompts.user_b({"field": "x"}, None, [], "csv", None, fb)
    assert "Lab means Labrador" in prompts.user_c({}, None, [], 0, None, fb)
    assert "Lab means Labrador" in prompts.user_s1("Breed", None, 1, [], 1, None, fb)
    assert "Lab means Labrador" in prompts.user_s2("Breed", [], [], "Unknown", [], None, fb)


def test_standardize_with_fake(tmp_path):
    from fmclean.standardize import apply_plan, candidate_fields, map_all, propose
    p = tmp_path / "b.csv"
    rows = ["Beagle"] * 6 + ["beagle"] * 2 + ["Beagel", "Golden Retriever", "Golden Retriever", "Golden retriever ",
                                               "golden retriever mix", "Poodle", "Poodle", "Poodle", "Name"]
    p.write_text("id,breed,name\n" + "\n".join(f"{i},{b},N{i}" for i, b in enumerate(rows)))
    ds = load(p, id_column="id")
    assert [c["field"] for c in candidate_fields(ds)] == ["breed"]  # unique names are not categories
    client = make_client(ModelSpec("fake", "fake", "fake"), log_path=tmp_path / "l.jsonl")
    client.dataset = ds
    plan = map_all(ds, propose(ds, "breed", client), client)
    assert plan.applicable and not plan.problems
    assert plan.mapping["beagle"] == plan.mapping["Beagel"] == "Beagle"
    assert plan.mapping["Golden retriever "] == "Golden Retriever"
    assert plan.mapping["golden retriever mix"] == "Golden Retriever"
    new, _ = apply_plan(ds, plan)
    assert new.cells[("8", "breed_standardized")] == "Beagle" and new.cells[("8", "breed")] == "Beagel"
    replaced, log = apply_plan(ds, plan, "replace")
    assert replaced.cells[("8", "breed")] == "Beagle" and log


def test_standardize_recovery_metric():
    from eval.grouping import cluster_scores
    truth = {("1", "b"): "Dog", ("2", "b"): "Dog", ("3", "b"): "Dog", ("4", "b"): "Cat", ("5", "b"): None}
    altered = {("2", "b"): "typo_variant", ("3", "b"): "synonym_variant"}
    pred = {("1", "b"): "Dog", ("2", "b"): "Dog", ("3", "b"): "Unknown", ("4", "b"): "Cat", ("5", "b"): "Unknown"}
    s = cluster_scores(pred, truth, "Unknown", altered)
    assert s["recovery_typo_variant"] == 1.0 and s["recovery_synonym_variant"] == 0.0 and s["recovery"] == 0.5
    assert s["unknown_rate"] == 1.0


def test_accuracy_counts_true_negatives():
    gold = {("1", "a"): {"x"}, ("2", "a"): {"x"}}
    s = score({("1", "a"): {"x"}, ("3", "a"): {"x"}}, gold, n_cells=10)
    assert s["accuracy"] == 0.8  # 10 values: 1 false alarm, 1 miss
    assert score({}, gold, n_cells=100)["accuracy"] == 0.98 and score({}, gold)["accuracy"] is None


def test_grouping_correct_penalises_merging_and_unknown():
    from eval.grouping import grouping_correct
    truth = {("1", "d"): "A", ("2", "d"): "A", ("3", "d"): "B", ("4", "d"): "B"}
    assert grouping_correct({("1", "d"): "a", ("2", "d"): "a", ("3", "d"): "b", ("4", "d"): "b"}, truth, "U") == (4, 4)
    merged = {c: "a" for c in truth}  # different drugs in one category: only the majority group counts
    assert grouping_correct(merged, truth, "U")[0] == 2
    assert grouping_correct({c: "U" for c in truth}, truth, "U")[0] == 0


def test_a_fix_that_empties_real_values_is_not_offered():
    from fmclean.actions import Action, preview
    from fmclean.recommend import emptied_values
    from fmclean.records import Dataset
    ds = Dataset(name="d", kind="tabular", records={"1": {}, "2": {}, "3": {}},
                 cells={("1", "n"): "296,307", ("2", "n"): "N/A", ("3", "n"): "4,425"})
    cells = list(ds.cells)
    broken = Action(op="regex_replace", pattern=r"^.*$", replacement="")  # matches the whole value
    assert emptied_values(preview(ds, cells, broken), broken) == ["296,307", "4,425"]
    good = Action(op="regex_replace", pattern=",", replacement="")
    assert emptied_values(preview(ds, cells, good), good) == []
    assert emptied_values(preview(ds, cells, Action(op="set_null")), Action(op="set_null")) == []
    meant = Action(op="map_values", mapping=[{"from": "296,307", "to": None}])
    assert emptied_values(preview(ds, cells, meant), meant) == []  # an explicit mapping to empty is intended
    placeholder = Action(op="extract_number")  # 'N/A' has no number: emptying a placeholder is fine
    assert emptied_values(preview(ds, [("2", "n")], placeholder), placeholder) == []


def test_recommend_drops_a_fix_that_empties_values(tmp_path):
    import json
    from fmclean.detect import Issue
    from fmclean.fm.client import FMClient, ModelSpec
    from fmclean.recommend import recommend
    from fmclean.records import Dataset

    class Broken(FMClient):
        def _call(self, system, user, schema, schema_name):
            return {"text": json.dumps({"op": "regex_replace", "mapping": [], "pattern": "^[0-9,]+$", "replacement": "",
                                        "case": None, "explanation": "remove separators", "risk": "low"})}

    ds = Dataset(name="d", kind="tabular", records={"1": {}}, cells={("1", "n"): "296,307"})
    issue = Issue("B1-C1", "format_inconsistency", {"kind": "value_in", "field": "n", "values": ["296,307"]}, "",
                  ["1:n"], 0.9, "fm", status="verified", cells=[("1", "n")])
    rec = recommend(ds, issue, Broken(ModelSpec("b", "anthropic", "b"), cache_dir=tmp_path, log_path=tmp_path / "l"))
    assert rec.action is None and "would empty 1 value" in rec.error and "296,307" in rec.error


def test_map_all_splits_a_cut_off_batch(tmp_path):
    """A mapping answer cut off at the output limit is asked again in halves, so no value is left unmapped."""
    import json as _json
    from fmclean.fm.client import FMResult
    from fmclean.standardize import Plan, map_all
    words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet",
             "kilo", "lima", "mike", "november", "oscar", "papa", "quebec", "romeo", "sierra", "tango",
             "uniform", "victor", "whiskey", "xray"]
    p = tmp_path / "w.csv"
    p.write_text("id,weight\n" + "\n".join(f"{i},kg {w}" for i, w in enumerate(words)))
    ds = load(p, id_column="id")
    client = make_client(ModelSpec("fake", "fake", "fake"), log_path=tmp_path / "l.jsonl")
    client.dataset = ds
    real = client.complete_json

    def cut_off_long_lists(system, user, schema, schema_name="", **kw):
        if schema_name == "category_mapping" and len(_json.loads(user.rsplit("):\n", 1)[1])) > 8:
            return FMResult(data=None, raw_text='{"mappings": [', schema_valid=False, stop_reason="MAX_TOKENS")
        return real(system, user, schema, schema_name=schema_name, **kw)

    client.complete_json = cut_off_long_lists
    plan = Plan("weight", "Weight", True, "", [{"name": "kg", "description": ""}], [], "Unknown")
    plan = map_all(ds, plan, client, batch_size=24)
    assert not plan.problems  # nothing left unmapped
    assert all(plan.mapping[f"kg {w}"] == "kg" for w in words)
    assert len(plan.calls) == 7  # 24 cut off -> 12, 12 cut off -> 6, 6, 6, 6


def _words_setup(tmp_path):
    words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet",
             "kilo", "lima", "mike", "november", "oscar", "papa", "quebec", "romeo", "sierra", "tango",
             "uniform", "victor", "whiskey", "xray"]
    p = tmp_path / "w.csv"
    p.write_text("id,weight\n" + "\n".join(f"{i},kg {w}" for i, w in enumerate(words)))
    ds = load(p, id_column="id")
    client = make_client(ModelSpec("fake", "fake", "fake"), log_path=tmp_path / "l.jsonl")
    client.dataset = ds
    return words, ds, client


def test_map_all_stops_on_a_provider_error_and_maps_the_rest_later(tmp_path):
    """A provider error (e.g. a spending cap) stops mapping at once, without splitting or retrying; mapping
    only the unmapped values later fills them in and keeps the mappings already made."""
    from fmclean.fm.client import FMResult
    from fmclean.standardize import Plan, map_all
    words, ds, client = _words_setup(tmp_path)
    real = client.complete_json
    state = {"calls": 0, "cap": True}

    def capped(system, user, schema, schema_name="", **kw):
        if schema_name == "category_mapping":
            state["calls"] += 1
            if state["cap"] and state["calls"] > 1:
                return FMResult(data=None, raw_text="", schema_valid=False, error="429 spending cap")
        return real(system, user, schema, schema_name=schema_name, **kw)

    client.complete_json = capped
    plan = Plan("weight", "Weight", True, "", [{"name": "kg", "description": ""}], [], "Unknown")
    plan = map_all(ds, plan, client, batch_size=8)
    assert state["calls"] == 2  # first batch answered, second refused, nothing more sent
    assert plan.error == "429 spending cap"
    assert len(plan.unmapped) == 16 and any("could not be sent" in p for p in plan.problems)
    first = {v: plan.mapping[v] for v in plan.mapping if plan.mapping[v] == "kg"}
    assert len(first) == 8

    state["cap"] = False
    todo = [v for v, c in plan.mapping.items() if c == "Unknown" and not plan.confidence.get(v)]
    plan = map_all(ds, plan, client, batch_size=8, only=todo)
    assert plan.error is None and not plan.unmapped and not plan.problems
    assert all(plan.mapping[f"kg {w}"] == "kg" for w in words)
    assert state["calls"] == 2 + 2  # only the 16 leftovers were sent
