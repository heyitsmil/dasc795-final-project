"""Evaluation data with existing ground truth: Raha benchmarks, Hospital-JSON, openFDA grouping, check sheets (offline)."""
import csv
import json
import sys
from pathlib import Path

import pytest

from eval import datasets
from eval.datasets import load_split, split_ids
from eval.grouping import GROUPING_FIELDS, evaluate_grouping, silver_truth, variant_kind
from eval.score import UNTYPED, benchmark_diff, benchmark_gold, benchmark_type, load_gold, score
from fmclean.fm.client import ModelSpec, make_client
from fmclean.loaders import load

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import make_benchmark_json  # noqa: E402
import make_splits  # noqa: E402


@pytest.fixture
def tiny_benchmark(tmp_path, monkeypatch):
    """A dirty/clean pair with different headers, a quoted value, a whitespace-only difference."""
    (tmp_path / "dirty.csv").write_text('id,city,note\n1,"Norfolk, VA",ok\n2,Richmnd,a  b\n3,,x\n')
    (tmp_path / "clean.csv").write_text('ID,City,Note\n1,"Norfolk, VA",ok\n2,Richmond,a b\n3,Hampton,x\n')
    name = f"tiny_{tmp_path.name}"
    monkeypatch.setitem(datasets.SPECS, name, dict(path=tmp_path / "dirty.csv", clean=tmp_path / "clean.csv",
                                                   kind="tabular", gold="benchmark"))
    return name


def test_benchmark_gold_compares_cells_by_position_and_keeps_whitespace(tiny_benchmark):
    diff = benchmark_diff(tiny_benchmark)
    assert diff == {("2", "city"): ("Richmnd", "Richmond"), ("2", "note"): ("a  b", "a b"),
                    ("3", "city"): ("", "Hampton")}
    gold = benchmark_gold(tiny_benchmark)
    assert gold[("2", "note")] == {"whitespace_or_case"} and gold[("3", "city")] == {"missing_value"}
    assert gold[("2", "city")] == {UNTYPED}


def test_benchmark_types():
    assert benchmark_type("", "x") == "missing_value"
    assert benchmark_type(" Norfolk", "norfolk") == "whitespace_or_case"
    assert benchmark_type("12.0 oz", "12") == UNTYPED


def test_untyped_gold_counts_in_neither_recall_group():
    gold = {("1", "a"): {UNTYPED}, ("2", "a"): {"missing_value"}}
    s = score({("1", "a"): {"typo_variant"}}, gold)
    assert s["recall"] == 0.5 and s["recall_syntactic"] == 0.0 and s["recall_semantic"] is None
    assert s["type_accuracy"] is None  # the only true positive has no known type


def test_hospital_gold_is_split_and_matches_its_json_version():
    dev, test = load_gold("hospital", "dev"), load_gold("hospital", "test")
    assert dev and test and not {r for r, _ in dev} & {r for r, _ in test}
    assert {r for r, _ in dev} <= set(split_ids("hospital", "dev"))
    assert len(benchmark_gold("hospital")) == len(benchmark_gold("hospital_json")) == 509
    json_dev = load_gold("hospital_json", "dev")
    assert {r for r, _ in json_dev} == {r for r, _ in dev} and len(json_dev) == len(dev)
    assert load_split("hospital_json", "dev").record_ids == load_split("hospital", "dev").record_ids


def test_benchmark_splits_are_reproducible_and_stratified():
    rows = make_splits.split("hospital", 300, 600)
    counts = {s: sum(r["split"] == s for r in rows) for s in ("dev", "test", "rest")}
    assert counts == {"dev": 300, "test": 600, "rest": 100}
    assert {r["stratum"] for r in rows} == {"0", "1", "2+"}
    with (datasets.DATA / "splits" / "hospital.csv").open() as fh:
        assert [dict(r) for r in csv.DictReader(fh)] == rows  # the committed file is what the script writes


def test_hospital_json_converter(tmp_path):
    rec = make_benchmark_json.nest(["1", "x", "y"], ["index", "provider.name", "provider.address.city"])
    assert rec == {"index": "1", "provider": {"name": "x", "address": {"city": "y"}}}
    p = tmp_path / "h.csv"
    p.write_text("i,a\n1,p\n3,q\n")
    with pytest.raises(ValueError, match="row numbers"):
        make_benchmark_json.convert(p, ["index", "x.a"])
    with pytest.raises(ValueError, match="columns"):
        make_benchmark_json.convert(p, ["index"])
    ds = load(datasets.SPECS["hospital_json"]["path"], kind="json", id_key="index")
    assert len(ds.records) == 1000 and "provider.address.city" in ds.fields and "measure.score" in ds.fields


def _drug_ds(tmp_path, drugs_per_report):
    reports = [{"id": str(i), "patient": {"drug": drugs}} for i, drugs in enumerate(drugs_per_report, start=1)]
    p = tmp_path / "events.json"
    p.write_text(json.dumps(reports))
    return load(p, id_key="id", keep_fields=["patient.drug[].medicinalproduct"])


def test_openfda_silver_truth(tmp_path):
    g = lambda *names: {"openfda": {"generic_name": list(names)}}
    ds = _drug_ds(tmp_path, [
        [{"medicinalproduct": "PROLIA", **g("DENOSUMAB")}, {"medicinalproduct": "XGEVA", **g("DENOSUMAB")}],
        [{"medicinalproduct": "PROLIA", **g("DENOSUMAB")}, {"medicinalproduct": "Prolia ", **g("DENOSUMAB")}],
        [{"medicinalproduct": "PROLIAA", **g("DENOSUMAB")}, {"medicinalproduct": "COMBO", **g("A", "B")},
         {"medicinalproduct": "UNKNOWN DRUG"}],
    ])
    truth, altered = silver_truth("openfda_grouping", ds, "patient.drug[].medicinalproduct")
    assert set(truth.values()) == {"DENOSUMAB"} and len(truth) == 5  # combination and no-name entries skipped
    assert sorted(altered.values()) == ["synonym_variant", "typo_variant", "whitespace_or_case"]
    assert ("1", "patient.drug[0].medicinalproduct") not in altered  # PROLIA is the reference spelling
    assert variant_kind("XGEVA", "PROLIA") == "synonym_variant"


def test_openfda_grouping_is_scored_on_dev_plus_rest_without_detection():
    from eval.estimate import pipeline_calls
    from eval.run_selection import run_one
    assert set(split_ids("openfda_grouping", "dev")) == set(split_ids("openfda", "dev")) | set(split_ids("openfda", "rest"))
    assert split_ids("openfda_grouping", "test") == split_ids("openfda", "test")
    ds = load_split("openfda_grouping", "dev")
    client = make_client(ModelSpec("fake", "fake", "fake"))
    client.dataset = ds
    metrics, calls = evaluate_grouping("openfda_grouping", ds, client)
    assert calls and metrics["grouping_semantic"] is not None and 0 <= metrics["grouping_semantic"] <= 1
    row = run_one(ModelSpec("fake", "fake", "fake"), True, "openfda_grouping", ds, None, 0)
    assert "grouping_semantic" in row and "f1" not in row and "issues" not in row
    kinds = {k for k, _ in pipeline_calls("openfda_grouping", ds, True)}
    assert kinds == {"S1", "S2"}  # grouping calls only
    assert "openfda_grouping" in GROUPING_FIELDS


def test_selection_defaults_cover_both_formats_with_ground_truth():
    from eval.run_selection import DEFAULT_DATASETS, FORMAT
    assert {FORMAT[d] for d in DEFAULT_DATASETS} == {"tabular", "json"}
    assert "petnames" not in DEFAULT_DATASETS and "openfda" not in DEFAULT_DATASETS
    assert all(datasets.SPECS[d]["gold"] in ("benchmark", "injected", "grouping") for d in DEFAULT_DATASETS)


def test_run_one_on_a_benchmark_records_flagged_cells():
    from eval.run_selection import run_dir, run_one
    ds = load_split("hospital", "dev")
    row = run_one(ModelSpec("fake", "fake", "fake"), True, "hospital", ds, load_gold("hospital"), 0, grouping=False)
    assert row["recall"] >= 0 and row["format"] == "tabular"
    data = json.loads((run_dir("fake", "hospital") / "run0.json").read_text())
    assert data["dataset"] == "hospital_dev" and isinstance(data["flagged"], dict)


def test_check_sheet_union_blind_merge_and_precision(tmp_path):
    from eval.check_sheet import make, read_sheet, score_sheet
    ds = load_split("petnames", "dev")
    a, b, c = list(ds.cells)[:3]
    cid = lambda k: f"{k[0]}:{k[1]}"

    def run(cfg, k, cells, dataset="petnames_dev"):
        d = tmp_path / "runs" / cfg / "petnames"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"run{k}.json").write_text(json.dumps({"dataset": dataset, "flagged": {cid(x): ["t"] for x in cells}}))

    run("m1", 0, [a, b])
    run("m1", 1, [a])
    run("m2", 0, [b])
    run("m3", 0, [c], dataset="petnames_test")  # other split: ignored
    sheet, by = tmp_path / "check.csv", tmp_path / "by.csv"
    make("petnames", "dev", tmp_path / "runs", sheet, by)
    rows = read_sheet(sheet)
    assert set(rows) == {a, b} and all(r["correct"] == "" for r in rows.values())
    assert "m1" not in sheet.read_text() and "m2" not in sheet.read_text()  # blind
    # judge, then a new run adds a cell: earlier judgements are kept
    judged = read_sheet(sheet)
    judged[a]["correct"], judged[b]["correct"] = "yes", "no"
    with sheet.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(judged[a]))
        w.writeheader()
        w.writerows(judged.values())
    run("m2", 1, [c])
    make("petnames", "dev", tmp_path / "runs", sheet, by)
    rows = read_sheet(sheet)
    assert rows[a]["correct"] == "yes" and rows[b]["correct"] == "no" and rows[c]["correct"] == ""
    scores = {r["config"]: r for r in score_sheet("petnames", "dev", tmp_path / "runs", sheet)}
    assert scores["m1"]["precision"] == 0.5 and scores["m1"]["judged_share"] == 1.0
    assert scores["m2"]["precision"] == 0.0 and scores["m2"]["judged"] == 1 and scores["m2"]["flagged"] == 2
    assert "m3" not in scores


def test_rayyan_clean_dates_follow_one_parsing_rule():
    """scripts/audit_rayyan.py: the clean file's dates are the dirty text misread as YY/MM/DD (dev records)."""
    from eval.datasets import split_ids
    from scripts.audit_rayyan import audit, misparse
    assert misparse("1/1/13") == "1/13/01" and misparse("6/1/08") == "1/8/06"
    assert misparse("5/20/09") == "5/20/09" and misparse("1/1/71") == "1/1/71" and misparse("") == ""
    a = audit(set(split_ids("rayyan", "dev")))
    assert a["dates_explained"] == a["dates"] == 300 and a["dates_changed"] == 220 and a["minus_one_in_dirty"] == 0
