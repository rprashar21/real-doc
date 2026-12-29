# Pipeline bottlenecks: where it is slow, costly or wrong

Status: reasoned from the code and from runs already done in this project. **No new timings were taken for this document.** Every number below was printed by an earlier run on one laptop. Anything not in the first table is reasoning, and is marked as such.

## 1. What we measured (one run each, small data)

| Fact | Value | Where it came from |
|---|---|---|
| Embed 10 chunks, model already loaded | 0.014 s | `[5_embed]` log line in the learning-copy test |
| Store 10 chunks in Chroma | 0.009 s | `[6_store]` log line, same run |
| One OpenAI answer call | 2.9 s and 3.6 s | two real runs with `gpt-5.4-mini` |
| Tokens per question | 153, 154, 171, 267, 404 in. 11 to 19 out | five real calls |
| 87-page PDF | 277 chunks, page numbers kept | learning-copy run (no timing taken) |
| Two Markdown fixtures | 20 chunks (learning copy) against 19 (full version). Cause not found | one run each |
| `sample-rag.md` at size 800 / 250 / 100 | 1 / 4 / 12 chunks | `rag-sample-main.py` runs |
| Two sentences, same meaning, different words | similarity 0.716. Unrelated pair: 0.036 | step 5 demo |
| Best score, question with an answer | 0.58 to 0.87 | step 7 runs, one document |
| Best score, unrelated question | 0.07 to 0.17 | "capital of France", two runs |
| English question, fact only in a Hindi line | Hindi chunk ranked 10 of 12, score 0.064. Top hit scored 0.82 on a related but wrong chunk. The model answered "could not find" | step 7 and 9 runs |
| Clean step on a Python code block | 4-space indentation became 1 space | step 3 diff |
| Multilingual model on romanised Hindi (Unit 4.6) | did not fix it. Both models ranked the wrong chunk first | `try_tiny.py` experiment C |

## 2. Speed and cost (reasoned, not measured)

| Where | Why it may become a bottleneck | What to try |
|---|---|---|
| OpenAI call per question | The only network call. About 3 s in both runs we timed, and the local steps took fractions of a second on small data. It is the biggest slice we have seen. Retrieval time per question was **not** timed | Stream the answer. Smaller model. Fewer or shorter chunks in the prompt. Cache repeated questions |
| Tokens (cost) | Prompt size grows with `top_k` and chunk size. Passage [2] in one run was filler | Lower `top_k`, a reranker to keep only the useful ones |
| Embedding at ingest | Runs on the local machine and grows with the number of chunks. A large corpus will make this the long step. Not timed on the 277-chunk PDF | Batch, background job, GPU, or a hosted embedding service |
| Model load | Each new process loads the embedding model. The CLI pays it on every run. Streamlit pays it once per server process. Not timed | Keep one long-running process |
| Whole-file re-embed | Any edit re-embeds every chunk of that file | Hash each chunk, embed only the changed ones |
| Local Chroma | One process, files on disk. Fine at this size. Behaviour with many thousands of chunks or several users was **not** tested | Client-server vector store or pgvector |
| "What is stored" tab in `ui.py` | It calls `collection.get()` for every row on every click, so it slows down as the collection grows | Page the results or cap the rows |

## 3. Quality (observed in our runs)

| Symptom | Step | Evidence | Direction |
|---|---|---|---|
| Fact in another language is invisible to search | 5 and 7 | rank 10 of 12 | Multilingual model, translate at ingest, or query expansion. Test it, because Unit 4.6 showed a multilingual model did not help romanised Hindi |
| Code indentation destroyed | 3 | diff of `sample-rag.md` | Keep leading spaces, or skip code blocks. The full version in `app/ingestion/cleaning.py` may have the same flaw. Not checked |
| Chunks ignore structure | 4 | lone 20-character heading chunks, code and tables | Keep code blocks and tables whole, attach the lead-in sentence or heading |
| Noise in the prompt | 7 and 8 | passage [2] was unrelated | Lower `top_k`, rerank |
| Floor of 0.30 is a guess | 8 | worked on 7 questions, 1 document | Tune on a question set |
| Related is not the same as answering | 7 | 0.82 on the wrong chunk | Reranker, grounded prompt, show sources |
| Nothing measures quality | all | no question set yet | Build one first (Unit 4.9) |

## 4. Operational risks

- **Logs hold document text.** The retrieve log record stores full passages, and `log.jsonl` stores every question. Treat log files as sensitive.
- **Sessions are per browser tab.** A refresh starts an empty workspace. No login, no sharing, and concurrent use was not tested.
- **Manifest and database can disagree** if the database folder is deleted but the manifest is kept. The full pipeline handles this. `rag-sample-main.py` avoids it with `RESET`.
- **The two code versions can drift.** The learning copy is not covered by `tests/ingestion`.

## 5. Order to fix things

1. **Build a question set.** Without it, every change below is a guess. Include the Sunday question and the Hindi sentence.
2. **Fix the clean step for code.** Small change, certain defect.
3. **Structure-aware chunking** for code blocks, tables and lone headings.
4. **Retrieval language gap**, only if the real documents are multilingual. Measure the options against the question set.
5. **Retrieve a wider pool, then rerank.**
6. **Speed work** (streaming, chunk-level re-embed, a server database) when a measurement or a user complaint says so.

## 6. Not measured

Per-step time on the 277-chunk PDF, retrieval time per question, model cold-start time, behaviour at thousands of chunks, concurrent users, DOCX loading (the fixture file is empty), browser upload in the UI, API prices.
