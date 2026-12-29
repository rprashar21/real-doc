"""Unit 4.6: search a collection directly, then with filters. Small enough to read in full.

From the repo root:
    .venv/bin/python units/unit-4.06-vector-databases/try_search_filters.py

Uses the same 8 chunks as try_tiny.py, in a temporary folder that is deleted at the end.
"""

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))  # repo root, so "app" imports work
sys.path.insert(0, str(HERE))             # this folder, so "try_tiny" imports work

from app.ingestion.embeddings import MODEL_NAME, embed  # noqa: E402
from app.ingestion.vector_store import add_chunks, get_collection, search  # noqa: E402
from try_tiny import make_chunks  # noqa: E402


# Print hits as: score, chunk id, first words of the text.
def show(title, hits):
    print(title)
    if not hits:
        print("  (no results)")
    for score, doc in hits:
        meta = doc.metadata
        print(f"  {score:5.2f}  {meta['doc_key']}#{meta['chunk_index']}  {doc.page_content[:50]!r}")


if __name__ == "__main__":
    folder = tempfile.mkdtemp(prefix="filters_vectorstore_")
    collection = get_collection(path=folder, name="demo")
    add_chunks(collection, make_chunks())

    question = "Can I claim a night in a hotel?"

    print("== 1. DIRECT: call Chroma yourself ==")
    question_vector = embed([question], MODEL_NAME)[0]
    raw = collection.query(
        query_embeddings=[[float(x) for x in question_vector]],  # a list, because you can ask many questions at once
        n_results=3,
        include=["documents", "distances"],
    )
    # Every value is a list of lists: the outer list has one entry per question asked.
    print("keys     :", list(raw.keys()))
    print("ids      :", raw["ids"][0])
    print("distances:", [round(d, 2) for d in raw["distances"][0]], "(smaller = closer)")

    print("\n== 2. SAME SEARCH through our search() helper (embeds for us, score = 1 - distance) ==")
    show(f"Q: {question}", search(collection, question, top_k=3))

    print("\n== 3. FILTERS ==")
    show("doc_type is pdf:", search(collection, question, where={"doc_type": "pdf"}))
    show("date on or after 2026-05-01:", search(collection, question, where={"date_num": {"$gte": 20260501}}))
    show(
        "markdown AND date before 2026-05-01 (two conditions):",
        search(collection, question, where={"$and": [{"doc_type": "md"}, {"date_num": {"$lt": 20260501}}]}),
    )
    show("section is Hotels:", search(collection, question, where={"section": "Hotels"}))
    show("section is Visas (matches nothing):", search(collection, question, where={"section": "Visas"}))

    shutil.rmtree(folder, ignore_errors=True)
