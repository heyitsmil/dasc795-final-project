"""Trusted sources: the FM says which source to trust for some entities; rule-based code checks it and applies it."""
from fmclean.authority import check, trusted_sources
from fmclean.fm.client import FMResult, ModelSpec, make_client
from fmclean.records import Dataset
from fmclean.structure import dependency_majorities


def _data():
    """15 items of maker A (ids 'A-n'), each reported by the maker's own source 'a' and by three others.
    Items 1-12: all but c3 are right. Items 13-15: c1 and c2 share the same wrong value; the maker is right.
    """
    rows = []
    for n in range(1, 16):
        right, wrong = f"v{n}", f"w{n}"
        vals = {"a": right, "c1": right, "c2": right, "c3": f"x{n}"} if n <= 12 else \
               {"a": right, "c1": wrong, "c2": wrong, "c3": f"x{n}"}
        rows += [(f"A-{n}", s, v) for s, v in vals.items()]
    cells = {}
    for i, (item, src, val) in enumerate(rows):
        cells.update({(str(i), "item"): item, (str(i), "src"): src, (str(i), "val"): val})
    return Dataset(name="d", kind="tabular", records={str(i): {} for i in range(len(rows))}, cells=cells)


def _proposal(rules, src="src", ent="item"):
    return FMResult(data={"source_field": src, "entity_field": ent, "rules": rules}, raw_text="", schema_valid=True)


def test_an_owner_source_is_accepted_and_beats_the_majority():
    ds = _data()
    acc, notes = check(ds, _proposal([{"sources": ["a", "zz"], "entity_pattern": "^A-", "reason": "maker's own site"}]),
                       [("item", "val")])
    assert acc is not None and acc.rules[0]["sources"] == ["a"] and acc.agreement > acc.baseline
    assert any("not in the data" in n for n in notes)
    plain = dependency_majorities(ds, "item", "val")
    trusted = dependency_majorities(ds, "item", "val", authority=acc.as_selector())
    c1_item13 = next(k for k, v in ds.cells.items() if v == "w13")
    assert c1_item13 not in plain  # the majority (w13) is wrong and is kept
    assert trusted[c1_item13] == "v13"  # the maker's own value wins
    assert trusted_sources(acc.as_selector(), "A-3") == {"a"} and trusted_sources(acc.as_selector(), "B-3") == set()


def test_an_unreliable_or_unusable_source_is_rejected():
    ds = _data()
    acc, notes = check(ds, _proposal([{"sources": ["c3"], "entity_pattern": ".*", "reason": "made up"}]),
                       [("item", "val")])
    assert acc is None and any("less than an ordinary source" in n for n in notes)
    for rules, ent, why in [([{"sources": ["zz"], "entity_pattern": ".*", "reason": ""}], "item", "no usable rule"),
                            ([{"sources": ["a"], "entity_pattern": "(", "reason": ""}], "item", "invalid pattern"),
                            ([{"sources": ["a"], "entity_pattern": ".*", "reason": ""}], "nope", "do not exist"),
                            ([], "item", "no usable rule")]:
        acc, notes = check(ds, _proposal(rules, ent=ent), [("item", "val")])
        assert acc is None and any(why in n for n in notes), (why, notes)
    assert check(ds, _proposal([], src=""), [("item", "val")]) == (None, ["no source field proposed"])


def test_detect_and_recommend_use_an_accepted_authority(tmp_path):
    from fmclean.detect import detect, to_json
    from fmclean.recommend import recommend
    ds = _data()
    spec = ModelSpec("demo", "fake", "fake", params={
        "propose": [{"determinant": "item", "dependent": "val", "reason": "one value per item", "confidence": 0.9}],
        "authority": {"source_field": "src", "entity_field": "item",
                      "rules": [{"sources": ["a"], "entity_pattern": "^A-", "reason": "the maker's own site"}]}})
    client = make_client(spec, cache_dir=tmp_path / "c", log_path=tmp_path / "l")
    client.dataset = ds
    res = detect(ds, client)
    assert any(c.stage == "B:authority" for c in res.calls) and res.authority["accepted"]
    [dep] = [i for i in res.verified if i.selector.get("kind") == "dependency_violation" and i.field == "val"]
    assert dep.selector["authority"]["source_field"] == "src"
    fix = recommend(ds, dep, client)
    assert fix.call is None and "trusted source" in fix.explanation
    assert {v for v in fix.action.cell_values.values()} >= {"v13", "v14", "v15"}
    assert '"authority"' in to_json(res)
    off = detect(ds, client, source_authority=False)
    assert not any(c.stage == "B:authority" for c in off.calls) and off.authority is None


def test_the_demo_model_trusts_no_source_and_no_call_without_dependencies(tmp_path):
    from fmclean.detect import detect
    ds = _data()
    client = make_client(ModelSpec("demo", "fake", "fake", params={"propose": [
        {"determinant": "item", "dependent": "val", "reason": "r", "confidence": 0.9}]}),
        cache_dir=tmp_path / "c", log_path=tmp_path / "l")
    client.dataset = ds
    res = detect(ds, client)
    assert res.authority["accepted"] is None and "no source field proposed" in res.authority["notes"]
    plain = make_client(ModelSpec("demo2", "fake", "fake"), cache_dir=tmp_path / "c2", log_path=tmp_path / "l2")
    plain.dataset = ds
    if not any(i.selector.get("kind") == "dependency_violation" for i in detect(ds, plain).issues):
        assert not any(c.stage == "B:authority" for c in detect(ds, plain).calls)
