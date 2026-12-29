"""Try it (Unit 4.4): see overlap, then remove the repeated text before the prompt.

From the repo root:
    .venv/bin/python units/unit-4.04-chunking/try_overlap.py
"""

import sys
from pathlib import Path

# Units are not importable packages, so point Python at the repo root to reach app/.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.chunking import chunk_by_size, merge_overlaps  # noqa: E402
from app.ingestion.loaders import load_markdown  # noqa: E402


def total_characters(chunks):
    total = 0
    for chunk in chunks:
        total += len(chunk.page_content)
    return total


if __name__ == "__main__":
    document = load_markdown(ROOT / "tests" / "fixtures" / "sample_policy.md")
    chunks = chunk_by_size([document], 800, 100)

    # Pretend search returned two neighbouring chunks.
    first, second = chunks[0], chunks[1]
    print(f"chunk 0 starts at {first.metadata['start_index']}, length {len(first.page_content)}")
    print(f"chunk 1 starts at {second.metadata['start_index']}")
    overlap = first.metadata["start_index"] + len(first.page_content) - second.metadata["start_index"]
    print(f"shared characters (overlap): {overlap}")

    # Sent as-is, the shared text appears twice in the prompt.
    print(f"characters sent as-is:       {total_characters([first, second])}")
    # merge_overlaps uses start_index to cut the repeat.
    merged = merge_overlaps([first, second])
    print(f"characters after merging:    {total_characters(merged)}  ({len(merged)} passage)")
