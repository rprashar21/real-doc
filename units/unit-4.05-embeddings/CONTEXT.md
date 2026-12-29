# Unit 4.05: Embeddings and semantic search

- Curriculum: [Module 4, Part 1, Days 30-31](../../docs/curriculum.md)
- Status: complete for local models. Two models compared (English and multilingual), Hindi and Hinglish tested, mixing tested. Hosted models and prices not tested.
- Reads: chunks from Unit 4.04.
- Does: `embed` (local model `all-MiniLM-L6-v2`, 384 numbers per chunk), `search` (cosine similarity, top k), `keyword_search` (exact-word baseline for comparison).
- Writes: nothing stored. Vectors live in memory. Unit 4.6 adds the vector database.
- Code: `app/ingestion/embeddings.py`. Tests: `tests/ingestion/test_embeddings.py` (6 of 6). Demos in this folder: `try_search.py`, `try_models.py`.
- Check: the curriculum Outcome (explain semantic search, choose a model, predict failures). Findings are in `notes.md`.
- Open: a hosted model, native-speaker review of the Hindi questions, a minimum-score threshold, a real document with hundreds of chunks. The multilingual model reads only 128 word pieces, so it needs smaller chunks than our 800 characters.
