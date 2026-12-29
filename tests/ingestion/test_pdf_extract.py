"""Checks for app/ingestion/pdf_extract.py. Run from the repo root:

    .venv/bin/python -m tests.ingestion.test_pdf_extract

Each test is a function. `assert` stops with an error if the condition is False.
If nothing is printed except "ok" lines, everything passed.
"""

import re
import sys
from pathlib import Path

from app.ingestion import pdf_extract

# The PDFs are gitignored (they may be private), so they live in data/raw/.
RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
LONG_PDF = RAW / "SOLVED-Commitment-Guide.pdf"
RESUME_PDF = RAW / "ron.pdf"


def one_word_percent(text):
    lines = [line for line in text.split("\n") if line.strip()]
    one_word = sum(1 for line in lines if len(line.split()) == 1)
    return 100 * one_word // max(1, len(lines))


def test_pages_and_metadata():
    pages = pdf_extract.load_pdf(LONG_PDF)
    assert len(pages) == 87, f"expected 87 pages, got {len(pages)}"
    first = pages[0].metadata
    assert first["page"] == 0 and first["page_label"] == "1"
    assert first["total_pages"] == 87
    assert first["source"].endswith("SOLVED-Commitment-Guide.pdf")
    assert first["extractor"] in {"pdftotext", "pypdf"}


def test_text_is_readable():
    # The old loader gave 94% one-word lines. Anything under 30% is a clear win.
    pages = pdf_extract.load_pdf(LONG_PDF)
    text = "\n".join(page.page_content for page in pages)
    assert one_word_percent(text) < 30, "text is still shattered into single words"
    assert not re.search("[ﬀ-ﬆ]", text), "ligature characters left in text"
    assert "fixing" in text, "expected the word 'fixing' spelled normally"


def test_resume_words_not_split():
    # The old loader gave "Ja v a" and "Spr ing Boot".
    text = "\n".join(p.page_content for p in pdf_extract.load_pdf(RESUME_PDF))
    assert "Spring Boot" in text, "'Spring Boot' came out split"


def test_fallback_when_pdftotext_missing():
    # Pretend pdftotext is not installed and check we still get pages via pypdf.
    original = pdf_extract.pdftotext_available
    pdf_extract.pdftotext_available = lambda: False
    try:
        pages = pdf_extract.load_pdf(LONG_PDF)
    finally:
        pdf_extract.pdftotext_available = original  # always put it back
    assert len(pages) == 87
    assert pages[0].metadata["extractor"] == "pypdf"


def test_loader_class_matches_langchain_shape():
    pages = pdf_extract.PdfLoader(str(LONG_PDF)).load()
    assert len(pages) == 87


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"ok    {test.__name__}")
        except Exception as error:  # AssertionError or anything unexpected
            failed += 1
            print(f"FAIL  {test.__name__}: {error!r}")
    sys.exit(1 if failed else 0)
