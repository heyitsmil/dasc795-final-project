"""scripts.analyze_gaps --tag reads every run folder whose name starts with the tag (offline, no model calls)."""
import json

from scripts import analyze_gaps


def test_tagged_runs_finds_configurations_and_datasets(tmp_path, monkeypatch):
    for folder, cfg, name in [("v_test_k32_a", "model-a_(few-shot_32)", "beers"),
                              ("v_test_k32_a", "model-a_(few-shot_32)", "hospital"),
                              ("v_test_k32fix_b", "model-b_(fix_only)", "beers"),
                              ("other_tag", "model-c", "beers")]:
        p = tmp_path / folder / cfg / name
        p.mkdir(parents=True)
        (p / "run0.json").write_text(json.dumps({"row": {}, "changes": []}))
    monkeypatch.setattr(analyze_gaps, "RUNS", tmp_path)
    runs = analyze_gaps.tagged_runs("v_test")
    assert set(runs) == {"model-a (few-shot 32)", "model-b (fix only)"}
    assert set(runs["model-a (few-shot 32)"]) == {"beers", "hospital"}
    assert analyze_gaps.run_file("model-b (fix only)", "beers", runs) == {"row": {}, "changes": []}
    assert analyze_gaps.run_file("model-b (fix only)", "movies", runs) is None
