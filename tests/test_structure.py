"""Structural profiling (fmclean/structure.py): offline, tables and nested JSON."""
import json

import pytest

from fmclean.loaders import load
from fmclean.structure import (dependencies, duplicate_records, missing_profile, pattern, pattern_profile,
                               scope_of, structural_profile, type_profile, uniqueness_profile, unit_of, value_types,
                               variant_profile)


@pytest.fixture
def beers(tmp_path):
    rows = ["id,ounces,abv,ibu,brewery_id,city,state",
            "1,12.0 oz,0.05,N/A,7,Bend,OR", "2,12.0 oz.,0.066,N/A,7,Bend,OR", "3,16.0 ounce,0.071,35,7,Bend,OR",
            "4,12.0 OZ.,0.09%,40,8,Gary,IN", "5,12,0.075,N/A,8,Gary,IN", "6,12.0 oz,0.077,50,8,Gary IN,IN",
            "7,16.0 oz.,0.065,60,9,Hayward,WI", "8,12.0 oz,0.07,N/A,9,Hayward,WI", "9,12.0 oz,0.07,N/A,9,Hayward,WI",
            "10,12.0 oz,0.06,55,9,Hayward,WI"]
    p = tmp_path / "beers.csv"
    p.write_text("\n".join(rows) + "\n")
    return load(p, id_column="id")


@pytest.fixture
def reports(tmp_path):
    def rep(rid, sex, drugs):
        return {"id": rid, "patient": {"sex": sex, "drug": [{"name": n, "substance": s} for n, s in drugs]}}
    data = [rep("a", "1", [("PROLIA", "DENOSUMAB"), ("REPATHA", "EVOLOCUMAB")]),
            rep("b", "2", [("PROLIA", "DENOSUMAB")]),
            rep("c", "1", [("REPATHA", "EVOLOCUMAB"), ("PROLIA", "DENOSUMAB")]),
            rep("d", "2", [("REPATHA", "EVOLOCUMAB"), ("AMBIEN", "ZOLPIDEM")]),
            rep("e", "1", [("AMBIEN", "ZOLPIDEM"), ("PROLIA", "DENOSUMB")]),  # a misspelt substance
            rep("f", "2", [("AMBIEN", "ZOLPIDEM"), ("REPATHA", "EVOLOCUMAB")])]
    p = tmp_path / "r.json"
    p.write_text(json.dumps(data))
    return load(p, id_key="id")


def test_value_types_units_and_patterns():
    assert value_types("12.0 oz.") == {"number_with_unit"} and unit_of("12.0 oz.") == "oz."
    assert unit_of("0.05%") == "%" and unit_of("$5") == "$" and unit_of("12") is None
    assert value_types("379,998") == {"number_with_separator"}
    assert {"date", "integer"} <= value_types("20240105") and value_types("4/2/15") == {"date"}
    assert value_types("7:10 a.m.") == {"time"} and value_types("yes") == {"boolean"}
    assert value_types("1 hr. 39 min.") == {"text"}
    assert pattern("12.0 OZ.") == "9.9 A." and pattern("12.0 oz.") == "9.9 a." and pattern("San Diego CA") == "Aa Aa A"
    assert pattern("Déjà Vu") == "Aa Aa"  # accents are letters
    assert "~" in pattern("G̩riatrie") and "~" in pattern("Paliativn�_")  # broken encodings stay visible
    assert pattern(" 12 ").startswith("⟨")


def test_type_profile_measures_types_and_units(beers):
    t = type_profile(beers, "ounces")
    assert t["dominant"] == "number_with_unit" and t["off_type"][0]["value"] == "12"
    units = {u["unit"]: u["count"] for u in t["units"]}
    assert units == {"oz": 5, "oz.": 2, "ounce": 1, "OZ.": 1}  # the unit written four ways
    abv = type_profile(beers, "abv")
    assert abv["dominant"] == "number" and abv["off_type"][0]["value"] == "0.09%"
    assert type_profile(beers, "ibu")["n_values"] == 5  # "N/A" is a placeholder, not a value


def test_pattern_profile_coverage_and_minorities(beers):
    p = pattern_profile(beers, "city")
    assert p["top"][0]["pattern"] == "Aa" and p["n_patterns"] == 2
    assert p["patterns_for_95_percent"] == 2
    q = pattern_profile(beers, "ounces", minority_share=0.15)
    assert any(m["pattern"] == "9.9 A." for m in q["minority"])


def test_missing_profile_finds_disguised_missing(tmp_path, beers):
    m = missing_profile(beers, "ibu")
    assert m["candidates"][0]["value"] == "N/A" and m["candidates"][0]["count"] == 5
    assert "placeholder word" in m["candidates"][0]["reasons"]
    p = tmp_path / "h.csv"
    p.write_text("score,sample\n" + "\n".join(["98,12", "empty,0", "97,0", "empty,30", "95,999", "90,999", "100,15"]) + "\n")
    h = load(p)
    reasons = {c["value"]: c["reasons"] for c in missing_profile(h, "score")["candidates"]}
    assert reasons == {"empty": ["repeated word in a field of type integer"]}  # a word in a number field
    sentinels = {c["value"] for c in missing_profile(h, "sample")["candidates"]}
    assert sentinels == {"0", "999"}  # repeated at the edges of the range


def test_variant_profile_pairs_typos_with_common_values(tmp_path):
    p = tmp_path / "h.csv"
    rows = ["birmingham,yes"] * 6 + ["birmingxam,yxs", "birminghxm,yes", "dothan,no", "dothan,no", "dothan,no", "dothxn,xo"]
    p.write_text("city,emergency\n" + "\n".join(rows) + "\n")
    h = load(p)
    v = {x["value"]: x["closest"] for x in variant_profile(h, "city")["variants"]}
    assert v == {"birmingxam": "birmingham", "birminghxm": "birmingham", "dothxn": "dothan"}
    assert variant_profile(h, "emergency")["variants"][0]["closest"] == "yes"
    assert missing_profile(h, "emergency")["candidates"] == []  # a typo of "yes" is not a missing value


def test_units_are_one_short_token(tmp_path):
    assert unit_of("100 hospital circle") is None and unit_of("50 patients") == "patients"


def test_uniqueness_flags_repeats_in_nearly_unique_fields(tmp_path):
    p = tmp_path / "ids.csv"
    p.write_text("code,name\n" + "\n".join(f"{i},n{i}" for i in range(30)) + "\n7,n7b\n")
    u = uniqueness_profile(load(p), "code")
    assert u["nearly_unique"] and u["repeated"][0] == {"value": "7", "count": 2, "examples": ["8:code", "31:code"]}


def test_dependencies_find_violations_with_majority(beers):
    deps = dependencies(beers)
    city = next(d for d in deps if d["determinant"] == "brewery_id" and d["dependent"] == "city")
    assert city["values_to_change"] == 1 and city["groups"] == 3
    v = city["violations"][0]
    assert v["when"] == "8" and v["majority"] == "Gary" and v["other"] == [{"value": "Gary IN", "id": "6:city"}]
    assert not any(d["dependent"] == "state" and d["determinant"] == "brewery_id" for d in deps)  # holds exactly


def test_dependencies_respect_json_array_scope(reports):
    assert scope_of("patient.drug[].name") == "patient.drug[]" and scope_of("patient.sex") == ""
    deps = dependencies(reports)
    d = next(d for d in deps if d["determinant"] == "patient.drug[].name")
    assert d["dependent"] == "patient.drug[].substance"  # checked within each drug, not across the report
    assert d["violations"][0]["other"] == [{"value": "DENOSUMB", "id": "e:patient.drug[1].substance"}]
    assert all(scope_of(x["determinant"]) == scope_of(x["dependent"]) for x in deps)


def test_duplicate_records_ignore_id_fields(beers):
    d = duplicate_records(beers)
    assert "id" in d["ignored_fields"]
    assert d["n_groups"] == 1 and d["groups"][0]["records"] == ["8", "9"]


def test_json_missing_keys_and_full_profile(tmp_path):
    p = tmp_path / "k.json"
    p.write_text(json.dumps([{"id": "a", "w": 1}, {"id": "b"}, {"id": "c", "w": 2}]))
    ds = load(p, id_key="id")
    m = missing_profile(ds, "w")
    assert m["n_records_missing_key"] == 1 and m["records_missing_key"] == ["b"]
    prof = structural_profile(ds)
    assert set(prof["fields"]["w"]) == {"types", "patterns", "variants", "missing", "uniqueness"}
    assert prof["kind"] == "json" and "dependencies" in prof and "duplicate_records" in prof
