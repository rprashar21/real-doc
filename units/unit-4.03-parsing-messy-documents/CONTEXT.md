# Unit 4.03: Parsing messy documents

- Curriculum: [Module 4, Part 1, Day 28](../../docs/curriculum.md)
- Status: in progress. Untested: tables, multi-column pages, a layout-aware parser, a vision model, OCR.
- Reads: PDFs to compare.
- Does: `loader_compare.py` runs one PDF through several loaders. The extractor is now pdftotext with a pypdf fallback.
- Writes: findings in `notes.md`. Extractor code: `app/ingestion/pdf_extract.py`. Checks: `tests/ingestion/test_pdf_extract.py`. PDFs for testing live in `data/raw/` (gitignored).
- Check: the curriculum Outcome (clean text from messy documents, tables and scans included). `test_resume_words_not_split` fails today: it looks for `documents/ron.pdf` and the file is in `doc-sample/`.
