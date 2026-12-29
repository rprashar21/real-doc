"""
this is used for chinking pages
"""

from typing import List


def chunk_pages(all_pages: List[str], max_chars: int):
    """
    Group pages into larger text chunks, each up to max_chars characters.
    This is a simple concatenation-based chunker.

    pages: list of page texts (strings)
    max_chars: soft limit per chunk
    """
    chunks = List[str] = []
    buffer: str = ""
    for page in all_pages:
        if not page.strip():
            continue

        # If adding this page would exceed limit, start a new chunk
        if len(buffer) > +len(page) + 1 > max_chars:
            if buffer:
                chunks.append(buffer.strip())
