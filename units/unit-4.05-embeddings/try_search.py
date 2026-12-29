"""Try it (Unit 4.5): search chunks by meaning and by exact word, and compare.

From the repo root:
    .venv/bin/python units/unit-4.05-embeddings/try_search.py [path/to/file.md]
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.chunking import chunk_by_sections, label  # noqa: E402
from app.ingestion.embeddings import embed, keyword_search, search  # noqa: E402
from app.ingestion.loaders import load_markdown  # noqa: E402

QUESTIONS = [
    # Different words from the document: meaning search should still find it.
    "How much can I spend on a place to sleep when I travel?",
    # Exact codes: the kind of thing meaning search can miss.
    "EX-204",
    "LR-11",
]


def show_results(title, results):
    print(f"  {title}")
    for score, chunk in results:
        first_line = chunk.page_content.strip().splitlines()[-1][:70]
        print(f"    {score:5.2f}  [{label(chunk)}]  {first_line}...")


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "sample_policy.md"
    chunks = chunk_by_sections([load_markdown(path)])
    vectors = embed([c.page_content for c in chunks])
    print(f"{len(chunks)} chunks -> vectors of shape {vectors.shape}\n")

    for question in QUESTIONS:
        print(f'Q: "{question}"')
        show_results("by meaning:", search(question, chunks, vectors))
        show_results("by keyword:", keyword_search(question, chunks))
        print()
