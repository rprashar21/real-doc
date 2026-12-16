# Unit 4.07: Your first RAG pipeline

- Curriculum: [Module 4, Part 1, Days 34-35](../../docs/curriculum.md). Also uses the Unit 4.4 to 4.6 pieces (chunk, embed, store).
- Status: reference scripts only.
- Reads: one PDF in `data/raw/` (set in `main_rag_01.py`), an Anthropic API key in `.env`.
- Does: load PDF, chunk by words with overlap, embed locally (all-MiniLM-L6-v2), store in Chroma (`data/vectorstore/`), retrieve the top 3, answer with Claude from that context only. `main_rag_metrics_01.py` adds timing and token metrics.
- Writes: the answer, printed. Target: `app/pipeline.py` plus `app/retrieval/` and `app/generation/`.
- Check: the curriculum Outcome (a working pipeline that answers from documents). Open: page numbers are lost at load time, no tests, no eval set (`docs/journal.md`).
