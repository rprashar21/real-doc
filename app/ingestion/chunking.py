"""Unit 4.4: split cleaned Documents into chunks (small passages) for search.

Why: a whole document is too big to search precisely or to send to the model.
A chunk is one passage that should make sense on its own.

Two ways to split, so we can compare them (the curriculum "Try it"):
  1. by size     : cut every N characters, preferring natural breaks.
  2. by sections : cut at the document's own headings (Markdown only).

Every chunk keeps its labels (title, source, page, section) in `metadata`,
because search returns a chunk alone, with no page around it.

Try it on a real file: units/unit-4.04-chunking/try_chunking.py
"""

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

# Starting values from the plan. Characters, not tokens (about 4 characters per
# token in English, so 800 characters is roughly 200 tokens).
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100


def chunk_by_size(documents, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Split Documents into chunks of at most `chunk_size` characters."""

    # RecursiveCharacterTextSplitter tries separators in order:
    # blank line (paragraph), newline, space, then single characters.
    # It only falls to the next one if a piece is still too big, so paragraphs
    # and sentences stay together when they can.
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,  # the end of one chunk is repeated at the start of the next
        add_start_index=True,   # adds metadata["start_index"], the position in the original text
    )

    # split_documents copies each Document's metadata onto every chunk it makes.
    chunks = splitter.split_documents(documents)
    return number_chunks(chunks)


def chunk_by_sections(documents, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Split Markdown Documents at headings (#, ##, ###).

    Adds metadata["section"], for example "1. Booking travel > 1.1 Flights".
    A section longer than `chunk_size` is split again by size, so no chunk
    gets too big, and every piece keeps the same section label.
    """

    # Which heading levels to cut at, and what to call them in the metadata.
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
        strip_headers=False,  # keep the heading text inside the chunk so it reads well alone
    )

    chunks = []
    for document in documents:
        for piece in header_splitter.split_text(document.page_content):
            # Start from the original metadata (source, title ...), then add the section.
            piece.metadata = {**document.metadata, **piece.metadata}
            piece.metadata["section"] = build_section(piece.metadata)
            chunks.append(piece)

    # Sections can be long, so apply the size limit as a second pass.
    # The metadata (including section) is copied to each smaller piece.
    return chunk_by_size(chunks, chunk_size, overlap)


def split_blocks(text):
    """Cut Markdown text into ("table", text) and ("text", text) blocks, in order.

    A table is a run of consecutive lines that start with "|".
    """
    blocks = []
    current_kind, current_lines = "text", []
    for line in text.split("\n"):
        kind = "table" if line.strip().startswith("|") else "text"
        if kind != current_kind and current_lines:
            blocks.append((current_kind, "\n".join(current_lines)))
            current_lines = []
        current_kind = kind
        current_lines.append(line)
    if current_lines:
        blocks.append((current_kind, "\n".join(current_lines)))
    # Drop blocks that are only blank lines.
    return [(kind, body) for kind, body in blocks if body.strip()]


def split_table(table_text, chunk_size):
    """Return the table as one or more pieces, each starting with the header.

    If the table fits in chunk_size it stays whole. If not, it is cut between
    ROWS (never inside a row), and the header (column names plus the "|---|"
    line) is repeated at the top of every piece. A row such as
    "| Operating profit | 51,900 | 42,400 |" means nothing without the header
    that says which number is 2025 and which is 2024.
    """
    lines = table_text.split("\n")
    if len(table_text) <= chunk_size or len(lines) < 3:
        return [table_text]

    header = "\n".join(lines[:2])  # column names and the |---| separator line
    pieces, current = [], []
    for row in lines[2:]:
        candidate = "\n".join([header] + current + [row])
        if current and len(candidate) > chunk_size:
            pieces.append("\n".join([header] + current))
            current = []
        current.append(row)
    pieces.append("\n".join([header] + current))
    return pieces


def chunk_with_tables(documents, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Split Markdown at headings, and keep tables intact (Unit 4.4).

    - Text goes through the size splitter, as in chunk_by_sections.
    - Each table becomes its own chunk (metadata content_type="table"), or
      several if it is long, each with the header repeated.
    - Every table chunk starts with a context line: the section path and the
      caption (the text line just above the table, such as "USD thousands").
      Without it, a table of bare numbers does not say what it is.
    """
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
        strip_headers=False,
    )

    chunks = []
    block_id = 0  # numbers each block, so merge_overlaps never mixes two blocks
    for document in documents:
        for piece in header_splitter.split_text(document.page_content):
            base = {**document.metadata, **piece.metadata}
            base["section"] = build_section(base)

            previous_text = ""  # last text block, used as the table caption
            for kind, body in split_blocks(piece.page_content):
                block_id += 1
                if kind == "text":
                    previous_text = body
                    block = Document(page_content=body, metadata={**base, "block": block_id})
                    chunks += chunk_by_size([block], chunk_size, overlap)
                    continue

                # The caption is the last non-heading line above the table.
                caption_lines = [l for l in previous_text.split("\n")
                                 if l.strip() and not l.startswith("#")]
                caption = caption_lines[-1] if caption_lines else ""
                context = f"Section: {base['section']}\n{caption}".strip()

                for part in split_table(body, chunk_size):
                    metadata = {**base, "block": block_id, "content_type": "table"}
                    chunks.append(Document(page_content=f"{context}\n\n{part}", metadata=metadata))

    return number_chunks(chunks)


def build_section(metadata):
    """Join the heading levels found into one readable path: 'h1 > h2 > h3'."""
    levels = [metadata.get(key) for key in ("h1", "h2", "h3")]
    # Skip levels that are missing (a chunk may have no h3).
    return " > ".join(level for level in levels if level)


def number_chunks(chunks):
    """Add metadata["chunk_index"]: 0, 1, 2 ... counted per source file."""
    counters = {}  # source -> next number
    for chunk in chunks:
        source = chunk.metadata.get("source", "")
        chunk.metadata["chunk_index"] = counters.get(source, 0)
        counters[source] = counters.get(source, 0) + 1
    return chunks


def merge_overlaps(chunks):
    """Join retrieved chunks that touch or overlap, so the LLM sees clean text.

    Why: if search returns chunk 3 and chunk 4, the 100 overlapping characters
    appear twice in the prompt. The LLM cannot tell they are the same text.
    We CAN, because every chunk has start_index (where it begins in its parent
    text). Chunks of the same parent are sorted, then the repeated part is cut.
    Chunks that do not touch stay separate.
    """
    # Group by parent text: same file, same page, same section, same block.
    # Chunks with no start_index (table chunks) cannot overlap, so they pass through.
    groups = {}
    merged = []
    for chunk in chunks:
        m = chunk.metadata
        if "start_index" not in m:
            merged.append(chunk)
            continue
        key = (m.get("source"), m.get("page"), m.get("section"), m.get("block"))
        groups.setdefault(key, []).append(chunk)

    for group in groups.values():
        group.sort(key=lambda c: c.metadata["start_index"])
        current = Document(page_content=group[0].page_content, metadata=dict(group[0].metadata))
        current_end = current.metadata["start_index"] + len(current.page_content)

        for chunk in group[1:]:
            start = chunk.metadata["start_index"]
            if start <= current_end:
                # Overlaps or touches: add only the part we have not seen yet.
                current.page_content += chunk.page_content[max(0, current_end - start):]
                current_end = max(current_end, start + len(chunk.page_content))
            else:
                merged.append(current)  # a gap: keep as its own passage
                current = Document(page_content=chunk.page_content, metadata=dict(chunk.metadata))
                current_end = start + len(chunk.page_content)
        merged.append(current)
    return merged


def label(chunk):
    """One-line label shown above a chunk: title | section | page | #index."""
    m = chunk.metadata
    parts = [m.get("title"), m.get("section")]
    if "page" in m:
        parts.append(f"p.{m['page'] + 1}")  # page is 0-based in metadata, people count from 1
    parts.append(f"#{m.get('chunk_index')}")
    return " | ".join(str(p) for p in parts if p)
