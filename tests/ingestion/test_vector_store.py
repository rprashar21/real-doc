"""Checks for app/ingestion/vector_store.py and ingest_to_database. Run from the repo root:

    .venv/bin/python -m tests.ingestion.test_vector_store

Everything uses temporary folders, so the real data/vectorstore is never touched.
The first group uses tiny hand-made vectors (no model). The last group runs real
ingestion and needs the all-MiniLM-L6-v2 model in the local cache.
"""

import tempfile
from pathlib import Path

from langchain_core.documents import Document

from app.ingestion.pipeline import ingest_to_database
from app.ingestion.vector_store import (
    add_chunks,
    clean_metadata,
    delete_document,
    get_collection,
    search_vector,
)


def _collection(folder, model="fake-model"):
    return get_collection(path=Path(folder) / "db", name="test_col", model_name=model)


def _chunk(text, doc_key, index, **meta):
    metadata = {"doc_key": doc_key, "source": doc_key, "chunk_index": index, **meta}
    return Document(page_content=text, metadata=metadata)


def _one_hot(i, size=4):
    return [1.0 if j == i else 0.0 for j in range(size)]


def test_add_and_search_returns_closest_first():
    with tempfile.TemporaryDirectory() as folder:
        col = _collection(folder)
        chunks = [_chunk("alpha", "a.md", 0), _chunk("beta", "a.md", 1)]
        add_chunks(col, chunks, vectors=[_one_hot(0), _one_hot(1)])
        hits = search_vector(col, _one_hot(1), top_k=2)
        assert hits[0][1].page_content == "beta"
        assert abs(hits[0][0] - 1.0) < 1e-4  # identical vector, score 1.0


def test_adding_twice_does_not_duplicate():
    with tempfile.TemporaryDirectory() as folder:
        col = _collection(folder)
        chunks = [_chunk("alpha", "a.md", 0)]
        add_chunks(col, chunks, vectors=[_one_hot(0)])
        add_chunks(col, chunks, vectors=[_one_hot(0)])
        assert col.count() == 1


def test_filter_limits_results_to_matching_metadata():
    with tempfile.TemporaryDirectory() as folder:
        col = _collection(folder)
        chunks = [
            _chunk("pdf text", "a.pdf", 0, doc_type="pdf"),
            _chunk("md text", "b.md", 0, doc_type="md"),
        ]
        add_chunks(col, chunks, vectors=[_one_hot(0), _one_hot(1)])
        # The question vector matches the PDF best, but the filter asks for md only.
        hits = search_vector(col, _one_hot(0), top_k=2, where={"doc_type": "md"})
        assert [h[1].page_content for h in hits] == ["md text"]


def test_date_range_filter_uses_date_num():
    with tempfile.TemporaryDirectory() as folder:
        col = _collection(folder)
        chunks = [
            _chunk("old", "a.md", 0, date="2025-03-01"),
            _chunk("new", "b.md", 0, date="2026-06-15"),
        ]
        add_chunks(col, chunks, vectors=[_one_hot(0), _one_hot(1)])
        hits = search_vector(col, _one_hot(0), top_k=2, where={"date_num": {"$gte": 20260101}})
        assert [h[1].page_content for h in hits] == ["new"]


def test_metadata_is_cleaned_for_chroma():
    clean = clean_metadata({"a": None, "b": True, "c": 3, "d": ["x"], "date": "2026-12-14"})
    assert "a" not in clean and clean["b"] is True and clean["c"] == 3
    assert clean["d"] == "['x']" and clean["date_num"] == 20261214


def test_delete_document_removes_only_that_file():
    with tempfile.TemporaryDirectory() as folder:
        col = _collection(folder)
        chunks = [_chunk("a0", "a.md", 0), _chunk("a1", "a.md", 1), _chunk("b0", "b.md", 0)]
        add_chunks(col, chunks, vectors=[_one_hot(0), _one_hot(1), _one_hot(2)])
        delete_document(col, "a.md")
        assert col.count() == 1


def test_updated_file_leaves_no_stale_chunks():
    with tempfile.TemporaryDirectory() as folder:
        col = _collection(folder)
        old = [_chunk("old0", "a.md", 0), _chunk("old1", "a.md", 1), _chunk("old2", "a.md", 2)]
        add_chunks(col, old, vectors=[_one_hot(0), _one_hot(1), _one_hot(2)])
        # The edited file now makes only ONE chunk. Without the delete step, old1
        # and old2 would stay behind. (apply_plan does this same delete-then-add;
        # it is tested end to end in test_pipeline_ingest_edit_delete_rerun.)
        delete_document(col, "a.md")
        add_chunks(col, [_chunk("new0", "a.md", 0)], vectors=[_one_hot(3)])
        assert col.count() == 1
        assert search_vector(col, _one_hot(3), top_k=1)[0][1].page_content == "new0"


def test_collection_refuses_a_different_embedding_model():
    with tempfile.TemporaryDirectory() as folder:
        _collection(folder, model="model-a")
        try:
            _collection(folder, model="model-b")
        except ValueError as error:
            assert "different models" in str(error) or "cannot be compared" in str(error)
        else:
            raise AssertionError("opening the collection with another model should fail")


# ---- end to end: real files, real model, temporary database ----

HOTELS = "# Policy\n\n## Hotels\n\nHotel stays are capped at 180 dollars per night.\n\n## Meals\n\nThe meal allowance is 60 dollars per day.\n"


def _run(folder, col, manifest):
    return ingest_to_database(Path(folder) / "docs", collection=col, manifest_path=manifest)


def test_pipeline_ingest_edit_delete_rerun():
    with tempfile.TemporaryDirectory() as folder:
        docs = Path(folder) / "docs"
        docs.mkdir()
        manifest = Path(folder) / "m.json"
        col = get_collection(path=Path(folder) / "db", name="e2e_col")

        (docs / "policy.md").write_text(HOTELS, encoding="utf-8")
        (docs / "other.md").write_text("# Other\n\n## Taxis\n\nTaxis are refunded for airport transfers.\n", encoding="utf-8")

        first = _run(folder, col, manifest)
        assert first["chunks_stored"] > 0 and sorted(first["plan"]["new"]) == ["other.md", "policy.md"]
        total = col.count()

        # Second run, nothing changed: nothing is stored again.
        second = _run(folder, col, manifest)
        assert second["chunks_stored"] == 0 and col.count() == total

        # Edit policy.md so it has fewer sections: old chunks must not survive.
        (docs / "policy.md").write_text("# Policy\n\n## Hotels\n\nHotels are capped at 200 dollars.\n", encoding="utf-8")
        _run(folder, col, manifest)
        stored = col.get(where={"doc_key": "policy.md"})
        texts = " ".join(stored["documents"])
        assert "200 dollars" in texts and "180 dollars" not in texts and "meal allowance" not in texts

        # Delete other.md: its chunks go.
        (docs / "other.md").unlink()
        _run(folder, col, manifest)
        assert col.get(where={"doc_key": "other.md"})["ids"] == []


def test_renamed_file_keeps_chunks_and_can_be_deleted_later():
    with tempfile.TemporaryDirectory() as folder:
        docs = Path(folder) / "docs"
        docs.mkdir()
        (docs / "old-name.md").write_text(HOTELS, encoding="utf-8")
        manifest = Path(folder) / "m.json"
        col = get_collection(path=Path(folder) / "db", name="rename_col")
        _run(folder, col, manifest)
        total = col.count()

        (docs / "old-name.md").rename(docs / "new-name.md")
        result = _run(folder, col, manifest)
        assert result["chunks_stored"] == 0 and col.count() == total  # nothing re-embedded
        assert col.get(where={"doc_key": "old-name.md"})["ids"] == []
        assert len(col.get(where={"doc_key": "new-name.md"})["ids"]) == total

        (docs / "new-name.md").unlink()  # the old name would find nothing to delete
        _run(folder, col, manifest)
        assert col.count() == 0


def test_empty_database_ignores_a_stale_manifest():
    with tempfile.TemporaryDirectory() as folder:
        docs = Path(folder) / "docs"
        docs.mkdir()
        (docs / "a.md").write_text(HOTELS, encoding="utf-8")
        manifest = Path(folder) / "m.json"
        col = get_collection(path=Path(folder) / "db1", name="stale_col")
        _run(folder, col, manifest)

        # A brand new, empty database, but the manifest still says a.md is stored.
        fresh = get_collection(path=Path(folder) / "db2", name="stale_col")
        result = _run(folder, fresh, manifest)
        assert result["chunks_stored"] > 0 and fresh.count() > 0


if __name__ == "__main__":
    import sys
    tests = [t for name, t in sorted(globals().items()) if name.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print("ok  ", test.__name__)
        except Exception as error:
            failed += 1
            print("FAIL", test.__name__, repr(error))
    print(f"\n{len(tests) - failed} of {len(tests)} passed")
    sys.exit(1 if failed else 0)
