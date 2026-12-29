"""Plain-assert tests for chunking.py. Run from the repo root:
    .venv/bin/python -m tests.ingestion.test_chunking
"""

from pathlib import Path

from langchain_core.documents import Document

from app.ingestion.chunking import (
    chunk_by_sections,
    chunk_by_size,
    chunk_with_tables,
    label,
    merge_overlaps,
    split_blocks,
    split_table,
)
from app.ingestion.loaders import load_markdown

POLICY = Path(__file__).resolve().parents[1] / "fixtures" / "sample_policy.md"
FINANCIAL = Path(__file__).resolve().parents[1] / "fixtures" / "sample_financial.md"


def test_size_limit_respected():
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 40 for i in range(30))
    chunks = chunk_by_size([Document(page_content=text, metadata={"source": "a"})], 500, 50)
    assert len(chunks) > 1
    assert all(len(c.page_content) <= 500 for c in chunks)


def test_overlap_present():
    # One long paragraph of numbered words, so we can see which words repeat.
    text = " ".join(f"w{i}" for i in range(300))
    chunks = chunk_by_size([Document(page_content=text, metadata={"source": "a"})], 200, 50)
    first_end = chunks[0].page_content.split()[-3:]
    assert all(word in chunks[1].page_content for word in first_end)


def test_metadata_kept_and_indexed():
    doc = Document(page_content="word " * 500, metadata={"source": "a.pdf", "title": "T", "page": 4})
    chunks = chunk_by_size([doc], 300, 30)
    assert all(c.metadata["title"] == "T" and c.metadata["page"] == 4 for c in chunks)
    assert [c.metadata["chunk_index"] for c in chunks] == list(range(len(chunks)))


def test_chunk_index_restarts_per_source():
    docs = [Document(page_content="a " * 400, metadata={"source": s}) for s in ("x", "y")]
    chunks = chunk_by_size(docs, 300, 30)
    firsts = [c for c in chunks if c.metadata["chunk_index"] == 0]
    assert {c.metadata["source"] for c in firsts} == {"x", "y"}


def test_sections_filled_for_markdown():
    chunks = chunk_by_sections([load_markdown(POLICY)])
    sections = [c.metadata["section"] for c in chunks]
    assert any(s.endswith("1.2 Hotels") for s in sections)
    hotel = next(c for c in chunks if c.metadata["section"].endswith("1.2 Hotels"))
    assert "260 dollars" in hotel.page_content  # the section holds its own facts


def test_long_section_is_split_again_with_same_section():
    body = "\n\n".join("Sentence number %d is here." % i for i in range(80))
    doc = Document(page_content="## Big\n\n" + body, metadata={"source": "m.md"})
    chunks = chunk_by_sections([doc], 300, 30)
    assert len(chunks) > 1
    assert all(c.metadata["section"] == "Big" for c in chunks)
    assert all(len(c.page_content) <= 300 for c in chunks)


def test_merge_overlaps_rebuilds_original_text():
    text = " ".join(f"w{i}" for i in range(300))
    doc = Document(page_content=text, metadata={"source": "a"})
    chunks = chunk_by_size([doc], 200, 50)
    assert len(chunks) > 2
    merged = merge_overlaps(chunks)  # all chunks touch, so one passage
    assert len(merged) == 1 and merged[0].page_content == text


def test_merge_overlaps_keeps_gap_separate():
    text = " ".join(f"w{i}" for i in range(300))
    chunks = chunk_by_size([Document(page_content=text, metadata={"source": "a"})], 200, 50)
    picked = [chunks[0], chunks[-1]]  # far apart, not adjacent
    assert len(merge_overlaps(picked)) == 2


def test_merge_overlaps_any_order_no_repeats():
    text = " ".join(f"w{i}" for i in range(300))
    chunks = chunk_by_size([Document(page_content=text, metadata={"source": "a"})], 200, 50)
    merged = merge_overlaps([chunks[2], chunks[1]])  # out of order
    assert len(merged) == 1
    assert merged[0].page_content.count("w100 ") <= 1  # repeated words appear once


def _table_chunks(size):
    chunks = chunk_with_tables([load_markdown(FINANCIAL)], size, 50)
    return [c for c in chunks if c.metadata.get("content_type") == "table"]


def test_split_blocks_finds_three_tables():
    blocks = split_blocks(load_markdown(FINANCIAL).page_content)
    assert sum(1 for kind, _ in blocks if kind == "table") == 3


def test_every_table_chunk_keeps_its_header():
    for size in (300, 500, 800):
        for chunk in _table_chunks(size):
            assert "|---" in chunk.page_content, (size, chunk.page_content[:80])


def test_no_table_row_is_cut_in_the_middle():
    for chunk in _table_chunks(300):
        for line in chunk.page_content.split("\n"):
            if line.startswith("|"):
                assert line.endswith("|"), line


def test_all_table_rows_survive_splitting():
    # 10 income rows + 4 segment rows + 11 balance sheet rows = 25 data rows.
    rows = [
        line
        for chunk in _table_chunks(300)
        for line in chunk.page_content.split("\n")
        if line.startswith("|") and not line.startswith("|---") and "| 2025 |" not in line
    ]
    assert len(rows) == 25


def test_long_table_is_split_with_header_repeated():
    table = "| A | B |\n|---|---|\n" + "\n".join(f"| row{i} | {i} |" for i in range(40))
    pieces = split_table(table, 200)
    assert len(pieces) > 1
    assert all(p.startswith("| A | B |\n|---|---|") for p in pieces)
    assert all(len(p) <= 200 for p in pieces)


def test_table_chunk_carries_section_and_caption():
    income = next(c for c in _table_chunks(800) if "| Revenue |" in c.page_content)
    assert "Consolidated income statement" in income.page_content
    assert "USD thousands" in income.page_content


def test_merge_overlaps_passes_table_chunks_through():
    chunks = chunk_with_tables([load_markdown(FINANCIAL)], 300, 30)
    merged = merge_overlaps(chunks)
    tables_in = [c for c in chunks if c.metadata.get("content_type") == "table"]
    tables_out = [c for c in merged if c.metadata.get("content_type") == "table"]
    assert len(tables_in) == len(tables_out)


def test_label_format():
    chunk = Document(
        page_content="x",
        metadata={"title": "Policy", "section": "1. Booking", "page": 0, "chunk_index": 2},
    )
    assert label(chunk) == "Policy | 1. Booking | p.1 | #2"


if __name__ == "__main__":
    tests = [t for name, t in sorted(globals().items()) if name.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print("ok  ", test.__name__)
        except AssertionError as error:
            failed += 1
            print("FAIL", test.__name__, error)
    print(f"\n{len(tests) - failed} of {len(tests)} passed")
