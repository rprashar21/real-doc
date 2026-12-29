# Plan: restructure the repo

Status: Phases 0 to 2 done on branch `chore/restructure` (5 local commits, not pushed). Next: Phase 3 (graduate the first code), waiting for your go-ahead.

## What this repo is
- Goal: production-ready chatbot over your documents, built while you learn Module 4 (`docs/curriculum.md`: 26 units in 4 parts: simple RAG, advanced RAG, evals, security).
- Done: Units 4.2 and 4.3 (load, clean, parse). Simple RAG works end to end in `main_rag_01.py` (pypdf, MiniLM embeddings, Chroma, Claude).
- Older direction still in `app/` and `ui/`: upload a book to Azure Blob, extract, summarize. Half built. By reading (not running): `app/ingestion/chunking.py` has `chunks = List[str] = []` and `summary.py` calls `chunk_pages` without importing it.

## Problems today
- 4 copies of the same RAG idea: `main_rag.py`, `main_rag_01.py`, `main_rag_metrics_01.py`, `building-rag/chatbot_rag.py`.
- Learning scripts and app code share the root. `building-rag/` imports by working directory (`from pdf_extract import ...`), so it only runs from inside that folder.
- Docs scattered: root (`guide.md`, `how_we_build.md`, `rag-pipeline_spec.md`) and `docs/`. README lists files that do not exist (`chat.py`, `vector_store.py`, Dockerfiles).
- Hyphenated scripts (`loader-compare.py`, `sample-ckeck.py`) cannot be imported.
- Hard-coded paths (`./chroma_db`, `ron-aadhar.pdf`, `./doc-sample`). No `.env.example`. No pytest, ruff or mypy in `pyproject.toml`.

## ICM: where it fits
ICM = Interpretable Context Methodology ([arXiv 2603.16021](https://arxiv.org/abs/2603.16021)). Numbered folders are stages. Each has a `CONTEXT.md` contract: reads, does, writes, check. A human reviews each stage's output. Source: a search summary, not the full paper.
- Fits: how we build. The curriculum is an ordered list of units, you review each one, and Claude only needs that unit's context.
- Does not fit: the app's Python code. A folder name starting with a digit cannot be imported with a normal `import`. The query path has branches and loops (routing 4.13, retries 4.14). ICM stages run in a straight line.
- Decision: ICM for `units/` (workflow). Plain named packages for `app/` (runtime).

## Approaches considered
| Option | Gain | Cost |
|---|---|---|
| A. Hybrid: ICM `units/` plus `app/` packages (picked) | Imports work. One unit, one folder. Small move. | Two homes. Needs a graduation rule. |
| B. Pure ICM: numbered stage folders hold the code | Pipeline and curriculum map 1:1. | Not importable. No home for shared schemas, config, API, tests. Breaks at loops. |
| C. Tidy flat: rename and group only | Smallest change. | No place for 26 units of notes. Recreates today's mess. |

## Target layout
```
rag-doc/
├── CLAUDE.md, AGENTS.md        # rules (exist)
├── README.md                   # rewrite: real layout, run commands
├── pyproject.toml, uv.lock, .env.example (new)
├── docs/
│   ├── curriculum.md           # the sequence (exists)
│   ├── journal.md              # progress log (exists)
│   ├── architecture.md         # target design (new)
│   └── notes/                  # reference shelf, e.g. fastapi-guide.md
├── tasks/todo.md               # current plan
├── units/                      # ICM workspace: one folder per curriculum unit
│   ├── unit-4.02-loading-cleaning/
│   │   ├── CONTEXT.md          # reads / does / writes / check
│   │   ├── notes.md
│   │   ├── spec.md
│   │   └── scratch/
│   ├── unit-4.03-parsing-messy-documents/
│   ├── unit-4.04-chunking/
│   └── unit-4.07-first-rag-pipeline/
├── app/                        # runtime code, named packages (never numbered)
│   ├── main.py
│   ├── api/v1/endpoints/       # chat.py, ingest.py, health
│   ├── core/                   # config.py (+ chroma path, model names)
│   ├── schemas/                # Document, Chunk, Citation, chat models
│   ├── ingestion/              # loaders, pdf_extract, cleaning, chunking (4.2-4.4)
│   ├── retrieval/              # embeddings, vector_store (4.5-4.6; hybrid, rerank later)
│   ├── generation/             # prompt, llm, citations, "I don't know" (4.7-4.8)
│   └── pipeline.py             # ingest(path), ask(question)
├── ui/                         # Streamlit chat
├── evals/                      # added at 4.17: golden set, judges, results
├── tests/                      # mirrors app/; fixtures/ holds small committed docs
├── scripts/                    # scrape_page.py, CLI helpers
├── data/                       # gitignored: raw/ documents, vectorstore/ (Chroma)
└── legacy/book-pipeline/       # parked Azure book flow, if you agree
```
Zero-padded unit numbers so folders sort correctly.

## Rules
- `app/` never imports from `units/`.
- Graduation: a unit's reusable code moves to `app/<stage>/` when it has a test, passes ruff and mypy, and `CONTEXT.md` says where it went. Notes and experiments stay in the unit folder.
- `CONTEXT.md` per unit, 10 lines max: Curriculum link. Reads. Does. Writes. Check (the curriculum Outcome, the test command, what is still untested). Status.

## Move map
| Now | After |
|---|---|
| `main_rag.py`, `building-rag/rough-work.py` | `units/unit-4.02-loading-cleaning/scratch/` |
| `rag-pipeline_spec.md` (pasted curriculum text) | `units/unit-4.02-loading-cleaning/spec.md` |
| `docs/unit-4.2-loading-and-cleaning.md` | `units/unit-4.02-loading-cleaning/notes.md` |
| `docs/unit-4.3-parsing-messy-documents.md` | `units/unit-4.03-parsing-messy-documents/notes.md` |
| `building-rag/loader-compare.py` | `units/unit-4.03-parsing-messy-documents/loader_compare.py` |
| `sample-ckeck.py` | `units/unit-4.04-chunking/sample_check.py` |
| `main_rag_01.py`, `main_rag_metrics_01.py` | `units/unit-4.07-first-rag-pipeline/` (reference until `app/pipeline.py` exists) |
| `building-rag/pdf_extract.py`, `test_pdf_extract.py` | `app/ingestion/`, `tests/ingestion/` (graduate, already tested) |
| `building-rag/chatbot_rag.py` | split into `app/ingestion/cleaning.py` and `loaders.py` (graduate) |
| `building-rag/documents/{sample.txt,sample-doc.docx,README.md}` | `tests/fixtures/` |
| PDFs in `building-rag/` | `data/raw/` in Phase 3 (gitignored). `test_pdf_extract.py` and `chatbot_rag.py` read them in place until then. |
| root `chroma_db/` | `data/vectorstore/` in Phase 1 (gitignored). Only the moved RAG scripts use it. |
| `guide.md` | `docs/notes/fastapi-guide.md` |
| `how_we_build.md`, Azure code in `app/`, `ui/app.py` | `legacy/book-pipeline/` (Phase 2) |
| `scripts/scrape_page.py`, `app/main.py`, `app/core/config.py`, `app/api/v1/api.py` | stay |

## Steps
### Phase 0: before moving anything
- [x] Q1 (yours): park the Azure book app in `legacy/`, keep it in `app/`, or delete it? Decided: park in `legacy/book-pipeline/`.
- [ ] Q2 (yours): `ron.pdf` and `doc.pdf` are in git history. See Risks.
- [x] Commit pending work on branch `chore/restructure` (`4953026`). Not pushed.

### Phase 1: scaffold and move loose files (no app behavior change). Done.
- [x] Create the four `units/` folders, each with a `CONTEXT.md`.
- [x] `git mv` per the move map. Moves only, own commit (`9a79815`, 12 renames).
- [x] Rename hyphenated scripts to underscores.
- [x] Fix imports and path constants in moved scripts. Update old paths in `docs/journal.md` and the unit notes.
- [x] Check: all scripts compile. `loader_compare.py` and `main_rag.py` run from the repo root. `test_pdf_extract.py` gives the same result as before the moves (4 pass, 1 fail).
- Deviation: PDFs stay in `building-rag/` until Phase 3, because `test_pdf_extract.py` and `chatbot_rag.py` read them in place. `data/raw/` does not exist yet, so `main_rag_01.py` and `main_rag_metrics_01.py` still cannot find their PDFs (same as before the move).
- Found: `test_resume_words_not_split` already failed before this work. It looks for `documents/ron.pdf` and the file is in `doc-sample/`. Fix in Phase 3.
- Not checked: `ruff` and `mypy` are not installed in `.venv`, so no lint run.

### Phase 2: park the book app (Q1 decided: park). Done.
- [x] Move the Azure code, its endpoints, `ui/app.py` and `how_we_build.md` to `legacy/book-pipeline/` (`cd879ef`, 13 renames). Its `README.md` says how it worked, what is broken and how to restore it.
- [x] Edit `app/api/v1/api.py` to drop the two routers. Add health (`app/api/v1/endpoints/health.py`, served at `/api/v1/health`).
- [x] Move Azure settings out of `app/core/config.py` (the restore snippet is in the legacy README).
- [x] Add `extra = "ignore"` to the settings class. Found in the baseline: the app already failed to start, because `.env` holds API keys for other tools and the class rejects keys it does not declare. The Azure keys left in `.env` would have failed the same way.
- [x] `.vscode/launch.json`: not edited. It is untracked and local. The FastAPI config still works. The Streamlit config points at `ui/app.py`, which is gone until the chat UI exists, and is valid again then.
- [x] Check: started uvicorn with `python -m uvicorn app.main:app` (not `uv run`, which can sync dependencies). `GET /api/v1/health` returned 200. The parked upload route returns 404. `/docs` returns 200.
- Not checked: the parked code was not run.

### Phase 3: graduate the first code. Mostly done.
- [x] `pdf_extract.py` to `app/ingestion/`. Its 5 checks to `tests/ingestion/test_pdf_extract.py`. They are plain-assert, not pytest (pytest is not installed). `test_resume_words_not_split` passes now (PDFs moved to `data/raw/`).
- [x] `chatbot_rag.py` split by step, logic unchanged: `loaders.py` (load, metadata), `cleaning.py`, `change_tracking.py`, `chunking.py`, `embeddings.py`, `pipeline.py` (glue: `ingest_changes`, `chunk_documents`). CLI is `scripts/run_ingestion.py`. Unit demos are `try_chunking.py` and `try_search.py`.
- [x] Tests: `tests/ingestion/`, one file per module. Run all with `.venv/bin/python -m tests.ingestion` (37 of 37).
- [x] Same output as before the move: 88 pages, 147,302 characters, 2,362 removed, 283 chunks.
- [x] PDFs moved to `data/raw/` (gitignored). Duplicates kept in `data/old/` for you to delete. `sample_policy.md` is in `tests/fixtures/`. Vision experiment and `sample.png` are in unit 4.03.
- [x] Removed `building-rag/`.
- [ ] Add a dev group (pytest, ruff, mypy) to `pyproject.toml`. Needs an install, so it needs your go-ahead.
- [ ] Add Chroma path and model names to `app/core/config.py`. Add `.env.example`.
- [ ] Check: `ruff check`, `mypy`, `pytest`. The journal already notes 5 ruff errors to fix.
- Not committed. The changes are on branch `chore/restructure`.

### Phase 4: docs
- [ ] Rewrite the README layout section and run commands to match reality.
- [ ] Write `docs/architecture.md`: pipeline diagram, which curriculum part lands where.
- [ ] Add a short "Where things live" section to `CLAUDE.md` and `AGENTS.md` (graduation rule, `app/` never imports `units/`).
- [ ] Add a journal entry.

### Later, per unit
- [ ] New unit: create `units/unit-4.xx-name/CONTEXT.md`, experiment there, graduate into `app/<stage>/` with a test.
- [ ] `evals/` appears at Unit 4.17. `app/security/` at 4.22.
- [ ] Do not scaffold the ~20 units not reached yet.

## Risks
- Privacy: `ron.pdf` is in git history (commit ae4bdaf) and the remote is GitHub (`rprashar21/real-doc`). Correction to my first note: the unit notes and `test_pdf_extract.py` show it is a one-page resume, not an Aadhaar document. I did not open it. A resume still carries contact details. `ron-aadhar.pdf` (named in `main_rag_01.py`) is not in the repo and was never committed. Deleting `ron.pdf` from the working tree does not remove it from history. Check repo visibility. A history rewrite needs a force-push, so that is your call. `doc.pdf` is in the same commit, content unchecked.
- Moves can break hard-coded paths. Mitigation: moves in their own commit, fixes in the next, a check step per phase.
- `CONTEXT.md` costs writing time. Capped at 10 lines. Skip it for read-only units.
- Phase 2 leaves no working UI until the chat UI exists.
- Unit notes mention `building-rag/` paths that go stale. Phase 1 fixes them.

## What would change this
- Claude running units on its own, stage by stage: make `units/` full ICM (stricter contracts, review gates).
- Book app stays a goal: skip Phase 2 and put new code under `app/rag/` to avoid name clashes with `app/ingestion/`.
- Docker or packaging later: switch to a `src/` layout then. Not now: it forces packaging changes and breaks `launch.json` for no gain today.

---

# Unit 4.2: Cleaning + metadata (Days 26-27)

Scope: core cleaning + metadata. Change tracking (dupes/updates/deletes) comes later.

- [x] 1. `clean_text(text)`: remove null chars, trim trailing spaces, collapse 3+ blank lines to 2. Keep single newlines, headings, lists.
- [x] 2. `remove_repeated_lines(documents)`: per PDF file, drop lines that appear on most pages (headers/footers) and bare page numbers.
- [x] 3. `add_metadata(document, file_path)`: set `title`, `source`, `doc_type`, `date` (file modified time). `section` for .md/.docx headings if cheap, else later.
- [x] 4. Wire into `load_documents` / `main`; print before vs after for one messy page.
- [x] 6. Swap PDF extractor to pdftotext with pypdf fallback (`pdf_extract.py`, tested by `test_pdf_extract.py`).
- [ ] 7. Content hashing for duplicates/updates/deletes (Unit 4.2 "changes over time").
- [ ] 8. Optional: ligature + double-space normalization for the pypdf fallback.
- [x] 5. Try it: run on the 3 messiest docs, note every place tables/headings/layout broke (feeds Unit 4.3 parsing).

---

# DONE: finish Unit 4.2 (changes over time). Built, tested (11 + 6 checks), notes updated

Goal: on every ingest, know for each file whether it is new, unchanged, updated, deleted or a duplicate, so we only re-process what changed. This saves embedding cost and stops stale or doubled answers.

Honest limit: there is no vector database yet (Unit 4.6), so "delete from the index" cannot really happen. We track state in a manifest file and list what must be removed. Unit 4.6 plugs the removal in.

- [x] a. `file_hash(path)`: SHA-256 of the file's bytes, read in blocks so big files do not fill memory.
- [x] b. Manifest `data/manifest.json` (gitignored): `{source: {hash, size, ingested_at, pages}}`. Load and save helpers.
- [x] c. `plan_ingest(folder, manifest)`: a pure function returning `new`, `updated` (same path, new hash), `unchanged`, `deleted` (in manifest, gone from disk), `duplicates` (same hash, different path). Pure means easy to test.
- [x] d. Apply the plan: only `new` and `updated` files go through load and clean. `deleted` and the old version of `updated` go to a `to_remove` list that is printed and saved.
- [x] e. Old item 8: ligature fix (an explicit map for fi, fl, ff, ffi, ffl, not full Unicode NFKC, which would also rewrite characters like the fraction one-half) and collapse double spaces, with tests.
- [x] f. `test_change_tracking.py` (plain `assert`): builds temporary folders and checks each of the five states.
- [x] g. Update the 4.2 notes: a state diagram, business case (do not re-embed unchanged files), interview Q&A. Comments on every function.

Added beyond the plan: a `renamed` state (rename would otherwise cost a re-embed), `load_file` split out of `load_documents`, and `python chatbot_rag.py --changes`.

# THEN: finish Unit 4.3 with a separate failure-lab program. DEFERRED by you ("we will come later")

Instead for now: `units/unit-4.03-parsing-messy-documents/parser-options.md` (before and after samples, when to use each, cost, time, upkeep). Its code is illustrative and not run. Open decisions when we return: install Tesseract, synthetic or real test files, include Docling and a vision call.

Goal: one program, `units/unit-4.03-parsing-messy-documents/loader_lab.py`, that takes any file and shows which loader works, where it fails, which pages need OCR, and what OCR recovers. It builds on `loader_compare.py`.

- [ ] a. Test files: one with a table, one with two columns, one scan (image-only PDF), one broken or encrypted PDF.
- [ ] b. Per-page failure report: empty text, share of one-word lines, split-word score (many single-letter pieces, like "Spr ing"), ligatures, load errors.
- [ ] c. OCR path: render a page to an image with `pdftoppm` (already installed), read it with Tesseract (NOT installed yet), compare with the plain text extraction.
- [ ] d. Optional, only if you approve: Docling as the layout-aware parser (heavy install).
- [ ] e. Optional, only if you approve: a vision model on one page (needs an API key, costs a little per page).
- [ ] f. Replace "not tested" in the 4.3 notes with measured results. Tests for the failure detector.

# Unit 4.4: Chunking (Day 29). DONE (code, tests, notes). Decisions made: characters, synthetic sample_policy.md

You will add a Markdown file with real headings for the section-split try-it. Plan below stays as written. Size unit (characters or tokens) not decided yet.

Why chunk: whole documents are too big to search precisely or send to the model. We cut cleaned pages into passages, each carrying its labels.

Tools already installed: `langchain_text_splitters`, `tiktoken`.

- [x] 1. `unit-4.04-chunking/notes.md` skeleton with ELI5 and diagrams (fixed size vs sections, size vs overlap).
- [x] 2. Fixed-size splitter: `RecursiveCharacterTextSplitter` (tries paragraphs, then lines, then sentences, then words, so ideas stay together). Start: 800 characters, 100 overlap. Each chunk inherits the page metadata and gets `chunk_index`.
- [x] 3. Section splitter: `MarkdownHeaderTextSplitter` for `.md` (and DOCX headings if we convert). Adds `section` metadata. PDFs from `pdftotext` have no heading markers, so no sections there (known limit, Unit 4.3).
- [x] 4. Keep the labels: every chunk carries `title`, `section` (if any), `source`, `page`, `chunk_index`. A helper shows them as a one-line label above the text.
- [x] 5. Try it (curriculum): split the same document both ways, read 5 chunks from each, judge which makes sense alone. Record findings in the notes.
- [x] 6. Tests (plain `assert`, like `test_pdf_extract.py`): chunk size limit respected, overlap present, metadata kept, section filled for Markdown.
- [x] 7. Update the unit's `CONTEXT.md`. Comments on every new function.

Where: `app/ingestion/chunking.py` (graduated).

Decisions to confirm: which document for the section split, and characters vs tokens for size.

# Unit 4.5: Embeddings and semantic search (Days 30-31). DONE (code, tests, notes)

- [x] `app/ingestion/embeddings.py`: local `all-MiniLM-L6-v2`, `embed`, `search` (cosine), `keyword_search` baseline.
- [x] `tests/ingestion/test_embeddings.py`: 5 of 5.
- [x] `units/unit-4.05-embeddings/notes.md` and `CONTEXT.md`.
- [x] Second model (`paraphrase-multilingual-MiniLM-L12-v2`), Hindi and Hinglish test, mixing test: `units/unit-4.05-embeddings/try_models.py`. Notes reordered to the curriculum with an Outcome check.
- [ ] Not done: a hosted model and prices, native-speaker review of the Hindi questions, minimum-score threshold, retest on a real document with hundreds of chunks.
- [ ] Replace `sample_policy.md` with a real Markdown file when you have one.
- Next in curriculum: Unit 4.6 (vector database). It also connects `to_remove` from 4.2.

# Unit 4.6: Vector databases (Days 32-33). DONE on Chroma (code, tests, notes)

- [x] `app/ingestion/vector_store.py`: collection with the embedding model recorded and checked, upsert with stable ids, filters (`doc_type`, `date_num`), delete and rename by `doc_key`, `apply_plan`.
- [x] `ingest_to_database` in `pipeline.py`: own manifest, empty database ignores a stale manifest, delete before add, manifest saved only after the write.
- [x] `doc_key` added to every loaded Document (relative path, same key as the manifest).
- [x] `tests/ingestion/test_vector_store.py`: 11 of 11, temporary folders only.
- [x] Demos: `units/unit-4.06-vector-databases/try_vector_db.py`, `try_scale.py`. Notes and `CONTEXT.md`.
- [ ] Not done: pgvector (needs Postgres, Docker is installed, ask first), LangChain wrapper (`langchain-chroma` not installed), real embeddings at scale, backups.
- [ ] Not added: a `--store` flag in `scripts/run_ingestion.py`. The demo script uses the pipeline function.
- Next in curriculum: Unit 4.7 (first RAG pipeline). `units/unit-4.07-first-rag-pipeline/main_rag_01.py` has its own Chroma code and should switch to `vector_store.py`.


# Notes format: guided tutorials (sample on 4.6, awaiting your review)

- [x] Weaknesses of current notes identified, template proposed in `docs/notes-template.md`.
- [x] Unit 4.6 rewritten as the sample (`notes.md`, new `try_tiny.py`).
- [ ] You review the format. Then apply to 4.1 to 4.5 (one unit at a time, each with a small runnable script). Not started.

# Unit 4.7: first RAG pipeline + Streamlit test UI (PLAN, awaiting your OK)

Use case 1: company policy Q&A. UI: Streamlit. LLM: OpenAI (key present in `.env`, not printed). Logs: on screen and in `data/logs/*.jsonl`.

## Design
- Upload files in the UI, saved to a **session folder** `data/uploads/<session>/` (gitignored). Own collection and manifest per session, so tests never touch `data/vectorstore` or your real manifest.
- One pipeline function per step, each returns its result **and** a log record (step name, inputs, counts, seconds, sample output):
  1. scan (4.2 plan: new/updated/unchanged/...), 2. load, 3. clean (chars removed), 4. chunk (count, min/avg/max, table chunks), 5. embed (model, dims, seconds), 6. store (stored, total), 7. retrieve (question, filter, top-k hits with scores), 8. prompt (exact text sent), 9. answer (model, tokens in/out, seconds).
- Score floor: if best score is below a setting, answer "not found" **without calling the LLM** (tests the 4.8 idea early; threshold untuned, shown in sidebar).
- Prompt: "answer only from the passages, cite [file, section], say you do not know otherwise".

## Files (new)
- `app/logging_utils.py`: `StepLog` helper, writes JSON lines, returns records for the UI.
- `app/rag/pipeline.py`: `ingest_session(...)` and `answer_question(...)` reusing `app/ingestion/*` unchanged (`ingest_to_database`, `search`, `chunk_documents`).
- `app/rag/generation.py`: OpenAI call. Model name from `.env` (`OPENAI_MODEL`), no default guessed silently: I will check current model names in OpenAI docs first.
- `ui/streamlit_app.py`: sidebar (upload, model, top_k, score floor, doc_type filter, reset), chat area, one expander per step with the log.
- `tests/rag/test_pipeline.py`: fake LLM, temp folders: floor skips LLM, prompt contains only retrieved text, logs have every step.
- `tests/fixtures/` policy files reused. Notes: `units/unit-4.07-first-rag-pipeline/notes.md` in the new tutorial format, plus CONTEXT.md.
- Run: `.venv/bin/streamlit run ui/streamlit_app.py`.

## Checks
- Existing 56 tests still pass. New tests pass.
- I run the pipeline headless against the policy fixtures with a **real** OpenAI call (a few cents at most) and paste the real log. I will not run the browser UI myself unless you ask; you run it and tell me what you see.

## Not covered (said up front)
- No answer-quality eval set yet (4.9). Judging answers is by eye.
- PDF tables stay flattened. Hosted prices unchecked, so the UI shows tokens, not dollars.
- Streamlit reruns the script on every click, so heavy objects (models, collection) need caching. Handled with `st.cache_resource`.

# Unit 4.7 build: DONE except your browser test
- [x] `app/logging_utils.py`, `app/rag/pipeline.py`, `app/rag/generation.py`, `ui/streamlit_app.py`, config fields, `apply_plan(vectors=)`.
- [x] `tests/rag/` 8 of 8, `tests.ingestion` 56 of 56. Real headless run with `gpt-5.4-mini` (3 questions, 2 LLM calls).
- [ ] You: run the UI, upload files, try the experiments in `notes.md` section 5.
- [ ] Next: more use cases (financial tables, multilingual, PDF), eval set (4.9), citation check, tune floor.
- [ ] DEFERRED (you chose flow and code first): design note `docs/design-shared-knowledge-base.md`. Sessions to real users: shared company KB (one collection, access metadata filter on every search) vs per-user workspace (namespace per user from login). Also: chat history in a DB, cleanup of orphan `data/ui_sessions/` folders, session id surviving a refresh.

# Unit 4.7: learning copy `test-steps-unit-4.07/` (built)
- [x] Flat, standalone copy: 9 step files, `pipeline.py`, `steplog.py`, `run_cli.py`, `ui.py`, `test_steps.py` (4 of 4), README with flow, debug guide, sessions, dropped features.
- [x] Old `step-guide.md` folded into the README and removed. `scripts/debug_ingest.py` replaced by `run_cli.py` and removed.
- [ ] Risk: the learning copy and `app/` can drift. The copy is not covered by `tests/ingestion`. 20 vs 19 chunks on the two fixtures, cause not investigated.
- [ ] Not tested: DOCX (fixture is empty), browser upload, IntelliJ debug setup.

## Learning copy: apply the "simple Python" rules (approved, done)
Folder: units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/. Behaviour must not change; test_steps.py stays green.

Audit found (dense constructs the rules ask to avoid):
- [x] step1_scan.py: dict/list comprehensions in scan() and make_plan() -> plain for-loops
- [x] step4_chunk.py: nested loop with inline `for ... if ... else` and a chained heading expression -> split into small named steps
- [x] step8_prompt.py: nested conditional in `place`/`label` -> if/else lines
- [x] pipeline.py: list comprehensions, `{**plan, ...}`, `new_manifest.update({...})`, inline `... if sizes else []` -> loops and named variables
- [x] steplog.py, step2_load.py, run_cli.py, ui.py: remaining comprehensions, `**`, lambda, inline ternaries -> loops/named variables
- [x] Keep (library or needed): `**details` kwargs in record(), RecursiveCharacterTextSplitter. Explain each in a one-line Java comparison.

Inspectability (new):
- [x] run_cli.py `--show`: print in full, per stage: cleaned text of each file, every chunk (index, section, length, text), retrieved hits with scores, the exact model input (instructions + user text)
- [x] ui.py already has a chunk viewer; add "Model input" and "Retrieved" full text in the Ask tab if missing

Verify with expected results:
- [x] README: "Verify each step" table, small example (tests/fixtures/sample_policy.md) with expected counts/values (only numbers I have run)
- [x] test_steps.py: add per-step asserts (scan plan, clean, chunk sizes <= 800, prompt contains passage numbers)
- [x] Run: test_steps.py, -m tests.ingestion (56), -m tests.rag (10), em dash scan

## Pipeline bottleneck analysis + YouTube script (done: reason-only, 30 min, developers new to RAG)
Goal: find where the pipeline is slow, costly or gives bad answers (measured, not guessed), then write a spoken script for the user's channel: RAG key points, code walkthrough, business scenarios, how to zoom in on each.

Part A: bottleneck analysis (measure first)
- [x] Time every step from the log records: small file (sample_policy.md), a large real PDF fixture (not ron.pdf), and the ask path with real OpenAI calls (a few cents)
- [x] Separate cold start (embedding model load) from warm run; chunks per second for embed; Chroma upsert and query time; OpenAI latency and tokens per call
- [x] Quality bottlenecks already seen: clean step flattens code indentation; fixed-size chunking vs code and tables; lone-heading chunks; English-first embeddings (Sunday/Hindi miss, rank 10 of 12); score floor 0.30 untuned; top_k noise; no eval set, no reranker
- [x] Operational: per-tab Streamlit session, no concurrency test, manifest vs database consistency, whole-file re-ingest on any edit, LLM token cost
- [x] Report: table of measured numbers, ranked bottlenecks, "not measured" list. Extrapolations marked as estimates

Part B: script
- [x] File: units/unit-4.07-first-rag-pipeline/youtube-script.md (spoken lines, [ON SCREEN] cues, rough timings)
- [x] Outline: hook; RAG in plain words; the 9-step flow; code walkthrough with rag-sample-main.py; measured bottlenecks; business scenarios (policy Q&A, code docs, maths/physics books, financial tables, multilingual, long PDFs, FAQ/support) each as symptom -> step -> fix -> how to measure; eval and monitoring; recap and call to action
- [x] Only numbers from our runs. No client names, no ron.pdf content. Human review before publishing
- [x] Run ai-tells pass on the finished script

Deviations: user chose reason-only, so no new timings were taken. Files: units/unit-4.07-first-rag-pipeline/bottleneck-analysis.md and youtube-script.md. Script needs human review and number re-check before publishing.
