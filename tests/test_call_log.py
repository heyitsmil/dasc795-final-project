"""Model calls made by the tests must not be written to the project's call log."""
from pathlib import Path

from fmclean.fm.client import ModelSpec, make_client


def test_calls_go_to_the_log_set_in_the_environment(tmp_path, monkeypatch):
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("FMCLEAN_CALL_LOG", str(log))
    client = make_client(ModelSpec("fake", "fake", "fake"), cache_dir=tmp_path / "cache")
    assert client.log_path == log
    assert Path("logs/fm_calls.jsonl").resolve() != client.log_path.resolve()
