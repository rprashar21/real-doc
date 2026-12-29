"""STEP 4: chunk. Cut each document into passages of about 800 characters.

Why: search finds a passage, and the model is sent only passages. A whole document is
too big to search precisely. The overlap (100 characters) repeats the end of one chunk at
the start of the next, so a sentence cut in half still appears whole somewhere.

Two cuts, in this order:
  1. Markdown only: cut at headings (#, ##, ###), so one chunk never mixes two sections.
  2. Everything: cut pieces that are still longer than 800 characters.
"""

import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

CHUNK_SIZE = 100     # characters, not tokens (about 200 tokens)
CHUNK_OVERLAP = 50


# Cut BEFORE every line that starts with 1 to 3 "#" and a space.
# (?m) = "^ matches at every line start", (?=...) = "look ahead without consuming".
def split_at_headings(text):
    parts = re.split(r"(?m)^(?=#{1,3} )", text)
    non_empty_parts = []
    for part in parts:
        if part.strip() != "":
            non_empty_parts.append(part)
    return non_empty_parts


# "## Travel\nHotels..." -> "Travel". A part that does not start with "#" has no heading.
def heading_of(part):
    if not part.startswith("#"):
        return ""
    first_line = part.split("\n")[0]
    return first_line.lstrip("#").strip()


def chunk(docs):
    # Tries to cut at a blank line first, then a newline, then a space, so paragraphs
    # and sentences stay together when they can.
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    chunks_so_far = {}  # file name -> chunk count (a PDF has many pages, ids must not repeat)

    for doc in docs:
        file_name = doc["meta"]["doc_key"]
        is_markdown = doc["meta"]["doc_type"] == "md"

        if is_markdown:
            parts = split_at_headings(doc["text"])
        else:
            parts = [doc["text"]]

        for part in parts:
            section = heading_of(part)  # used for markdown only
            for chunk_text in splitter.split_text(part):
                chunk_index = chunks_so_far.get(file_name, 0)
                chunks_so_far[file_name] = chunk_index + 1

                meta = dict(doc["meta"])  # copy the file's labels, then add this chunk's own
                meta["chunk_index"] = chunk_index
                if is_markdown:
                    meta["section"] = section
                chunks.append({"text": chunk_text, "meta": meta})
    return chunks
