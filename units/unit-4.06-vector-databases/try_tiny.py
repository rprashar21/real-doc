"""Tiny worked example for Unit 4.6: 8 hand-written chunks, small enough to read in full.

From the repo root:
    .venv/bin/python units/unit-4.06-vector-databases/try_tiny.py

Everything goes into a temporary folder that is deleted at the end, so the real
data/vectorstore is never touched. The notes paste this script's actual output.
"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from langchain_core.documents import Document  # noqa: E402

from app.ingestion.embeddings import embed  # noqa: E402
from app.ingestion.vector_store import add_chunks, delete_document, get_collection, search  # noqa: E402

MULTILINGUAL = "paraphrase-multilingual-MiniLM-L12-v2"

# (doc_key, chunk_index, doc_type, section, date, text)
ROWS = [
    ("travel.md", 0, "md", "Hotels", "2026-03-01", "Hotel stays are reimbursed up to 150 dollars per night. Book through the company portal."),
    ("travel.md", 1, "md", "Flights", "2026-03-01", "Flights must be economy class for trips under six hours. Book at least 14 days ahead."),
    ("travel.md", 2, "md", "Mileage", "2026-03-01", "Personal car use is reimbursed at 0.45 dollars per mile. Attach a map of the route."),
    ("meals.md", 0, "md", "Daily meals", "2026-06-01", "Meals are reimbursed up to 60 dollars per day. Alcohol is not reimbursed."),
    ("meals.md", 1, "md", "Deadline", "2026-06-01", "Submit expense reports within 30 days of the trip. Late reports are rejected."),
    ("awards.pdf", 0, "pdf", "Awards", "2025-11-15", "Employees receive a long-service award after ten years: a gift card of 500 dollars."),
    ("hotel_fr.md", 0, "md", "Hotels (French)", "2026-03-01", "Les nuits d'hotel sont remboursees jusqu'a 150 dollars par nuit."),
    ("meals_hi.md", 0, "md", "Meals (Hindi)", "2026-06-01", "Khane ka kharcha prati din 60 dollar tak wapas milta hai."),
]


def make_chunks():
    return [
        Document(
            page_content=text,
            metadata={"doc_key": key, "chunk_index": index, "doc_type": kind,
                      "section": section, "date": date},
        )
        for key, index, kind, section, date, text in ROWS
    ]


def show(title, hits):
    print(title)
    for score, doc in hits:
        m = doc.metadata
        print(f"  {score:5.2f}  {m['doc_key']}#{m['chunk_index']}  {doc.page_content[:55]!r}")


if __name__ == "__main__":
    folder = tempfile.mkdtemp(prefix="tiny_vectorstore_")
    collection = get_collection(path=folder, name="tiny")
    add_chunks(collection, make_chunks())
    print(f"stored {collection.count()} chunks\n")

    print("== INSPECT: one stored record ==")
    record = collection.get(ids=["travel.md#0"], include=["embeddings", "documents", "metadatas"])
    print("id        :", record["ids"][0])
    print("vector    :", len(record["embeddings"][0]), "numbers, first 5 =", [round(float(x), 3) for x in record["embeddings"][0][:5]])
    print("document  :", record["documents"][0])
    print("metadata  :", record["metadatas"][0])

    print("\n== QUERY, no filter ==")
    question = "Can I claim a night in a hotel?"
    hits = search(collection, question, top_k=3)
    show(f"Q: {question}", hits)

    print("\n== What the LLM would receive (built from the retrieved hits) ==")
    context = "\n".join(f"[{d.metadata['doc_key']}, {d.metadata['section']}] {d.page_content}" for _, d in hits[:2])
    print(f"Answer using only the passages below.\n{context}\nQuestion: {question}")

    print("\n== QUERY with filters ==")
    show("only doc_type = pdf:", search(collection, question, top_k=3, where={"doc_type": "pdf"}))
    show("date_num >= 20260501:", search(collection, question, top_k=3, where={"date_num": {"$gte": 20260501}}))

    print("\n== EXPERIMENT A: add the same 8 chunks again ==")
    add_chunks(collection, make_chunks())
    print("count after second add:", collection.count())

    print("\n== EXPERIMENT B: ask for 20 results from 8 chunks ==")
    print("results returned:", len(search(collection, question, top_k=20)))

    print("\n== EXPERIMENT C: Hindi-style question, English-only model vs multilingual model ==")
    hindi = "Hotel mein ek raat ka kitna kharcha milta hai?"
    show("English-only model:", search(collection, hindi, top_k=3))
    multi = get_collection(path=folder, name="tiny_multi", model_name=MULTILINGUAL)
    add_chunks(multi, make_chunks(), model_name=MULTILINGUAL)
    show("multilingual model:", search(multi, hindi, top_k=3, model_name=MULTILINGUAL))

    print("\n== EXTENSION D: open the collection with a different model ==")
    try:
        get_collection(path=folder, name="tiny", model_name=MULTILINGUAL)
    except ValueError as error:
        print("ValueError:", str(error)[:90], "...")

    print("\n== DELETE one file's chunks ==")
    delete_document(collection, "meals.md")
    print("count after deleting meals.md:", collection.count())
