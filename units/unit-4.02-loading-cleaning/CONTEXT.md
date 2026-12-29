# Unit 4.02: Loading and cleaning documents

- Curriculum: [Module 4, Part 1, Days 26-27](../../docs/curriculum.md)
- Status: complete. The `to_remove` list is now applied to the vector database (Unit 4.6, `ingest_to_database`). Change tracking, ligature and double-space fixes are done and tested.
- Reads: `spec.md` (curriculum text), files to load (TXT, MD, PDF, DOCX).
- Does: load files, clean text (null characters, repeated headers and footers, page numbers), attach metadata (title, source, doc_type, date).
- Writes: cleaned pages with metadata. Code: `app/ingestion/cleaning.py`, `loaders.py`, `change_tracking.py`, `pipeline.py`. Run it with `scripts/run_ingestion.py`.
- Check: the curriculum Outcome (clean text with useful details attached). Findings are in `notes.md`.
