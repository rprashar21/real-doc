# test-steps-unit-4.07: the RAG flow, small enough to read and debug

**What this is:** a simplified, standalone **learning copy** of the pipeline from Units 4.2 to 4.7. About 450 lines (code and comments) in the nine step files plus `pipeline.py`, 750 with the UI, CLI and tests. One file per step, a `print` line per step. It does not import from `app/`.

**Two versions exist. Do not mix them up.**

| | This folder (learning copy) | `app/` + `ui/streamlit_app.py` (fuller version) |
|---|---|---|
| Purpose | Understand the flow by reading and debugging | Tested building blocks for the real app |
| Tests | `test_steps.py` (4) | `tests/ingestion` (56) and `tests/rag` (10) |
| Data | `data/test_steps/<session>/` | `data/ui_sessions/<session>/` |
| Extra features | none | rename/duplicate detection, header/footer removal, table-aware chunking, overlap merge, PDF fallback |

They can drift apart. The learning copy is not covered by the `app/` tests.

## The flow

```
INGEST   (pipeline.py: ingest)
  upload ──> 1 scan ──> 2 load ──> 3 clean ──> 4 chunk ──> 5 embed ──> 6 store
             what       text +     tidy       ~800 char    384        Chroma +
             changed?   labels     text       passages     numbers    manifest

ASK      (pipeline.py: ask)
  question ──> 7 retrieve ──> 8 prompt ──> 9 answer ──> 10 verify (Unit 4.8)
               nearest        score too    OpenAI,       every sentence cited
               chunks         low? stop    tokens        and backed by its passage?
```

## Where to read, in this order

| # | File | Step | One-line job |
|---|---|---|---|
| 0 | `pipeline.py` | all | **Read first.** Calls the nine steps in order and logs each. |
| 0 | `steplog.py` | logging | `record(...)`: print a line, keep it in a list, append a JSON line to `log.jsonl`. |
| 1 | `step1_scan.py` | scan | Hash files, compare with `manifest.json`: new / updated / unchanged / deleted. |
| 2 | `step2_load.py` | load | Read md, txt, pdf (one doc per page), docx into `{"text", "meta"}` dicts. |
| 3 | `step3_clean.py` | clean | Ligatures, odd spaces, blank lines. |
| 4 | `step4_chunk.py` | chunk | Cut at headings (md), then into ~800-character pieces with 100 overlap. |
| 5 | `step5_embed.py` | embed | Text to 384 numbers (all-MiniLM-L6-v2). |
| 6 | `step6_store.py` | store | Delete old chunks of changed files, upsert new ones into Chroma. |
| 7 | `step7_retrieve.py` | retrieve | Embed the question, get the nearest chunks, score = 1 - distance. |
| 8 | `step8_prompt.py` | prompt | Below the score floor: stop. Otherwise build the exact prompt. |
| 9 | `step9_answer.py` | answer | OpenAI Responses API. Key from `.env`, never printed. |
| 10 | `step10_verify.py` | verify | Unit 4.8. Checks each answer sentence against the passage it cites. Splits evidence from the model's own note. Recognises "not found". |
| | `app.py` | | **The full app.** Streamlit, tabs for Start here, Layers, Ask, Map of meaning, To production. |
| | `run_cli.py` | | Upload (copy files) + ingest + optional question, no browser. |
| | `ui.py` | | Streamlit page: upload, ask, step logs, chunk viewer. |
| | `test_steps.py` | | 4 checks with a fake LLM, no cost. |

A **doc** is `{"text": ..., "meta": {"doc_key": "policy.md", "doc_type": "md", "page": 3}}`.
A **chunk** is the same shape plus `chunk_index` (and `section` for Markdown).

## Run the app (start here)

```
.venv/bin/streamlit run units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/app.py
```

1. Sidebar: **Load sample documents**.
2. **Layers** tab: Load, Clean, Chunk, Embed, Store, with real data from your files.
3. **Ask** tab: click an example. "Retrieval only" is free and quotes the best passage. "OpenAI model" needs `OPENAI_API_KEY` in `.env` and a model name.
4. **Map of meaning**: your question lands among the chunks.
5. **To production**: what is built, partial and missing.

Try the trap question ("parental leave policy"). The app should say it cannot find the answer.

## Run it

From the repo root. Use the project `.venv`.

```
# UI (default http://localhost:8501; if busy, Streamlit prints the real address)
.venv/bin/streamlit run units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/ui.py
#   --server.port 8600    another port       Ctrl+C    stop it

# No browser: copy a file in, ingest, optionally ask (--ask calls OpenAI and costs a little)
.venv/bin/python units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/run_cli.py tests/fixtures/sample_policy.md
#   --session NAME    reuse a session (2nd run says "unchanged"; edit the file for "updated")
#   --ask "..." --model <id>
#   --show            print cleaned text, every chunk, the hits and the exact model input in full

# Checks
.venv/bin/python units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/test_steps.py
```
`OPENAI_API_KEY` goes in `.env`. `OPENAI_MODEL` is optional (the UI has a box). Avoid `ron.pdf`: it is a resume and its text would land in the logs.

## Verify each step (small example)

Input: `tests/fixtures/sample_policy.md` (2,295 characters), one new session. Run `run_cli.py` on it with `--show`. What you should see (numbers from a real run):

| Step | Look at | Expected |
|---|---|---|
| 1 scan | terminal line `[1_scan]` | `new: ['sample_policy.md']`, the other three lists empty. Run again with the same `--session`: `unchanged` instead |
| 2 load | `[2_load]` | `documents: 1`, `failed: []` |
| 3 clean | `[3_clean]` and `--show` | chars 2295 -> 2294 (1 character removed, cause not checked) |
| 4 chunk | `[4_chunk]` and `--show` | 10 chunks, sizes min 20, avg 227, max 446. Sections run `Acme Travel and Expense Policy`, `1. Booking travel`, `1.1 Flights`, `1.2 Hotels` ... `4. Lost receipts`. `1. Booking travel` and `2. Daily expenses` are 20-character lone headings (a known weakness) |
| 5 embed | `[5_embed]` | `vectors: 10`, `dimensions: 384` |
| 6 store | `[6_store]` | `chunks_stored: 10`, `total_in_database: 10`. Second run: `chunks_stored: 0` |
| 7 retrieve | ask "How much can I spend on a hotel per night?" | best hit `1.2 Hotels`, score 0.768. Next: `2.1 Meals` 0.413 |
| 7 (no match) | ask "What is the capital of France?" | best score 0.088, below the 0.30 floor |
| 8 prompt | `--ask ... --show` | passage `[1] (sample_policy.md, 1.2 Hotels)`, text ends with `Question: ...`. Below the floor: "model NOT called" |
| 9 answer | answer line | cites `[1]`. Needs OpenAI, so the wording varies |

Steps 1 to 4 and 8 have their own check in `test_steps.py`. Steps 5, 6, 7 (no score values) and 9 (fake model) are covered only by the whole-flow checks.

## Debug it in IntelliJ / PyCharm

**Run configuration (once):** Python, **script path** `.../test-steps-unit-4.07/run_cli.py`, parameters `tests/fixtures/sample_policy.md --session mydebug`, working directory = repo root, interpreter = project `.venv`. Click the bug icon.

**Breakpoints, in running order** (step into with F7, over with F8):

| Where | What to look at |
|---|---|
| `run_cli.py`, line marked `breakpoint 1` | `copied`: the "upload" is a file copy |
| `run_cli.py`, `breakpoint 2`, then F7 | you land in `pipeline.ingest` |
| `pipeline.py`, each `# ---- N` comment | `current`, `plan`, `docs`, `chunks`, `vectors[0][:5]` |
| `steplog.py`, `record` | `rec`: what gets printed and written |
| `step1_scan.py`: `make_plan` | the four lists |
| `step4_chunk.py`: `chunk` | `part`, `section`, `chunk_text`, `chunk_index` |
| `step6_store.py`: `store` | the delete loop, then `upsert` |
| `pipeline.py`: `ask` | `hits`, then `user_text` (exactly what the model sees) |

Streamlit tip: it re-runs the whole `ui.py` on every click, so a breakpoint in `ui.py` hits again and again. Breakpoints in the step files hit only when that step runs. The CLI is easier for first reading.

**Debug the UI:** second run configuration, Python, **Module name** `streamlit` (not Script path), parameters `run units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/ui.py --server.headless true --server.fileWatcherType none`, working directory = repo root, interpreter = project `.venv`. Click the bug icon, open http://localhost:8501 yourself, then click in the page. Good breakpoints: `ui.py` at `ingest(folder, log)` (upload) and at `ask(question, ...)` (question). Not tested by me in IntelliJ.

## What a session is

A session is one browser tab's private workspace: a random 8-character id, created when the page first loads (or "New session"). Everything is in `data/test_steps/<id>/`.

```
uploads/        your files            chroma/       chunks + vectors (the database)
manifest.json   {file: fingerprint}   log.jsonl     one JSON line per step, every run
```
The chat and the on-screen logs live in `st.session_state` (memory). A page refresh makes a **new session**. The old folder stays on disk but the UI cannot reopen it.

```
first upload      A saved to uploads/, scan: A new           -> processed, manifest records A
add file B        scan: A unchanged, B new                   -> only B processed
edit A, re-upload scan: A updated                            -> A's old chunks deleted, new added
delete A's file   scan: A deleted                            -> A's chunks removed
New session       new id, new empty folder and database      -> old folder untouched
```
Why per session: your real database is never touched, and "New session" gives a clean start. A real multi-user app would replace the random id with a login identity, use a shared or per-user collection, and filter every search by access rights. That design is not built (see `tasks/todo.md`).

## Debug a bad answer: work backwards

```
Wrong or missing answer
  9 answer    Did the prompt (step 8) contain the right passage?
     yes -> model or INSTRUCTIONS problem (step8_prompt.py)
     no  -> 8 prompt: "skipped"? The score floor is too high (sidebar slider)
            passage not in the prompt -> 7
  7 retrieve  Is the right chunk in the hits?
     low rank -> raise top_k, or the embedding model fits poorly (step 5)
     absent   -> open "What is stored" and look for the text in ANY chunk
  stored chunks
     text cut or mixed -> step 4 (CHUNK_SIZE, CHUNK_OVERLAP)
     text missing      -> steps 2 and 3
     file missing      -> step 1 (extension, manifest says unchanged)
```

| You see | Cause | Fix in |
|---|---|---|
| Second ingest stores nothing | step 1 says `unchanged`: correct | nothing |
| Edited a file, old text still answers | not re-ingested, or delete did not run | `step6_store.py` |
| A rule and its exception in different chunks | chunk boundary | `step4_chunk.py` |
| Chunk that is only a heading | known weakness | `step4_chunk.py` |
| Scanned PDF gives no text | no text layer, needs OCR (deferred) | `step2_load.py` |
| Hindi question finds the wrong chunk | English-only model | `step5_embed.py` |
| "Could not find" for an answerable question | best score under the floor | sidebar floor |
| Error on the answer step | key or model | `.env`, model box |

## What was dropped from the fuller version, and why

| Dropped | Effect here |
|---|---|
| Rename and duplicate detection | a renamed file is "deleted" plus "new", so it is re-embedded |
| Header/footer removal, PDF fallback extractor | repeated page headers stay in PDF text |
| Table-aware chunking, overlap merging | a table can be cut between rows with no header repeated |
| Full section path ("A > B > C") | `section` is only the nearest heading |
| Embedding-model guard on the collection | nothing stops you mixing two models in one collection |
| Metadata `date_num` and date filters | only the `doc_type` filter exists |

Measured on the two Markdown fixtures: this copy makes 20 chunks, the fuller version 19 (ran, once). The cause was not investigated. Do not treat the two as identical.

## Checked and not checked
- **Ran:** `test_steps.py` (9 of 9: 5 per-step checks, 4 whole-flow checks). The table in "Verify each step" comes from a real run (ingest, `--show`, retrieval for the two questions; step 9 was not rerun after the simplification). `run_cli.py` on the two Markdown fixtures, and on `sample.txt`. A real PDF (87 pages, 277 chunks, ids unique, page numbers kept). One real OpenAI question with `gpt-5.4-mini` ("260 dollars per night [1]").
- **Not tested:**
  - DOCX: the repo's `sample-doc.docx` is an empty file, so the loader was never run on a real one.
  - Browser upload in `ui.py` (only loaded through Streamlit's `AppTest`).
  - The IntelliJ debug setup above.
