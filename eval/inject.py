"""Error injection: clean records in, dirty records + exact ground truth out.

Every injected error is logged as (record_id, path, issue_type, clean_value, dirty_value), so
precision and recall are exact. The same clean table is written as CSV and as nested JSON;
JSON gets extra JSON-only errors (numbers stored as strings, missing keys, renamed keys).

The clean source is a synthetic veterinary-visits table generated with a fixed seed (no real
people). Any other clean table can be used by giving its records and a FIELD_TYPES mapping.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import random
from pathlib import Path

CLINICS = ["Norfolk Animal Hospital", "Chesapeake Pet Care", "Virginia Beach Vet Clinic"]
BREEDS = {
    "Dog": ["Golden Retriever", "Labrador Retriever", "Beagle", "German Shepherd", "Dachshund", "Mixed breed"],
    "Cat": ["Domestic Shorthair", "Siamese", "Maine Coon", "Persian", "Mixed breed"],
    "Rabbit": ["Holland Lop", "Netherland Dwarf", "Mixed breed"],
    "Bird": ["Budgerigar", "Cockatiel", "Parrot"],
}
WEIGHT = {"Dog": (4, 40), "Cat": (3, 7), "Rabbit": (1, 3), "Bird": (0.03, 0.5)}
LIFESPAN = {"Dog": 15, "Cat": 18, "Rabbit": 10, "Bird": 12}
NAMES = ["Bella", "Max", "Luna", "Charlie", "Lucy", "Cooper", "Daisy", "Milo", "Sadie", "Oliver", "Rosie", "Bear",
         "Lily", "Teddy", "Molly", "Winston", "Pepper", "Ziggy", "Hazel", "Olive", "Murphy", "Nala", "Gus", "Penny"]
STATES = {"VA": "Virginia", "NC": "North Carolina", "MD": "Maryland"}
# Common real-world aliases: recognising these needs knowledge of meaning, not string similarity.
ALIASES = {
    "species": {"Dog": ["Canine", "Puppy", "Doggo"], "Cat": ["Feline", "Kitty", "Kitten"], "Rabbit": ["Bunny"],
                "Bird": ["Avian", "Budgie"]},
    "breed": {"Labrador Retriever": ["Lab", "Labrador"], "Golden Retriever": ["Golden", "Goldie"],
              "German Shepherd": ["GSD", "Alsatian"], "Dachshund": ["Doxie", "Wiener dog", "Sausage dog"],
              "Domestic Shorthair": ["DSH", "Short-haired cat"], "Maine Coon": ["Coon cat"],
              "Budgerigar": ["Budgie", "Parakeet"], "Cockatiel": ["Tiel"], "Mixed breed": ["Mutt", "Mongrel", "Mix"],
              "Netherland Dwarf": ["Dwarf rabbit"], "Holland Lop": ["Lop"], "Persian": ["Persian longhair"]},
    "clinic": {"Norfolk Animal Hospital": ["Norfolk Animal Hosp.", "NAH"],
               "Chesapeake Pet Care": ["Ches. Pet Care", "Chesapeake PC"],
               "Virginia Beach Vet Clinic": ["VB Vet Clinic", "Virginia Beach Veterinary Clinic"]},
    "state": {"VA": ["Va.", "Virg."], "NC": ["N.C.", "N. Carolina"], "MD": ["Md.", "Maryl."]},
}

# flat field -> (type, nested JSON path)
FIELD_TYPES = {
    "visit_id": ("id", "visit_id"),
    "clinic": ("category", "clinic"),
    "species": ("category", "pet.species"),
    "breed": ("category", "pet.breed"),
    "pet_name": ("name", "pet.name"),
    "age_years": ("int", "pet.age_years"),
    "weight_kg": ("float", "pet.weight_kg"),
    "visit_date": ("date", "dates.visit"),
    "discharge_date": ("date_after", "dates.discharge"),
    "owner_phone": ("phone", "owner.phone"),
    "state": ("state", "owner.state"),
    "fee_usd": ("money", "billing.fee_usd"),
}


def make_clean(n: int, seed: int = 795) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        sp = rng.choices(list(BREEDS), weights=[50, 35, 8, 7])[0]
        lo, hi = WEIGHT[sp]
        visit = dt.date(2024, 1, 1) + dt.timedelta(days=rng.randrange(365))
        st = rng.choices(list(STATES), weights=[70, 20, 10])[0]
        rows.append({
            "visit_id": f"V{i:04d}",
            "clinic": rng.choice(CLINICS),
            "species": sp,
            "breed": rng.choice(BREEDS[sp]),
            "pet_name": rng.choice(NAMES),
            "age_years": rng.randint(0, LIFESPAN[sp]),
            "weight_kg": round(rng.uniform(lo, hi), 2 if sp == "Bird" else 1),
            "visit_date": visit.isoformat(),
            "discharge_date": (visit + dt.timedelta(days=rng.choice([0, 0, 0, 1, 2, 3]))).isoformat(),
            "owner_phone": f"({rng.choice(['757', '804', '919', '410'])}) 555-{rng.randrange(10000):04d}",
            "state": st,
            "fee_usd": round(rng.uniform(45, 400), 2),
        })
    return rows


# ------------------------------------------------------------------ error generators
def _typo(s: str, rng: random.Random) -> str:
    if len(s) < 3:
        return s + s[-1]
    i = rng.randrange(1, len(s) - 1)
    return rng.choice([s[:i] + s[i + 1:], s[:i] + s[i] + s[i:], s[:i] + s[i + 1] + s[i] + s[i + 2:]])


def _date_fmt(iso: str, rng: random.Random) -> str:
    d = dt.date.fromisoformat(iso)
    return rng.choice([d.strftime("%m/%d/%Y"), d.strftime("%d %b %Y"), d.strftime("%Y%m%d")])


def generators(ftype: str, row: dict, field: str) -> list[tuple[str, callable]]:
    """Applicable (issue_type, fn(value, rng) -> dirty value) pairs for a field type."""
    g: list[tuple[str, callable]] = []
    if ftype == "category":
        g += [("typo_variant", lambda v, r: _typo(v, r)),
              ("whitespace_or_case", lambda v, r: r.choice([v.lower(), v.upper(), v + " ", " " + v])),
              ("disguised_missing", lambda v, r: r.choice(["Unknown", "N/A", "-"]))]
        if ALIASES.get(field, {}).get(row[field]):
            g.append(("synonym_variant", lambda v, r: r.choice(ALIASES[field][v])))
        if field == "species":
            g.append(("invalid_domain_value", lambda v, r: r.choice(["Dragon", "Robot", "Car"])))
            g.append(("misplaced_value", lambda v, r: r.choice(["Beagle", "Siamese", "Holland Lop"])))
    elif ftype == "name":
        g += [("whitespace_or_case", lambda v, r: r.choice([v.lower(), v.upper(), v + "  "])),
              ("multiple_values", lambda v, r: f"{v}, {r.choice(NAMES)}"),
              ("disguised_missing", lambda v, r: r.choice(["N/A", "unknown"]))]
    elif ftype == "int":
        g += [("outlier", lambda v, r: r.choice([150, 230, 1000])),
              ("unit_inconsistency", lambda v, r: f"{max(int(v), 1) * 12} months"),
              ("imprecise_value", lambda v, r: r.choice([f"about {v}", f"{v}ish", f"{v}?"])),
              ("disguised_missing", lambda v, r: r.choice([-1, 999]))]
    elif ftype == "float":
        g += [("outlier", lambda v, r: round(float(v) * 100, 1)),
              ("unit_inconsistency", lambda v, r: f"{round(float(v) * 2.20462, 1)} lb"),
              ("type_mismatch", lambda v, r: r.choice(["heavy", "light", "normal"])),
              ("disguised_missing", lambda v, r: 0)]
    elif ftype == "date":
        g += [("format_inconsistency", lambda v, r: _date_fmt(v, r)),
              ("disguised_missing", lambda v, r: r.choice(["1900-01-01", "0000-00-00"]))]
    elif ftype == "date_after":
        g += [("format_inconsistency", lambda v, r: _date_fmt(v, r)),
              ("cross_field_violation",
               lambda v, r: (dt.date.fromisoformat(row["visit_date"]) - dt.timedelta(days=r.randint(3, 40))).isoformat())]
    elif ftype == "phone":
        g += [("format_inconsistency", lambda v, r: r.choice([v.replace("(", "").replace(") ", "-"),
                                                             "".join(c for c in v if c.isdigit()),
                                                             v.replace("(", "").replace(") ", ".").replace("-", ".")])),
              ("disguised_missing", lambda v, r: r.choice(["000-000-0000", "(000) 000-0000"]))]
    elif ftype == "state":
        g += [("format_inconsistency", lambda v, r: STATES[v]),
              ("synonym_variant", lambda v, r: r.choice(ALIASES["state"][v])),
              ("whitespace_or_case", lambda v, r: r.choice([v.lower(), v + " "])),
              ("invalid_domain_value", lambda v, r: r.choice(["XX", "ZZ"]))]
    elif ftype == "money":
        g += [("format_inconsistency", lambda v, r: f"${v:.2f}"),
              ("outlier", lambda v, r: round(float(v) * 1000, 2)),
              ("disguised_missing", lambda v, r: -1)]
    if ftype not in ("id",):
        g.append(("missing_value", lambda v, r: ""))
    return g


def inject(clean: list[dict], rate: float, seed: int, fmt: str, min_per_type: int = 0,
           n_duplicates: int = 3) -> tuple[list[dict], list[dict]]:
    """Returns (dirty records, gold). fmt "csv" -> flat string records; "json" -> nested records.
    min_per_type: guarantee each issue type appears at least this often (for the debug set)."""
    rng = random.Random(seed)
    rows = [dict(r) for r in clean]
    gold: list[dict] = []
    fields = [f for f, (t, _) in FIELD_TYPES.items() if t != "id"]
    cells = [(i, f) for i in range(len(rows)) for f in fields]
    rng.shuffle(cells)
    n_target = int(rate * len(cells))

    applied: dict[tuple[int, str], tuple[str, object]] = {}
    by_type: dict[str, int] = {}
    json_only = ["type_mismatch_json", "missing_key", "renamed_key"] if fmt == "json" else []

    def apply_one(i: int, f: str, wanted: str | None = None) -> bool:
        if (i, f) in applied:
            return False
        options = generators(FIELD_TYPES[f][0], rows[i], f)
        if fmt == "json":
            if FIELD_TYPES[f][0] in ("int", "float", "money"):
                options.append(("type_mismatch_json", lambda v, r: str(v)))
            options.append(("missing_key", lambda v, r: None))
            if f == "weight_kg":
                options.append(("renamed_key", lambda v, r: v))
            options = [o for o in options if o[0] != "missing_value"]  # JSON: missing = absent key
        if wanted:
            options = [o for o in options if o[0] == wanted]
            if not options:
                return False
        # empty/absent values are offered for every field; down-weight so they don't dominate
        weights = [0.3 if k in ("missing_value", "missing_key") else 1.0 for k, _ in options]
        kind, fn = rng.choices(options, weights=weights)[0]
        applied[(i, f)] = (kind, fn(rows[i][f], rng))
        by_type[kind] = by_type.get(kind, 0) + 1
        return True

    if min_per_type:
        all_types = {k for f in fields for k, _ in generators(FIELD_TYPES[f][0], rows[0], f)} | set(json_only)
        if fmt == "json":
            all_types.discard("missing_value")
        for t in sorted(all_types):
            for _ in range(min_per_type):
                for i, f in cells:
                    if apply_one(i, f, t):
                        break
    for i, f in cells:
        if len(applied) >= n_target:
            break
        apply_one(i, f)

    out = []
    for i, row in enumerate(rows):
        rid = row["visit_id"]
        rec_errors = {f: applied[(i, f)] for f in fields if (i, f) in applied}
        if fmt == "csv":
            flat = {f: ("" if row[f] is None else str(row[f])) for f in FIELD_TYPES}
            for f, (kind, dirty) in rec_errors.items():
                flat[f] = str(dirty)
                gold.append({"record_id": rid, "path": f, "issue_type": kind, "clean": row[f], "dirty": dirty})
            out.append(flat)
        else:
            nested: dict = {}
            for f, (_, path) in FIELD_TYPES.items():
                kind, dirty = rec_errors.get(f, (None, row[f]))
                if kind == "missing_key":
                    gold.append({"record_id": rid, "path": path, "issue_type": "missing_value", "clean": row[f], "dirty": None})
                    continue
                if kind == "renamed_key":
                    path = path.replace("weight_kg", "weight")
                    gold.append({"record_id": rid, "path": path, "issue_type": "structural_inconsistency",
                                 "clean": row[f], "dirty": dirty})
                elif kind:
                    t = "type_mismatch" if kind == "type_mismatch_json" else kind
                    gold.append({"record_id": rid, "path": path, "issue_type": t, "clean": row[f], "dirty": dirty})
                node = nested
                parts = path.split(".")
                for p in parts[:-1]:
                    node = node.setdefault(p, {})
                node[parts[-1]] = dirty
            out.append(nested)

    for k in range(n_duplicates):  # same visit entered twice under a new id
        src = rng.randrange(len(out))
        dup = json.loads(json.dumps(out[src]))
        new_id = f"V{len(out) + 1:04d}"
        dup["visit_id"] = new_id
        out.append(dup)
        src_id = out[src]["visit_id"]
        gold += [{**g, "record_id": new_id} for g in gold if g["record_id"] == src_id and g["path"] != "*"]
        gold.append({"record_id": new_id, "path": "*", "issue_type": "duplicate_record",
                     "clean": None, "dirty": f"duplicate of {src_id}"})
    return out, gold


def write(records: list[dict], gold: list[dict], data_path: Path, gold_path: Path, fmt: str) -> None:
    data_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "csv":
        with data_path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(FIELD_TYPES))
            w.writeheader()
            w.writerows(records)
    else:
        data_path.write_text(json.dumps(records, indent=1))
    with gold_path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["record_id", "path", "issue_type", "clean", "dirty"])
        w.writeheader()
        w.writerows(gold)
