"""Few-shot demonstrations for the evaluation (after Narayan et al. 2022), from labelled records OUTSIDE the
evaluation sample: the "rest" split of a benchmark (records in neither dev nor test), with the benchmark's
clean values as the corrections. The dev and test records are never used as demonstrations.

Narayan et al. use k labelled examples per task; Baran asks the user to label 20 tuples. This is the same
setting: a small labelled sample is assumed, which the zero-shot runs do not need.
"""
from __future__ import annotations

import random

from eval.datasets import SPECS, load_dataset, split_ids
from eval.score import UNTYPED, benchmark_diff, benchmark_type
from fmclean.examples import Example, Examples
from fmclean.profile import as_text
from fmclean.records import field_of

POOL = 40  # demonstrations kept per field and verdict; Examples.for_field picks k of them


def available(name: str) -> bool:
    """Few-shot needs a dirty/clean benchmark with records outside dev and test."""
    if SPECS[name]["gold"] != "benchmark":
        return False
    try:
        return bool(split_ids(name, "rest"))
    except FileNotFoundError:
        return False


def benchmark_examples(name: str, seed: int = 795) -> Examples:
    if not available(name):
        raise ValueError(f"{name}: no labelled records outside the evaluation sample")
    rest = set(split_ids(name, "rest"))
    diff = benchmark_diff(name)
    ds = load_dataset(name)
    errors: dict[str, list[Example]] = {}
    correct: dict[str, list[Example]] = {}
    for key, v in ds.cells.items():
        if key[0] not in rest or isinstance(v, (list, dict)):
            continue
        f = field_of(key[1])
        if key in diff:
            dirty, clean = diff[key]
            t = benchmark_type(dirty, clean)
            errors.setdefault(f, []).append(Example(f, dirty, "error", clean, None if t == UNTYPED else t))
        elif as_text(v).strip():
            correct.setdefault(f, []).append(Example(f, as_text(v), "correct"))
    out = Examples()
    rng = random.Random(seed)
    for group in (errors, correct):
        for f, exs in sorted(group.items()):
            rng.shuffle(exs)
            for e in exs[:POOL]:
                out.add(e)
    return out
