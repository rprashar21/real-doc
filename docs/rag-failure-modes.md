# Where a RAG app can break

A checklist to read before building the production app. For each failure: what you see, how to catch it, the fix, and whether to build it now. Nothing here is mandatory. The point is to choose on purpose.

Labels: **Hit** = we met it in this project (Unit in brackets). **General** = standard industry experience, not tested by us.
Priority: **Day 1** = build before real users. **Later** = add when the measurement says so. **Skip if** = the condition under which you can ignore it.

---

## 0. First check on any bad answer

```
  Bad answer
     |
     v
  Look at the retrieved passages (log them, Unit 4.7)
     |
     +-- Right passage NOT in the list --> retrieval problem
     |        |
     |        +-- Text in the index garbled?   --> parsing / cleaning  (section 1)
     |        +-- Passage cut badly?           --> chunking             (section 2)
     |        +-- Not found by search?         --> embeddings, search   (sections 3, 4)
     |
     +-- Right passage IS in the list --> generation problem          (section 5)
```

If search misses the passage, no prompt can fix the answer. Test the two halves separately.

## 1. Documents and ingestion

| # | What breaks | What you see | Catch it by | Fix | Priority |
|---|---|---|---|---|---|
| 1 | Basic parser scrambles text. **Hit** (4.3): `pypdf` gave 94% one-word lines | Words split ("Ja v a"), searches find nothing | Count one-word lines, read sample pages | Better extractor (`pdftotext`) | Day 1 |
| 2 | Tables flattened | A number with no column header, so "Q2 revenue" returns the cost | Read a table page, check rows keep headers | Layout-aware parser, headers on every row (4.3, 4.10) | Day 1 if you have tables. Skip if none |
| 3 | Multi-column pages read straight across | Sentences from two columns merge | Read a two-column sample | Layout-aware parser | Skip if no such documents |
| 4 | Scanned pages return empty text | Document looks ingested but is invisible | `needs_ocr_review` flag, count empty pages | OCR, or a vision model on flagged pages only | Day 1 to flag. OCR later |
| 5 | Cleaning deletes real content. **Hit** (4.2): the word "you" was removed as a "header" | Silent data loss | Read real output, not only fake-page tests | Check only top and bottom 3 lines, per file | Day 1 |
| 6 | Wrong or missing metadata. **Hit** (4.2): real PDF title overwritten by file name | Wrong citations, filters miss | Print metadata for a sample | Fill only when empty. Do not trust file modified time as the document date | Day 1 |
| 7 | Stale index: edited or deleted files still answered | Old policy quoted as current | Change a file, ask about it | Content hash, manifest, remove old chunks (4.2, 4.6). **Hit**: built and tested | Day 1 |
| 8 | Duplicates and renames | Same text fills the top results, double cost | Count identical hashes | Skip duplicates, treat rename as rename | Later |
| 9 | A file fails and nobody notices | Missing documents, "the bot doesn't know X" | Log failures, retry them | Report failures, do not record as done. **Hit** (4.2) | Day 1 |
| 10 | Documents contradict each other or are outdated versions | Confident answer from the old version | Ask a question that two versions answer differently | Version or date metadata, prefer latest, retire old files | Later |
| 11 | Wrong language or encoding | Garbled characters, a language the model never matched | Sample every language you serve | Encoding check, multilingual model (4.5) | Skip if one language |
| 12 | Sensitive data ingested (personal data, secrets) | Bot repeats it to the wrong person | Scan for patterns before embedding | Redact or exclude at ingestion, access control (4.24) | Day 1 for HR, legal, finance |

## 2. Chunking

| # | What breaks | What you see | Catch it by | Fix | Priority |
|---|---|---|---|---|---|
| 13 | Chunks too small | Passage makes no sense alone | Read 5 chunks as a stranger | Larger chunks or sections | Day 1 |
| 14 | Chunks too big | Noise, high token cost, answer buried | Compare answers and tokens at two sizes | Smaller chunks | Day 1 |
| 15 | Cut mid-sentence, or heading separated from its text | Search returns a fragment | Look for chunks that start with lowercase | Split on paragraphs and headings (4.4) | Day 1 |
| 16 | No overlap | An idea cut in half across two chunks | Spot-check boundaries | Small overlap | Later |
| 17 | A table row split from its header | Number without meaning | Read table chunks | Keep header with every row (4.4, 4.10) | Same as row 2 |
| 18 | Chunk has no title or section | "The limit is 200" but which limit? | Read chunks without their source | Prefix chunk with document title and section | Day 1 |

## 3. Embeddings

| # | What breaks | What you see | Catch it by | Fix | Priority |
|---|---|---|---|---|---|
| 19 | Index and query use different embedding models | Results look random | Store the model name with the index, assert on query | One model per collection (4.5) | Day 1 |
| 20 | Chunk longer than the model's input limit | End of chunk silently ignored | Compare chunk token length to the limit | Cap chunk size, add a guard | Day 1 |
| 21 | Exact terms missed: IDs, codes, names, clause numbers | "ERR-4021" finds nothing | Test with real identifiers | Hybrid search (keyword plus vector, Part 2) | Later. Day 1 if users search codes |
| 22 | Similar numbers or negations score alike ("limit 200" vs "limit 300", "allowed" vs "not allowed") | Wrong figure retrieved | Test pairs that differ by one fact | Rerank, hybrid, check the cited passage | Later |
| 23 | Question and documents in different languages | Poor matches | Test each language pair you serve (4.5) | Multilingual model | Skip if one language |
| 24 | Changing the embedding model | Everything must be re-embedded | Plan before switching | Keep raw text, version the collection, re-index in the background | Later |

## 4. Search and the vector database

| # | What breaks | What you see | Catch it by | Fix | Priority |
|---|---|---|---|---|---|
| 25 | HNSW misses a true neighbour. **Hit** (4.6): `ef_search` 10 gave recall 0.78 | Right passage sometimes absent | Compare against brute force on about 100 questions | Raise `ef_search`, over-fetch and rerank, exact search for small sets (4.6) | Measure on Day 1. Tune later |
| 26 | `top_k` too small or too large | Answer missing, or noise and cost | Try 3 and 10 on five questions (4.7 try-it) | Tune per document type, rerank | Day 1 |
| 27 | Filter too tight, returns nothing. Filter missing, leaks other tenants' data | Empty results, or someone sees another team's file | Test with a user who should see nothing | Always apply a tenant filter in code, not in the prompt (4.24) | Day 1 for multi-user |
| 28 | Deletes and updates not applied | Removed document still cited | Delete a file, ask about it | Remove by document id, then re-add (4.6) | Day 1 |
| 29 | Vague or chat-style question ("what about the other one?") | Nothing relevant retrieved | Test follow-up questions | Rewrite the question with chat history before searching | Later |
| 30 | Question needs many documents or a total ("how many policies mention X?", "compare all contracts") | Partial answer from the top few passages | List questions that need aggregation | Route to a database or a different tool (4.13), not more RAG | Skip if users do not ask these |
| 31 | Nothing relevant exists but search still returns top_k | Model builds an answer from weak passages | Ask three questions the documents cannot answer (4.8) | Score threshold, "no answer" path | Day 1 |
| 32 | Local database used by several programs, or its folder lost | Corruption, or an empty index after redeploy | Restart and redeploy test | Persistent volume, or a server database such as pgvector | Day 1 before deployment |

## 5. Generation

| # | What breaks | What you see | Catch it by | Fix | Priority |
|---|---|---|---|---|---|
| 33 | Model ignores the passages and answers from memory | Fluent answer that is not in the documents | Ask something the documents contradict | Grounded prompt: answer only from the passages (4.7) | Day 1 |
| 34 | Says an answer when none exists | Invented policy | Three unanswerable questions (4.8) | "I don't know" instruction plus a retrieval threshold | Day 1 |
| 35 | Citation does not support the claim | Link to a real passage that says something else | Open five cited passages and read them (4.8) | Verify citations, cite passage ids from our data, not model memory | Day 1 for legal, medical, finance |
| 36 | Conflicting passages | Model picks one at random, or blends them | Retrieve two versions of one policy | Show both with dates, prefer newest, flag the conflict | Later |
| 37 | Prompt too long or passages in a poor order | Truncation, or the answer in the middle is missed | Log token count, test order | Best passage first, cap total length (4.7) | Day 1 |
| 38 | Prompt injection inside a document ("ignore previous instructions") | Model follows the document, not you | Plant a test document with such text | Treat retrieved text as data, restrict what the model can do, never give it dangerous tools | Day 1 if users upload files |
| 39 | Answer reveals text the user may not see | Leak through a quote | Test with a restricted user | Filter before retrieval (row 27), never after | Day 1 for multi-user |
| 40 | Wrong language or format | Answer in English to a Hindi question | Test each language | State the language rule in the prompt | Skip if one language |

## 6. Running it in production

| # | What breaks | What you see | Catch it by | Fix | Priority |
|---|---|---|---|---|---|
| 41 | No logs per step | You guess where the answer went wrong | Can you replay one question? | One log record per step (4.7) | Day 1 |
| 42 | No evaluation | A change silently makes answers worse | Run the same 20 questions before and after | Test set, retrieval and answer metrics (4.19, 4.20), regression tests (4.21) | Small set on Day 1 |
| 43 | Cost grows | Large bill from parsing, embedding or long prompts | Track tokens and pages per run | Tiered parsing, parse once, cap passages, budget caps (4.3) | Later |
| 44 | Latency adds up across steps | Slow answers | Time each step | Cache, fewer passages, smaller model for easy steps | Later |
| 45 | Model API fails or is rate limited | Errors for users | Simulate a failure | Retry with backoff, friendly message, fallback model | Day 1 |
| 46 | Data leaves your network | Policy or legal problem | Review what each step sends where | Local models, a provider contract, or exclude those documents | Decide on Day 1 |
| 47 | Documents and questions drift | Quality falls months later | Re-run the test set on a schedule | Review failed questions weekly, add them to the test set | Later |
| 48 | Ingestion falls behind | New files not searchable for days | Track time from upload to searchable | Queue, batch embeddings, show "indexing" state | Skip if few documents |

## 7. How to weigh it

```
  Will a wrong answer cost money, safety or trust?  --> build the Day 1 rows, plus citations and tests
  Is it an internal tool with low risk?             --> Day 1 rows 1, 5, 7, 19, 26, 31, 33, 41 are enough to start
  Multiple users or teams?                          --> add rows 12, 27, 39 first
  Users paste or upload their own files?            --> add row 38
  Many tables, scans or codes?                      --> rows 2, 4, 21 move up
```

Start small: the eight rows in the second line give a working, debuggable app. Add the rest when a measurement or a real failure shows you need it.

## 8. Where each is built in the course

| Area | Units |
|---|---|
| Parsing, cleaning, change tracking | 4.2, 4.3 |
| Chunking | 4.4 |
| Embeddings, models, languages | 4.5 |
| Vector database, filters, recall | 4.6 |
| Pipeline, grounded prompt, logging | 4.7 |
| Citations, "I don't know" | 4.8 |
| Routing, measuring retrieval and answers, regression tests, permissions | 4.13, 4.19, 4.20, 4.21, 4.24 |
