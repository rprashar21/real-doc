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

### Phase 3: graduate the first code
- [ ] `pdf_extract.py` to `app/ingestion/`. Its 5 checks to `tests/ingestion/test_pdf_extract.py` (pytest).
- [ ] Split `chatbot_rag.py` into `cleaning.py` and `loaders.py`. No logic changes.
- [ ] Add a dev group (pytest, ruff, mypy) to `pyproject.toml`.
- [ ] Add Chroma path and model names to `app/core/config.py`. Add `.env.example`.
- [ ] Remove the empty `building-rag/`.
- [ ] Check: `uv run ruff check .`, `uv run mypy .`, `uv run pytest`. The journal already notes 5 ruff errors to fix.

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
