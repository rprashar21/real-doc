"""Checks for app/rag/pipeline.py. Run from the repo root:

    .venv/bin/python -m tests.rag

Temporary folders only. The LLM is a fake, so nothing is spent. Needs the
all-MiniLM-L6-v2 model in the local cache (same as the embedding tests).
"""

import json
import shutil
import tempfile
from pathlib import Path

from app.ingestion.vector_store import get_collection
from app.logging_utils import RunLog
from app.rag.pipeline import NOT_FOUND, answer_question, ingest_session

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
STEPS_INGEST = ["1_scan", "2_load", "3_clean", "4_chunk", "5_embed", "6_store"]
STEPS_ASK = ["7_retrieve", "8_prompt", "9_answer"]


class FakeLlm:
    """Records what it was sent and returns a canned answer."""

    def __init__(self):
        self.calls = []

    def __call__(self, instructions, user_text, model):
        self.calls.append((instructions, user_text, model))
        return "fake answer [1]", {"input_tokens": 10, "output_tokens": 3}


def _setup(tmp, files=("sample_policy.md",)):
    uploads = Path(tmp) / "uploads"
    uploads.mkdir()
    for name in files:
        shutil.copy2(FIXTURES / name, uploads / name)
    collection = get_collection(path=Path(tmp) / "db", name="rag_test")
    return uploads, collection, Path(tmp) / "manifest.json"


def _ingest(tmp, uploads, collection, manifest, log_name="ingest.jsonl"):
    log = RunLog(path=Path(tmp) / log_name, kind="ingest")
    result = ingest_session(uploads, collection, manifest, log)
    return result, log


def test_ingest_logs_every_step_in_order():
    with tempfile.TemporaryDirectory() as tmp:
        uploads, collection, manifest = _setup(tmp)
        result, log = _ingest(tmp, uploads, collection, manifest)
        assert [r["step"] for r in log.records] == STEPS_INGEST
        assert result["chunks_stored"] > 0
        assert log.records[3]["details"]["chunks"] == result["chunks_stored"]
        assert log.records[4]["details"]["dimensions"] == 384


def test_second_ingest_stores_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        uploads, collection, manifest = _setup(tmp)
        _ingest(tmp, uploads, collection, manifest)
        result, log = _ingest(tmp, uploads, collection, manifest)
        assert result["chunks_stored"] == 0
        assert log.records[0]["details"]["unchanged"] == ["sample_policy.md"]


def test_log_file_has_one_json_line_per_step():
    with tempfile.TemporaryDirectory() as tmp:
        uploads, collection, manifest = _setup(tmp)
        _ingest(tmp, uploads, collection, manifest)
        lines = (Path(tmp) / "ingest.jsonl").read_text().splitlines()
        assert [json.loads(line)["step"] for line in lines] == STEPS_INGEST


def test_question_sends_only_retrieved_text_to_llm():
    with tempfile.TemporaryDirectory() as tmp:
        uploads, collection, manifest = _setup(tmp)
        _ingest(tmp, uploads, collection, manifest)
        llm, log = FakeLlm(), RunLog(kind="question")
        out = answer_question("How much can I spend on a hotel per night?", collection, log, llm, "fake-model")
        assert [r["step"] for r in log.records] == STEPS_ASK
        assert out["sent_to_llm"] and out["answer"] == "fake answer [1]"
        _, user_text, model = llm.calls[0]
        assert model == "fake-model"
        assert "180 dollars per night" in user_text  # the hotel passage reached the model
        assert "[1] (sample_policy.md" in user_text  # numbered and labelled for citation
        assert log.records[2]["details"]["input_tokens"] == 10


def test_weak_match_skips_the_llm():
    with tempfile.TemporaryDirectory() as tmp:
        uploads, collection, manifest = _setup(tmp)
        _ingest(tmp, uploads, collection, manifest)
        llm, log = FakeLlm(), RunLog(kind="question")
        out = answer_question("zzqx blorf wibble", collection, log, llm, "fake-model", score_floor=0.99)
        assert out["answer"] == NOT_FOUND and not out["sent_to_llm"]
        assert llm.calls == []
        assert log.records[1]["details"]["sent_to_llm"] is False


def test_question_on_empty_collection_does_not_crash():
    with tempfile.TemporaryDirectory() as tmp:
        collection = get_collection(path=Path(tmp) / "db", name="rag_test")
        llm, log = FakeLlm(), RunLog(kind="question")
        out = answer_question("anything?", collection, log, llm, "fake-model")
        assert out["answer"] == NOT_FOUND and llm.calls == []


def test_removed_file_leaves_no_chunks():
    with tempfile.TemporaryDirectory() as tmp:
        uploads, collection, manifest = _setup(tmp, ("sample_policy.md", "sample_financial.md"))
        _ingest(tmp, uploads, collection, manifest)
        (uploads / "sample_financial.md").unlink()
        _, log = _ingest(tmp, uploads, collection, manifest)
        assert log.records[0]["details"]["deleted"] == ["sample_financial.md"]
        keys = {m["doc_key"] for m in collection.get(include=["metadatas"])["metadatas"]}
        assert keys == {"sample_policy.md"}


def test_failing_step_is_logged_with_error():
    log = RunLog(kind="x")
    try:
        with log.step("boom"):
            raise ValueError("nope")
    except ValueError:
        pass
    assert "ValueError" in log.records[0]["error"]
