"""The evaluation datasets: how to load each one and which record ids belong to each split."""
from __future__ import annotations

import csv
from pathlib import Path

from fmclean.loaders import load
from fmclean.records import Dataset

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
KNOWLEDGE = ROOT / "knowledge"

# openFDA reports have ~70 fields, most of them codes or FDA-added enrichment. The study uses
# these 10, which carry the messy, human-entered information (and keep labelling feasible).
OPENFDA_FIELDS = [
    "patient.patientonsetage",
    "patient.patientonsetageunit",
    "patient.patientsex",
    "patient.patientweight",
    "patient.drug[].medicinalproduct",
    "patient.drug[].activesubstance.activesubstancename",
    "patient.drug[].drugdosagetext",
    "patient.drug[].drugindication",
    "patient.drug[].drugstartdate",
    "patient.reaction[].reactionmeddrapt",
]

# Raha benchmark (github.com/BigDaMa/raha, Apache-2.0): dirty/clean pairs, so every error is known.
# Record ids are row numbers (1-based) in both files; columns are matched by position (headers differ).
RAHA = DATA / "raw/raha"
BENCHMARKS = {"hospital": "hospital", "flights": "flights", "beers": "beers", "rayyan": "rayyan",
              "movies": "movies_1"}
# Benchmarks left out of reported results and means (still runnable with --datasets; rows stay in the runs CSVs).
EXCLUDED = {"rayyan": "its clean file reverses day and month in the changed dates and uses conventions the data "
                      "never shows, so a cleaner without labels can reach at most F1 0.19 "
                      "(eval/results/rayyan_audit.md)"}

SPECS = {
    **{name: dict(path=RAHA / d / "dirty.csv", clean=RAHA / d / "clean.csv", kind="tabular", gold="benchmark")
       for name, d in BENCHMARKS.items()},
    # Hospital as nested JSON records (scripts/make_benchmark_json.py); same rows, so it shares Hospital's split.
    "hospital_json": dict(path=DATA / "benchmark/hospital_dirty.json", clean=DATA / "benchmark/hospital_clean.json",
                          kind="json", gold="benchmark", split_of="hospital", opts=dict(id_key="index")),
    # openFDA scored for category grouping only (eval/grouping.py: FDA's harmonised generic names), no detection.
    # Its "dev" also takes openFDA's unused "rest" records (dev alone has too few variant spellings); test
    # stays untouched.
    "openfda_grouping": dict(path=DATA / "raw/openfda_events.json", kind="json", gold="grouping",
                             knowledge="openfda.md", split_of="openfda", dev_splits=("dev", "rest"),
                             opts=dict(records_key="results", id_key="safetyreportid", keep_fields=OPENFDA_FIELDS)),
    "petnames": dict(path=DATA / "raw/PetNames.tsv", kind="tabular", gold="labels", knowledge="petnames.md"),
    "openfda": dict(path=DATA / "raw/openfda_events.json", kind="json", gold="labels", knowledge="openfda.md",
                    opts=dict(records_key="results", id_key="safetyreportid", keep_fields=OPENFDA_FIELDS)),
    "injected_csv": dict(path=DATA / "injected/vet_visits_dirty.csv", kind="tabular", gold="injected",
                         knowledge="vet_visits.md",
                         opts=dict(id_column="visit_id")),
    "injected_json": dict(path=DATA / "injected/vet_visits_dirty.json", kind="json", gold="injected",
                          knowledge="vet_visits.md",
                          opts=dict(id_key="visit_id")),
    "debug": dict(path=DATA / "injected/debug_dirty.csv", kind="tabular", gold="injected", knowledge="vet_visits.md",
                  opts=dict(id_column="visit_id")),
}


def load_knowledge(name: str) -> str | None:
    """The dataset's source documentation (knowledge/<file>.md), or None."""
    fname = SPECS[name].get("knowledge")
    return (KNOWLEDGE / fname).read_text() if fname and (KNOWLEDGE / fname).exists() else None


def load_dataset(name: str) -> Dataset:
    spec = SPECS[name]
    ds = load(spec["path"], kind=spec["kind"], **spec.get("opts", {}))
    ds.name = name
    return ds


def load_clean(name: str) -> Dataset:
    """The clean version of a benchmark dataset, loaded exactly like the dirty one."""
    spec = SPECS[name]
    ds = load(spec["clean"], kind=spec["kind"], **spec.get("opts", {}))
    ds.name = f"{name}_clean"
    return ds


def split_ids(name: str, split: str) -> list[str]:
    """Record ids of a split ("dev", "test", "rest"). Injected datasets have no splits: all records."""
    path = DATA / "splits" / f"{SPECS[name].get('split_of', name)}.csv"
    if not path.exists():
        if SPECS[name]["gold"] == "injected":
            return load_dataset(name).record_ids
        raise FileNotFoundError(f"{path} missing: run scripts/make_splits.py")
    wanted = set(SPECS[name].get("dev_splits", ("dev",))) if split == "dev" else {split}
    with path.open() as fh:
        return [r["record_id"] for r in csv.DictReader(fh) if r["split"] in wanted]


def load_split(name: str, split: str = "dev") -> Dataset:
    ds = load_dataset(name)
    if SPECS[name]["gold"] == "injected":
        return ds
    return ds.subset(split_ids(name, split), name=f"{name}_{split}")
