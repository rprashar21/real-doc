# Unit 4.06: Vector databases

- Curriculum: [Module 4, Part 1, Days 32-33](../../docs/curriculum.md)
- Status: complete on Chroma. pgvector is compared in `notes.md` with code, not run. LangChain's vector store wrapper not used (`langchain-chroma` is not installed).
- Reads: chunks from Unit 4.04, vectors from Unit 4.05, the change plan from Unit 4.02.
- Does: store chunks with vectors and metadata, search with filters (by type, by date number), delete and relabel by `doc_key`, keep the database current from the plan (delete before add, manifest saved last).
- Writes: `data/vectorstore` (Chroma, gitignored), manifest `data/vectorstore_manifest.json`. Code: `app/ingestion/vector_store.py`, `ingest_to_database` in `app/ingestion/pipeline.py`.
- Check: `.venv/bin/python -m tests.ingestion.test_vector_store` (11 of 11, temporary folders only). Demos: `try_tiny.py` (8 chunks, carries the tutorial), `try_vector_db.py`, `try_scale.py`. `notes.md` follows the guided-tutorial format in `docs/notes-template.md`.
- Open: a server database (pgvector), real embeddings at scale, backups, concurrent writers.
