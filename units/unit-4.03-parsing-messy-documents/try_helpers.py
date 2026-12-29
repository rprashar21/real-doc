"""Unit 4.3: two small helpers from the notes, with a demo you can run.

    .venv/bin/python units/unit-4.03-parsing-messy-documents/try_helpers.py

1. markdown_table_to_rows: turn a Markdown table into one self-contained line per row.
2. check_page: flag a parsed page that looks broken (empty, or full of one-word lines).
"""


# Input: a Markdown table (what a layout-aware parser returns).
# Output: one line per row, with the column header repeated in front of every value,
# so a chunk holding only that row still makes sense.
def markdown_table_to_rows(markdown_table):
    lines = []
    for line in markdown_table.strip().splitlines():
        if line.strip():
            lines.append(line.strip())

    headers = []
    for cell in lines[0].strip("|").split("|"):
        headers.append(cell.strip())

    rows = []
    for line in lines[2:]:  # lines[1] is the |---|---| separator, so skip it
        cells = line.strip("|").split("|")
        parts = []
        for header, cell in zip(headers, cells):  # zip pairs header 1 with cell 1, and so on
            parts.append(f"{header}: {cell.strip()}")
        rows.append(" | ".join(parts))
    return rows


# Input: the text of ONE parsed page.
# Output: a list of problem names. An empty list means the page looks fine.
def check_page(text):
    problems = []

    # Same rule as needs_ocr_review in loaders.py: under 30 real characters.
    if len("".join(text.split())) < 30:
        problems.append("empty_or_scan")

    lines = []
    for line in text.splitlines():
        if line.strip():
            lines.append(line)
    if lines:
        one_word_lines = 0
        for line in lines:
            if len(line.split()) == 1:
                one_word_lines += 1
        # Over 30% single-word lines is the pattern pypdf produced on our long PDF.
        if one_word_lines / len(lines) > 0.30:
            problems.append("one_word_lines")

    return problems


if __name__ == "__main__":
    table = """
    | Quarter | Revenue | Cost |
    |---------|---------|------|
    | Q1      | 100     | 60   |
    | Q2      | 120     | 70   |
    """
    for row in markdown_table_to_rows(table):
        print(row)

    print(check_page(""))
    print(check_page("Of\ncourse\nan\nentire\nindustry\nis\nbuilt\non\nthe\npromise\nof\nfixing\nthis"))
    print(check_page("Of course, an entire industry is built on the promise of fixing this.\nSecond normal line."))
