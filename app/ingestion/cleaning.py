"""Unit 4.2: clean the text of loaded Documents.

Two kinds of cleaning:
  1. per page : tidy whitespace, fix ligatures        -> clean_text
  2. per file : remove headers, footers, page numbers -> remove_headers_and_footers
`clean_documents` runs both. It edits the Documents in place.
"""

import re
from collections import Counter

# Some PDFs store "fi" as ONE special character. Searching for "fixing" would then
# miss "ﬁxing". We swap each ligature for plain letters. We use an explicit list
# instead of full Unicode normalisation (NFKC) because NFKC also rewrites other
# characters we may want to keep, such as fractions.
LIGATURES = {
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
    "ﬅ": "st",
    "ﬆ": "st",
}


# Step 1: tidy the whitespace of ONE page of text.
# Clutter goes, structure stays: single newlines are kept because they separate
# headings and list items, and chunking (Unit 4.4) relies on them later.
def clean_text(text):
    text = text.replace("\x00", "")  # null characters some PDFs contain
    for ligature, letters in LIGATURES.items():  # .items() gives (key, value) pairs
        text = text.replace(ligature, letters)
    # Collapse runs of spaces BETWEEN words to one space. (?<=\S) and (?=\S) mean
    # "a non-space character just before / after", so indentation at the start of
    # a line is left alone.
    text = re.sub(r"(?<=\S) {2,}(?=\S)", " ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)  # spaces/tabs at the end of a line
    text = re.sub(r"\n{3,}", "\n\n", text)  # 3+ newlines -> one blank line
    return text.strip()  # spaces/newlines at the very start and end


# re.compile builds the pattern once so we can reuse it on every line (faster, tidier).
# It matches a line that is ONLY a page number: "3", "Page 3", "Page 3 of 10".
# (page\s*)?  -> the word "page" is optional      \d+  -> one or more digits
# (\s*of\s*\d+)?  -> an optional "of 10" at the end
# Use .fullmatch() with it so "Chapter 3 summary" is NOT treated as a page number.
PAGE_NUMBER = re.compile(r"(page\s*)?\d+(\s*of\s*\d+)?", re.IGNORECASE)


# Headers and footers sit at the top or bottom of a page, so we only look at
# the first and last few lines. Middle lines (like the word "you") are never touched.
EDGE_LINES = 3


def line_key(line):
    # Swap every number for "#" so "Solved.  3" and "Solved.  4" count as the same line.
    return re.sub(r"\d+", "#", line.strip())


def edge_line_positions(lines):
    # Returns the positions (indexes) of the first and last EDGE_LINES non-empty lines.
    # Example with EDGE_LINES = 1 and lines = ["", "Title", "body", "", "Page 1"]:
    #   non_empty = [1, 2, 4]   (blank lines are skipped)
    #   result    = {1, 4}      (first and last non-empty line)
    # non_empty[:3] means "the first 3 items", non_empty[-3:] means "the last 3 items".
    non_empty = [i for i, line in enumerate(lines) if line.strip()]
    return set(non_empty[:EDGE_LINES] + non_empty[-EDGE_LINES:])


# Step 2 (a): find lines that repeat on most pages of ONE file
def find_repeated_lines(pages, threshold=0.5):
    # Too few pages to tell a header from real content, so find nothing.
    if len(pages) < 3:
        return set()

    counts = Counter()  # line -> number of pages it appears on, e.g. {"ACME Handbook": 87}
    for page in pages:
        lines = page.page_content.split("\n")  # one string per line of the page
        # A set keeps each line once, so a line repeated inside ONE page still counts
        # as 1 for that page. We only look at the edge lines (top and bottom).
        lines_on_page = {line_key(lines[i]) for i in edge_line_positions(lines)}
        counts.update(lines_on_page)  # adds 1 to the count of every line in the set

    # Keep lines on MORE than half the pages (threshold 0.5). With 10 pages that
    # means 6 or more. Blank lines are ignored.
    return {
        line
        for line, pages_seen in counts.items()
        if line != "" and pages_seen > len(pages) * threshold
    }


# Step 2 (b): drop repeated lines and page numbers from one page
def remove_lines(text, repeated):
    kept_lines = []
    lines = text.split("\n")
    edges = edge_line_positions(lines)
    for position, line in enumerate(lines):  # enumerate gives (0, first), (1, second), ...
        stripped = line.strip()
        is_junk = line_key(line) in repeated or PAGE_NUMBER.fullmatch(stripped)
        if position in edges and is_junk:
            continue  # skip this line
        kept_lines.append(line)
    return "\n".join(kept_lines)


# Step 2 (c): run (a) and (b) once per PDF file
def remove_headers_and_footers(documents):
    # Only PDF pages have a "page" key. TXT/MD/DOCX are left alone, so a line
    # like "2024" in a text file is never mistaken for a page number.
    #
    # Step A: group the pages by file. The result looks like this:
    #   {"a.pdf": [page0, page1, page2], "b.pdf": [page0, page1]}
    # Headers belong to one file, so we must judge each file separately.
    pages_by_source = {}
    for document in documents:
        if "page" in document.metadata:
            source = document.metadata["source"]
            # setdefault: get the list for this file, or create an empty one first
            pages_by_source.setdefault(source, []).append(document)

    # Step B: per file, find its repeated lines, then remove them from each page.
    # Assigning to page.page_content edits the Document in place (no new list needed).
    for pages in pages_by_source.values():
        repeated = find_repeated_lines(pages)
        for page in pages:
            page.page_content = remove_lines(page.page_content, repeated)

    return documents


# Run all the cleaning: first the repeated lines, then the whitespace tidy-up
def clean_documents(documents):
    remove_headers_and_footers(documents)  # needs all pages of a file at once
    for document in documents:
        document.page_content = clean_text(document.page_content)  # one page at a time
    return documents
