"""Try it (Unit 4.4): split one Markdown file by size and by sections, then read the chunks.

From the repo root:
    .venv/bin/python units/unit-4.04-chunking/try_chunking.py [path/to/file.md]
"""

import sys
from pathlib import Path

# Units are not importable packages, so point Python at the repo root to reach app/.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.chunking import chunk_by_sections, chunk_by_size, label  # noqa: E402
from app.ingestion.loaders import load_markdown  # noqa: E402


def show(chunks, how_many=5):
    sizes = [len(c.page_content) for c in chunks]
    print(f"  chunks: {len(chunks)}  shortest: {min(sizes)}  longest: {max(sizes)}  "
          f"average: {sum(sizes) // len(sizes)} characters")
    for chunk in chunks[:how_many]:
        print(f"\n  [{label(chunk)}]")
        print("  " + chunk.page_content.replace("\n", "\n  "))


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "sample_policy.md"
    documents = [load_markdown(path)]

    print("=== BY SIZE (800 characters, 100 overlap) ===")
    show(chunk_by_size(documents))

    print("\n\n=== BY SECTIONS ===")
    show(chunk_by_sections(documents))
