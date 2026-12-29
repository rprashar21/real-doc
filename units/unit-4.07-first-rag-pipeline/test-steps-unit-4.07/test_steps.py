"""Checks for the learning copy. Run:
    .venv/bin/python units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/test_steps.py

Plain asserts, temp folders, fake LLM (no cost). Needs the all-MiniLM-L6-v2 model cached.
"""

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import ask, ingest  # noqa: E402
from step1_scan import make_plan  # noqa: E402
from step2_load import load_file  # noqa: E402
from step3_clean import clean_text  # noqa: E402
from step4_chunk import CHUNK_SIZE, chunk  # noqa: E402
from step8_prompt import NOT_FOUND, NOTE_MARKER, build_prompt  # noqa: E402
from step10_verify import verify_answer  # noqa: E402
from steplog import new_log  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures"
INGEST_STEPS = ["1_scan", "2_load", "3_clean", "4_chunk", "5_embed", "6_store"]


def fake_llm(instructions, user_text, model):
    fake_llm.calls.append(user_text)
    return "fake answer [1]", {"input_tokens": 1, "output_tokens": 1}


def make_session(tmp, files=("sample_policy.md",)):
    folder = Path(tmp)
    (folder / "uploads").mkdir()
    for name in files:
        shutil.copy2(FIXTURES / name, folder / "uploads" / name)
    return folder


# ---- one small test per step, no database and no model needed ----

def test_step1_plan_sorts_files_into_four_groups():
    current = {"a.md": "h1", "b.md": "h9", "d.md": "h4"}
    manifest = {"b.md": "h2", "c.md": "h3", "d.md": "h4"}
    plan = make_plan(current, manifest)
    assert plan == {"new": ["a.md"], "updated": ["b.md"], "unchanged": ["d.md"], "deleted": ["c.md"]}


def test_step2_load_markdown_gives_one_doc_with_labels():
    docs = load_file(FIXTURES / "sample_policy.md")
    assert len(docs) == 1
    assert docs[0]["meta"] == {"doc_key": "sample_policy.md", "doc_type": "md"}
    assert "180 dollars per night" in docs[0]["text"]


def test_step3_clean_fixes_ligature_spaces_and_blank_lines():
    assert clean_text("o\ufb03ce   rules\n\n\n\n\nend ") == "office rules\n\nend"


def test_step4_chunks_are_small_numbered_and_labelled_by_section():
    docs = load_file(FIXTURES / "sample_policy.md")
    chunks = chunk(docs)
    assert len(chunks) > 1
    for position, one_chunk in enumerate(chunks):
        assert len(one_chunk["text"]) <= CHUNK_SIZE
        assert one_chunk["meta"]["chunk_index"] == position  # 0, 1, 2 ... no gaps
        assert "section" in one_chunk["meta"]


def test_step8_prompt_numbers_the_passages_and_ends_with_the_question():
    hits = [
        {"score": 0.8, "text": "Hotels up to 180.", "meta": {"doc_key": "p.md", "section": "Travel"}},
        {"score": 0.5, "text": "Page text.", "meta": {"doc_key": "r.pdf", "page": 7}},
    ]
    instructions, user_text = build_prompt("Hotel limit?", hits)
    assert "[1] (p.md, Travel)" in user_text
    assert "[2] (r.pdf, page 7)" in user_text
    assert user_text.endswith("Question: Hotel limit?")
    assert "ONLY the numbered passages" in instructions


# ---- step 10 (Unit 4.8): verify the answer, no database and no model needed ----

HITS_FOR_VERIFY = [
    {"score": 0.8, "text": "Hotel stays are reimbursed up to 180 dollars per night.", "meta": {"doc_key": "p.md", "section": "Hotels"}},
    {"score": 0.5, "text": "Submit expense reports within 30 days of the trip.", "meta": {"doc_key": "p.md", "section": "Deadline"}},
]


def test_step10_correct_cited_answer_is_grounded_with_sources():
    result = verify_answer("Hotels are reimbursed up to 180 dollars per night [1].", HITS_FOR_VERIFY)
    assert result["status"] == "grounded"
    assert result["sources"][0]["label"] == "p.md, Hotels"


def test_step10_wrong_number_and_missing_passage_need_review():
    wrong_number = verify_answer("Hotels are reimbursed up to 250 dollars per night [1].", HITS_FOR_VERIFY)
    assert wrong_number["status"] == "needs_review"
    assert wrong_number["claims"][0]["status"] == "unsupported"

    bad_citation = verify_answer("Hotels are reimbursed up to 180 dollars per night [5].", HITS_FOR_VERIFY)
    assert bad_citation["claims"][0]["status"] == "bad_citation"

    uncited = verify_answer("Hotels are reimbursed up to 180 dollars per night.", HITS_FOR_VERIFY)
    assert uncited["claims"][0]["status"] == "uncited"


def test_step10_note_is_kept_apart_and_not_found_is_recognised():
    answer = "Hotels are reimbursed up to 180 dollars per night [1].\n" + NOTE_MARKER + " Many firms cap by city."
    result = verify_answer(answer, HITS_FOR_VERIFY)
    assert result["status"] == "grounded"            # the note is not checked as evidence
    assert result["note"] == "Many firms cap by city."

    assert verify_answer(NOT_FOUND, HITS_FOR_VERIFY)["status"] == "not_found"


# ---- the whole flow ----

def test_ingest_logs_six_steps_in_order():
    with tempfile.TemporaryDirectory() as tmp:
        log = new_log(Path(tmp) / "log.jsonl")
        collection = ingest(make_session(tmp), log)
        assert [r["step"] for r in log["records"]] == INGEST_STEPS
        assert collection.count() > 0
        assert len((Path(tmp) / "log.jsonl").read_text().splitlines()) == 6


def test_second_ingest_is_unchanged_and_stores_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_session(tmp)
        ingest(folder, new_log())
        log = new_log()
        collection = ingest(folder, log)
        assert log["records"][0]["details"]["unchanged"] == ["sample_policy.md"]
        assert log["records"][5]["details"]["chunks_stored"] == 0
        assert collection.count() == log["records"][5]["details"]["total_in_database"]


def test_edited_file_replaces_its_old_chunks():
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_session(tmp)
        ingest(folder, new_log())
        (folder / "uploads" / "sample_policy.md").write_text("# Tiny\n\nOnly one short rule about parking.")
        log = new_log()
        collection = ingest(folder, log)
        assert log["records"][0]["details"]["updated"] == ["sample_policy.md"]
        docs = collection.get()["documents"]
        assert len(docs) == 1 and "parking" in docs[0]  # the old chunks are gone


def test_question_flow_and_weak_match_skips_llm():
    with tempfile.TemporaryDirectory() as tmp:
        collection = ingest(make_session(tmp), new_log())
        fake_llm.calls = []

        log = new_log()
        out = ask("How much can I spend on a hotel per night?", collection, log, fake_llm, "fake")
        assert [r["step"] for r in log["records"]] == ["7_retrieve", "8_prompt", "9_answer", "10_verify"]
        assert out["sent_to_llm"] and "180 dollars per night" in fake_llm.calls[0]

        fake_llm.calls = []
        out = ask("zzqx blorf", collection, new_log(), fake_llm, "fake", floor=0.99)
        assert not out["sent_to_llm"] and fake_llm.calls == []


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    failed = 0
    tests = []
    for name, function in sorted(globals().items()):
        if name.startswith("test_"):
            tests.append((name, function))
    for name, test in tests:
        try:
            test()
            print(f"  ok    {name}")
        except Exception as error:
            failed += 1
            print(f"  FAIL  {name}: {error!r}")
    print(f"\n{len(tests) - failed} of {len(tests)} passed")
    sys.exit(1 if failed else 0)
