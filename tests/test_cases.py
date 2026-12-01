"""Case extraction for the slides (offline, demo model)."""
from eval.extract_cases import detection_cases, grouping_cases, to_markdown
from fmclean.fm.client import ModelSpec

FAKE = ModelSpec("fake", "fake", "fake")


def test_detection_cases_report_found_and_missed_errors():
    rows = detection_cases("hospital", ["type", "score", "no_such_field"], FAKE)
    by = {r["field"]: r for r in rows}
    assert by["type"]["found"] and by["type"]["before"] != by["type"]["correct"]
    assert by["type"]["matches_correct"] in (True, False) and by["type"]["action"]
    assert "found" in by["score"]  # a real error, found or reported as missed
    assert by["no_such_field"]["note"]


def test_grouping_cases_and_markdown():
    grp = grouping_cases("openfda_grouping", "patient.drug[].medicinalproduct", ["EVOLOCUMAB"], FAKE)
    assert grp[0]["raw_names"] and set(grp[0]["fm_category"]) == set(grp[0]["raw_names"])
    md = to_markdown("fake", detection_cases("beers", ["ibu"], FAKE), grp)
    assert "| ibu |" in md and "EVOLOCUMAB" in md
