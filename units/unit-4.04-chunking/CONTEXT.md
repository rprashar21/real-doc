# Unit 4.04: Chunking

- Curriculum: [Module 4, Part 1, Day 29](../../docs/curriculum.md)
- Status: complete for Markdown and plain text. Size splitting works for PDFs. No section splitting for PDFs (no heading markers).
- Reads: cleaned Documents from Units 4.02 and 4.03, or a Markdown file (`tests/fixtures/sample_policy.md` and `sample_financial.md`, both made up).
- Does: `chunk_by_size` (800 characters, 100 overlap), `chunk_by_sections` (Markdown headings, then size), `chunk_with_tables` (tables kept whole, header repeated, caption and section attached), `merge_overlaps` (removes repeated overlap text from retrieved chunks), `label` (one-line label), `number_chunks`.
- Writes: chunks as LangChain Documents with `title`, `section`, `source`, `page`, `chunk_index`, `start_index`. Code: `app/ingestion/chunking.py`. Demos: `try_chunking.py`, `try_tables.py` in this folder. `pipeline.py` picks the splitter per file type.
- Check: `.venv/bin/python -m tests.ingestion.test_chunking` from the repo root (17 of 17). Try-it findings are in `notes.md`.
- Open: characters vs tokens, merging tiny sections, and whether the split improves answers (needs Unit 4.7 onward).
- `sample_check.py` is the early toy with six sentences. Kept for reference.
