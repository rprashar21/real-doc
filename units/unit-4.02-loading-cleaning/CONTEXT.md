# Unit 4.02: Loading and cleaning documents

- Curriculum: [Module 4, Part 1, Days 26-27](../../docs/curriculum.md)
- Status: in progress. Open: content hashing for duplicates, updates and deletes (`tasks/todo.md`, items 7 and 8).
- Reads: `spec.md` (curriculum text), files to load (TXT, MD, PDF, DOCX).
- Does: load files, clean text (null characters, repeated headers and footers, page numbers), attach metadata (title, source, doc_type, date).
- Writes: cleaned pages with metadata. Code is in `building-rag/chatbot_rag.py` for now. It moves to `app/ingestion/cleaning.py` and `loaders.py` in Phase 3.
- Check: the curriculum Outcome (clean text with useful details attached). Findings are in `notes.md`.
