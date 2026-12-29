"""Try it (Unit 4.4): chunk a financial report with tables, three ways, and measure the damage.

From the repo root:
    .venv/bin/python units/unit-4.04-chunking/try_tables.py [path/to/file.md]

The check is objective, not by eye: a table row is only readable if its chunk also
holds the table's header (the line with the column names, then "|---|").
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.chunking import chunk_by_sections, chunk_by_size, chunk_with_tables, label  # noqa: E402
from app.ingestion.loaders import load_markdown  # noqa: E402


def table_rows(chunk):
    return [l for l in chunk.page_content.split("\n") if l.strip().startswith("|")]


def has_header(chunk):
    return any(l.strip().startswith("|---") for l in chunk.page_content.split("\n"))


def report(name, chunks):
    with_rows = [c for c in chunks if table_rows(c)]
    orphans = [c for c in with_rows if not has_header(c)]
    print(f"\n=== {name} ===")
    print(f"chunks: {len(chunks)}   chunks with table rows: {len(with_rows)}   "
          f"of those with NO header: {len(orphans)}")

    # Show the first orphan: rows of numbers with no column names above them.
    if orphans:
        print(f"example orphan: [{label(orphans[0])}]")
        print("  " + orphans[0].page_content[:300].replace("\n", "\n  "))


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "sample_financial.md"
    documents = [load_markdown(path)]
    # The result depends on the size, so try the default and a smaller one.
    for size, overlap in ((800, 100), (500, 50)):
        print(f"\n################ chunk size {size} ################")
        report("1. BY SIZE", chunk_by_size(documents, size, overlap))
        report("2. BY SECTIONS (headings only)", chunk_by_sections(documents, size, overlap))
        report("3. TABLE-AWARE (headings + whole tables)", chunk_with_tables(documents, size, overlap))
