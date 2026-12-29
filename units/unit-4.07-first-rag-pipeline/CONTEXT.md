# Unit 4.07: Your first RAG pipeline

- Curriculum: [Module 4, Part 1, Days 34-35](../../docs/curriculum.md). Uses 4.2 to 4.6.
- Status: test bench built (Streamlit UI plus step logs). Use case 1: company policy Q&A. Browser upload path not yet tried by the user. Older reference scripts `main_rag_01.py` and `main_rag_metrics_01.py` remain and are not wired to the new code.
- Reads: uploaded files, `OPENAI_API_KEY` and `OPENAI_MODEL` from `.env`.
- Does: scan, load, clean, chunk, embed, store, retrieve, prompt, answer. Each step logged.
- Writes: `data/ui_sessions/<id>/` (uploads, vectorstore, manifest), `data/logs/<id>.jsonl` (both gitignored).
- Code: `app/rag/`, `app/logging_utils.py`, `ui/streamlit_app.py`. Check: `.venv/bin/python -m tests.rag` (8 of 8).
- **Start here: `test-steps-unit-4.07/README.md`**, a simplified learning copy (flow, file map, run, debug, sessions, bad-answer flowchart). The fuller tested version is `app/rag/` plus `ui/streamlit_app.py`.
- Open: eval set (4.9), tuned score floor, citations check, more use cases, PDF through the UI.
