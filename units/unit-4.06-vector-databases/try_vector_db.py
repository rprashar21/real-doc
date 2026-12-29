"""Try it (Unit 4.6): load a mixed collection into Chroma, then search with and without a filter.

From the repo root:
    .venv/bin/python units/unit-4.06-vector-databases/try_vector_db.py

It builds data/demo_docs/ (gitignored) from one PDF and two Markdown files, stores
everything in data/vectorstore as the collection "unit_4_6_demo", and runs searches.
Run it twice: the second run should store 0 new chunks.
(The resume PDF in data/raw is deliberately NOT used.)
"""

import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.pipeline import ingest_to_database  # noqa: E402
from app.ingestion.vector_store import get_collection, search  # noqa: E402

DEMO_DOCS = ROOT / "data" / "demo_docs"
MANIFEST = ROOT / "data" / "unit_4_6_demo_manifest.json"


def prepare_folder():
    DEMO_DOCS.mkdir(parents=True, exist_ok=True)
    sources = [
        ROOT / "data" / "raw" / "SOLVED-Commitment-Guide.pdf",
        ROOT / "tests" / "fixtures" / "sample_policy.md",
        ROOT / "tests" / "fixtures" / "sample_financial.md",
    ]
    for source in sources:
        if source.exists() and not (DEMO_DOCS / source.name).exists():
            shutil.copy2(source, DEMO_DOCS / source.name)


def show(title, hits):
    print(f"  {title}")
    for score, doc in hits:
        m = doc.metadata
        first = doc.page_content.strip().splitlines()[0][:60]
        print(f"    {score:5.2f}  {m.get('doc_type'):3}  {m.get('doc_key')}  p.{m.get('page', '-')}  {first!r}")


if __name__ == "__main__":
    prepare_folder()
    collection = get_collection(name="unit_4_6_demo")

    start = time.perf_counter()
    result = ingest_to_database(DEMO_DOCS, collection=collection, manifest_path=MANIFEST)
    seconds = time.perf_counter() - start
    print(f"stored {result['chunks_stored']} new chunks in {seconds:.1f}s, "
          f"{result['total_in_database']} in the database. new files: {result['plan']['new']}")

    for question in ("How much can I spend on a place to sleep?", "What is liminality?"):
        print(f'\nQ: "{question}"')
        show("no filter:", search(collection, question))
        show("only md files:", search(collection, question, where={"doc_type": "md"}))
        show("only pdf files:", search(collection, question, where={"doc_type": "pdf"}))

    print("\nDate filter, same question, only chunks dated on or after the newest md file:")
    newest = max(
        int(m["date_num"]) for m in collection.get(where={"doc_type": "md"}, include=["metadatas"])["metadatas"]
    )
    show(f"date_num >= {newest}:", search(collection, "What is liminality?", where={"date_num": {"$gte": newest}}))

    start = time.perf_counter()
    for _ in range(20):
        search(collection, "How much can I spend on a place to sleep?")
    print(f"\n20 searches (including embedding the question): {(time.perf_counter() - start) / 20 * 1000:.0f} ms each")
