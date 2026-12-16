Vision: chatbot that talks to your documents, then scale it (more document types, more users, other RAG patterns), each step tied to a real problem. Curriculum: docs/curriculum.md (Module 4).

## 2026-12-13: Loading documents and first pipeline (Unit 4.2)
- Built: simple RAG in `units/unit-4.07-first-rag-pipeline/main_rag_01.py` (load PDF, chunk, embed locally, store in Chroma, retrieve, answer with Claude). Metrics version in `units/unit-4.07-first-rag-pipeline/main_rag_metrics_01.py`. Web scraper in `scripts/scrape_page.py` that saves pages as Markdown with title, source, date.
- Learned: cleaning must keep structure; metadata (title, source, page, date) must travel with text or citations are impossible; embeddings turn meaning into numbers; "answer only from context" reduces made-up answers.
- Improve next: keep page numbers at load time; add tests and fix 5 ruff errors; install mypy; build a small eval question set; merge the three copies of the RAG code.
- Commit: uncommitted (last commit aaf6453)
