"""Shared test setup: model calls made by the tests go to a temporary log, not to logs/fm_calls.jsonl."""
import os
import tempfile

os.environ["FMCLEAN_CALL_LOG"] = os.path.join(tempfile.mkdtemp(prefix="fmclean-tests-"), "fm_calls.jsonl")
