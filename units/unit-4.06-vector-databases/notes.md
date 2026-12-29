# Unit 4.6: Vector databases

Curriculum: Module 4, Part 1, Days 32-33.
Code: `app/ingestion/vector_store.py`, `ingest_to_database` in `app/ingestion/pipeline.py`. Tests: `tests/ingestion/test_vector_store.py` (11 of 11).
Run the demo from the repo root: `.venv/bin/python units/unit-4.06-vector-databases/try_tiny.py` (8 chunks, temporary folder).

Labels: **Ran** = we executed it and pasted the output. **Illustrative** = realistic example, not run here.

---

## What is RAG?

**RAG = Retrieval-Augmented Generation.**

**Simple definition:** RAG lets an AI answer questions from your own documents. It first looks up the relevant pages, then writes the answer using only those pages.

| Word | Meaning | What happens |
|---|---|---|
| **Retrieval** | Fetching | Search your documents for the passages most relevant to the question |
| **Augmented** | Added to | Paste those passages into the prompt next to the question |
| **Generation** | Writing | The model writes the answer, using those passages |

```
  Question --> RETRIEVE passages --> AUGMENT the prompt --> GENERATE answer + sources
```

**This unit:** where the passages are stored so retrieval stays fast and survives restarts.

---

## 1. What is a vector database?

A normal database finds things by **exact match**: "give me the row where `city = 'Leeds'`".
A vector database finds things by **meaning**: "give me the passages closest to this question".

Think of a library. A normal database is the card catalogue: you need the exact title or author. A vector database is a librarian who knows what every book is *about*. Ask "something on where to sleep when travelling" and she walks you to the hotel-expenses shelf, even though your words appear in no title.

| | Normal database (SQL) | Vector database |
|---|---|---|
| What it stores | Rows of text and numbers | Each chunk as a **vector** (a list of numbers that captures its meaning), plus its text and labels |
| How you ask | `WHERE city = 'Leeds'` | "Closest to this question's vector" |
| What comes back | Rows that match exactly | The top few most similar chunks, ranked by a score |
| Good at | IDs, dates, totals, joins | Paraphrases, synonyms, "find something like this" |
| Bad at | Meaning ("place to sleep" will not find "hotel") | Exact totals and joins (use SQL for those) |

```
  Each chunk becomes a pin on a map of meaning (Unit 4.5). Close pins = similar meaning.

        "hotel price cap" *  * "how much for a place to sleep"      <- close: same meaning
                                                  
                                       * "submit expenses in 30 days" <- far: different topic
```

**Why not keep using our Python list?** In Unit 4.5 our search lived in memory. Picture the policy bot on a Monday morning:

- The process restarts, so every chunk is **embedded again**. That costs seconds now and real money with a hosted model.
- Someone asks "what is the 2026 hotel limit?". We want only chunks dated 2026. The list cannot filter.
- Legal removes `meals.md`. Which of the 4,000 vectors came from it? The array does not know.

A vector database is that list plus **disk storage, filters, updates and a fast index**.

```
 chunk text ---embed (4.5)---> vector (384 numbers)
      |                              |
      +-------- id, metadata --------+
                      |  upsert
                      v
        +--------------------------------+
        | collection "tiny"              |
        | id          vector  text  meta |
        | travel.md#0 [...]   "..." {..} |   + HNSW index over the vectors
        +--------------------------------+
                      ^ query(vector, where, n_results)
                      |
 question ---embed (same model!)---> vector
```

> **Java parallel:** a collection is a table. A filter is a `WHERE` clause. An id plus `upsert` is `INSERT ... ON CONFLICT DO UPDATE`. The HNSW index is like a database index, except it speeds up "nearest" lookups instead of "equals", and it can miss.

**By the end you will:** store chunks with vectors and metadata, search with and without a filter, update and delete one file, and say when a vector database is the wrong tool.

## 2. How it finds things fast: ANN and HNSW

**Exact search** compares the question with every stored vector. With 8 chunks that is nothing. With 50 million it is far too slow.

**Approximate nearest neighbour (ANN)** search does not check everyone. It hops toward the answer and checks only a handful. **HNSW** (Hierarchical Navigable Small World) is the most common ANN method, and the one Chroma and pgvector use.

**Analogy:** finding a house in a city you do not know. You take the motorway to the right region (few, long jumps). Then main roads to the right town. Then local streets to the door. You never visit every house.

```
  Layer 2 (few cards, long links):   A ------------------------- F
                                      |                          |
  Layer 1 (more cards):              A ------ C ------ E ------- F
                                      |       |        |         |
  Layer 0 (every card, short links): A-B-C-D-E-F-G-H ...
```

**One search, step by step (Illustrative, with made-up cards):**

1. Start at the entry card on the top layer. Its link to **F** points closer to the question than where we are. Hop to F.
2. Drop one layer. F's neighbours are E and G, and **E** is closer. Hop to E.
3. Drop to the bottom layer. Look at E's neighbours and theirs. Keep the closest few seen.
4. Return the best `top_k` of those.

We looked at a handful of cards, not all of them. That is why search time stays almost flat as the collection grows.

Three knobs, in plain words:

| Knob | Meaning | Set when |
|---|---|---|
| `M` | How many links each card keeps | Build time |
| `ef_construction` | How hard it tries to find good links while building | Build time |
| `ef_search` | How widely it looks at question time | Any query |

## 3. It can miss, and that is usually fine

Hopping is a shortcut, so it can walk past a true neighbour.

```
  True top 5 (exact search):  A  B  C  D  E
  HNSW returned:              A  B  C  D  F        F was really rank 6

  Recall@5 = 4 found / 5 true = 0.8
```

**Why this rarely matters for RAG:** the model needs *enough good context* to answer, not a perfect ranking. F is almost as similar as E. If the answer sits in any of the five passages we return, the user gets the right answer.

**Measured (Ran, `try_scale.py`, 50,000 synthetic vectors):** `ef_search` 10 gave recall 0.78 at 0.46 ms. The default 100 gave 1.00 at 0.61 ms. 400 gave 1.00 at 1.65 ms. At the default, recall was 1.00 at every size we tested (300 to 50,000).

**How to deal with misses:**

| Lever | What it does | Cost |
|---|---|---|
| Raise `ef_search` | Looks wider per query | Slower queries |
| Raise `M` and `ef_construction` | Denser graph | More memory, slower build, rebuild needed |
| Measure recall against exact search | Brute force on about 100 real questions gives the ground truth | A small test script |
| Over-fetch, then rerank | Ask for the top 50, let a reranker pick the best 5 (Part 2) | Reranker latency |
| Exact search where it is cheap | A few thousand chunks, or a tight filter. Recall is 1.0 | None at that size |
| Hybrid search | Keyword search catches exact terms that vector search ranks low (Part 2) | A second index |

Set a higher recall target only where a miss is costly, such as legal or compliance lookups. Judge by retrieval Recall@k and answer quality (Units 4.19 and 4.20).

**Illustrative** (not run): measuring recall.

```python
hits = 0
total = 0
for question_vector in test_vectors:
    exact_ids = brute_force_top_k(question_vector, k=5)   # ground truth
    approx_ids = hnsw_top_k(question_vector, k=5)         # what the database returned
    for chunk_id in exact_ids:
        total += 1
        if chunk_id in approx_ids:
            hits += 1
recall_at_5 = hits / total
```

## 4. Do we need one?

The baseline is what we already have: an array in memory, optionally saved to a file.

| Need | Array + JSON file | Vector database |
|---|---|---|
| Survive a restart | Yes, if you save and reload | Built in |
| Filter by metadata | You write it | Built in |
| Delete one file's chunks | You write it and keep ids in sync | Built in |
| Several programs writing at once | No | Depends (Chroma local: no, pgvector: yes) |

Speed, **Ran** with `try_scale.py` (synthetic vectors of 384 numbers, 100 queries per row, one laptop, one run, timings vary between runs):

| Vectors | Exact search | Chroma HNSW | Recall of true top 10 |
|---|---|---|---|
| 300 | **0.02 ms** | 0.39 ms | 1.00 |
| 5,000 | **0.52 ms** | 0.91 ms | 1.00 |
| 20,000 | 2.68 ms | **0.69 ms** | 1.00 |
| 50,000 | 7.20 ms | **0.61 ms** | 1.00 |

**Verdict from our own measurements:** below roughly 5,000 to 20,000 vectors, a database is **not** for speed. It is for persistence, filters and updates.

**Choose something else when:** you have a few thousand chunks and one user (a saved array may do), you already run Postgres and need joins (pgvector), or you need a shared server for many users (not local Chroma).

## 5. Store chunks (Ran)

The demo has 8 chunks you can read in full: 3 travel rules, 2 meal rules, 1 award (a "PDF"), 1 French hotel line, 1 Hindi-in-Latin-letters meals line.

```python
collection = get_collection(path=folder, name="tiny")   # creates the "table" if missing
add_chunks(collection, chunks)                          # embed each text, then upsert
```

Inside, `collection.upsert(ids, embeddings, documents, metadatas)` writes the rows. The id is `"<file>#<chunk number>"`, for example `travel.md#0`. Same id means replace, so running it twice never duplicates.

`get_collection` also saves the embedding model's name on the collection. Opening it with another model raises an error (see section 8).

## 6. Search: directly, then with filters (Ran)

Run it yourself: `.venv/bin/python units/unit-4.06-vector-databases/try_search_filters.py`. The question is always "Can I claim a night in a hotel?".

### A. Search the collection directly

This is the raw Chroma call. Embed the question with the **same model**, then ask for the nearest vectors.

```python
question_vector = embed([question], MODEL_NAME)[0]
raw = collection.query(
    query_embeddings=[[float(x) for x in question_vector]],  # a list, since you can ask several questions at once
    n_results=3,
    include=["documents", "distances"],
)
print(raw["ids"][0])          # [0] = the answers for question number 1
```

```
ids      : ['travel.md#0', 'meals.md#1', 'hotel_fr.md#0']
distances: [0.39, 0.75, 0.77]      (smaller = closer)
```

Every value comes back as a list of lists. The outer list has one entry per question asked, hence the `[0]`. Think `List<List<String>>` in Java.

### B. The same search through our helper

`search()` embeds the question for us, calls the line above, and turns distance into a score (`1 - distance`, so higher is better and 1.0 is identical).

```python
hits = search(collection, "Can I claim a night in a hotel?", top_k=3)
```

```
 0.61  travel.md#0    'Hotel stays are reimbursed up to 150 dollars per night. ...'
 0.25  meals.md#1     'Submit expense reports within 30 days of the trip. Late ...'
 0.23  hotel_fr.md#0  "Les nuits d'hotel sont remboursees jusqu'a 150 dollars ..."
```

The right chunk wins by a wide margin. Ranks two and three are weak. A fixed `top_k` always returns something, even when nothing fits.

### C. Add a filter

A filter limits which cards are allowed. Then the nearest ones are picked from those. It is applied inside the database, so every one of the `top_k` results satisfies it.

```
  all 8 chunks --filter--> allowed chunks --nearest--> top_k results
```

```python
search(collection, question, where={"doc_type": "pdf"})
search(collection, question, where={"date_num": {"$gte": 20260501}})
search(collection, question, where={"$and": [{"doc_type": "md"}, {"date_num": {"$lt": 20260501}}]})
search(collection, question, where={"section": "Hotels"})
```

```
doc_type is pdf:                         0.05  awards.pdf#0
date on or after 2026-05-01:             0.25  meals.md#1   0.21  meals.md#0   0.05  meals_hi.md#0
markdown AND date before 2026-05-01:     0.61  travel.md#0  0.23  hotel_fr.md#0  0.22  travel.md#1
section is Hotels:                       0.61  travel.md#0
section is Visas (matches nothing):      (no results)
```

What to take from it:

- **A filter narrows. It does not judge.** The `pdf` filter returned the award chunk at 0.05, which has nothing to do with hotels, and the database did not say "nothing relevant". **Always check the score.**
- **No match is an empty list**, not an error. Handle it in code.
- **Combine conditions** with `{"$and": [...]}`. `where` is a dict, like Java's `Map<String, Object>`.
- **Why `date_num`?** Chroma can compare only numbers with `$gte` and `$lt`, not date text ([Chroma filter docs](https://docs.trychroma.com/docs/querying-collections/metadata-filtering)). So `clean_metadata` stores `2026-03-01` as text and also as `20260301`. Check what your database can filter on before you design metadata.
- **You can only filter on labels you stored.** Decide them at ingest time (section 9 shows which ones real apps use).

## 7. Inspect it (Ran)

**Stored row** (read back with `collection.get`). The vector is derived from the text. `date_num` is derived metadata we added.

```
id        : travel.md#0
vector    : 384 numbers, first 5 = [0.064, 0.04, -0.033, 0.074, -0.015]
document  : Hotel stays are reimbursed up to 150 dollars per night. Book through the company portal.
metadata  : {'doc_type': 'md', 'section': 'Hotels', 'date_num': 20260301, 'chunk_index': 0,
             'date': '2026-03-01', 'doc_key': 'travel.md'}
```

**Sent to the LLM.** The model never sees vectors or scores, only the text we paste. This is our own formatting of the top 2 hits, not a Chroma feature:

```
Answer using only the passages below.
[travel.md, Hotels] Hotel stays are reimbursed up to 150 dollars per night. Book through the company portal.
[meals.md, Deadline] Submit expense reports within 30 days of the trip. Late reports are rejected.
Question: Can I claim a night in a hotel?
```

The second passage is irrelevant. A fixed top 2 sends noise to the model. Unit 4.7 deals with this.

## 8. Keeping it current (Ran)

```
  Unit 4.2 plan                      What the database does
  renamed   (same content, new name) -> relabel chunks, no re-embedding
  to_remove (deleted + updated)      -> delete their old chunks
  chunks    (new + updated)          -> add the fresh chunks
                                        (delete BEFORE add)
```

Why delete first: if an edited file now has fewer chunks, the old extra chunks would stay behind as stale text and keep showing up in answers.

| Experiment | Result (Ran) | Lesson |
|---|---|---|
| Store the same 8 chunks twice | **8 rows** | Same ids mean replace. Random ids would give 16 and every answer twice. |
| Ask for 20 results when 8 exist | **8 rows, no error** (Chroma 1.5.9) | `top_k` is a cap, not a promise. Do not assume exactly `top_k` rows. |
| `delete_document(collection, "meals.md")` | count 8 to **6** | Works because every chunk carries its file's `doc_key`. |
| Reopen `tiny` with another model | `ValueError: Collection 'tiny' was built with 'sentence-transformers/all-MiniLM-L6-v2', not 'paraphrase ...'` | Vectors from two models are not comparable. Fix: a new collection, re-embedded. |
| Romanised-Hindi hotel question, both models | **Both failed the same way** (below) | Test with your own questions. |

```
Q: "Hotel mein ek raat ka kitna kharcha milta hai?"
English-only model :  0.66 meals_hi.md#0 (wrong)   0.31 travel.md#0   0.24 hotel_fr.md#0
multilingual model :  0.40 meals_hi.md#0 (wrong)   0.23 travel.md#0   0.21 hotel_fr.md#0
```

The question and the Hindi meals chunk share romanised words ("kharcha", "ka") and style. Embeddings reward that surface overlap, and it outweighed the topic. This is one question on 8 chunks, so it shows a failure mode, not a model ranking. In Unit 4.5, on different data, the multilingual model got 6 of 6 Hindi questions right against 2 of 6 for the English one. A possible fix, not tested: store a `language` field and filter on it. (The Hindi and French lines are our own writing, not reviewed by a native speaker.)

## 9. How production RAG apps use it

The same four features, applied to different businesses. Add the labels you will need at ingest time, because you cannot filter on a label you never stored.

| Business | Metadata stored | Filter at query time | Update pattern |
|---|---|---|---|
| HR policy bot | `doc_type`, `date`, `section` | Latest policy year only | Nightly: delete changed files, add new chunks |
| SaaS support bot | `product`, `version`, `doc_type` | The customer's product and version | Re-ingest docs on each release |
| Multi-client knowledge base | `tenant_id`, `doc_key` | Always `tenant_id = caller`. Never optional. | Delete all of one tenant on contract end |
| Legal / contracts | `matter_id`, `access_group`, `date` | Only matters the user may see | Rarely changes. Deletes must be provable. |
| Finance reports | `quarter`, `doc_type` | `quarter >= ...` (stored as a number) | Append new quarters |

**Tenant isolation (Illustrative).** The filter is built from the logged-in user on the server, never from text the user types. Our `search` already accepts `where`.

```python
def search_for_user(collection, question, user):
    # The caller's tenant comes from the login session, not from the question text.
    tenant_filter = {"tenant_id": user.tenant_id}
    where = {"$and": [tenant_filter, {"doc_type": "manual"}]}
    return search(collection, question, top_k=3, where=where)
```

**Nightly sync (Ran in part).** This is `apply_plan` from `vector_store.py`, using the Unit 4.2 plan:

```python
def apply_plan(collection, plan, chunks, model_name=MODEL_NAME, vectors=None):
    for old_key, new_key in plan.get("renamed", []):
        rename_document(collection, old_key, new_key)      # relabel, no re-embedding
    for doc_key in plan["to_remove"]:
        delete_document(collection, doc_key)               # delete BEFORE add
    return add_chunks(collection, chunks, vectors=vectors, model_name=model_name)
```

**Same idea in Postgres, for a team deployment (Illustrative, pgvector not run):**

```sql
CREATE TABLE chunks (id text PRIMARY KEY, tenant_id text, doc_key text, doc_type text,
                     date date, content text, embedding vector(384));
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops);

SELECT id, content, 1 - (embedding <=> :q) AS score
FROM chunks WHERE tenant_id = :tenant AND doc_type = 'md'
ORDER BY embedding <=> :q LIMIT 3;
```

**Choosing a database.** Only Chroma was run. The rest is general knowledge, so verify before choosing.

| Option | Fits | Watch out |
|---|---|---|
| **Chroma** (used) | Learning, prototypes, single user | Not a shared server. Backups are on you. |
| **pgvector** (the curriculum's choice) | You already run Postgres, need SQL filters, joins, transactions | You manage tables, migrations and index tuning. Strict filters with approximate indexes can return fewer rows than requested. |
| **FAISS** | Fast in-memory search | A library: no storage, filters or updates. |
| **Qdrant, Weaviate, Milvus** | Large collections, rich filters, many users | One more service to run. |
| **Managed services** | Teams that will not run a database | Cost per use, data leaves your machine, lock-in. |

**Recommendation:** stay on Chroma behind `vector_store.py`, so a swap touches one file. Move to pgvector when you need several writers, backups or joins. What would change this: a team deployment or an existing Postgres.

**Production checklist**
- **Record success last.** `ingest_to_database` saves its manifest only after the database write works, so a failed run retries. The database has its own manifest, because a manifest must describe the store it belongs to.
- **Renames.** Use `rename_document`. Without it, a later delete under the new name finds nothing and the old chunks stay forever.
- **Backups.** `data/vectorstore` is a folder. Back it up, and know you can rebuild it from the documents.
- **Privacy.** The stored text is a copy of your documents and needs the same access control as the originals. Hosted databases send that text off the machine.
- **Score floor.** Decide a minimum score below which the bot answers "not found". We have not tuned one.
- **Measure before adding complexity.** Track p95 search time and recall on your own chunks.

**Costs.** Chroma is free and local. Ingesting 292 chunks took 2.0 s including embedding. Search took about 5 ms including embedding the question. A 384-number vector is about 1.5 KB (calculated). Hosted prices were not checked.

## 10. Not tested yet

- pgvector, FAISS, Qdrant, Pinecone, and any prices or limits. The curriculum names pgvector through LangChain. We used Chroma directly because it is installed and needs no server. `langchain-chroma` is not installed.
- Real embeddings at scale (the scale test is synthetic).
- Concurrent writers, backups, crash recovery, filter speed on large collections.
- A minimum-score threshold.
- The tenant filter code in section 9.

## 11. Check yourself

**Design questions**
1. 50 of your 4,000 files change every night. What do you re-embed, what do you delete, and in what order? What breaks if you swap the order?
2. Your bot has 800 chunks and one user. A teammate proposes Pinecone. What would you measure before agreeing?
3. A user asks about a topic that is in no document, and the bot answers confidently from a weak 0.09 match. Where do you fix it, and how would you choose the threshold?

**Coding task:** add a document with `doc_type="docx"` to `try_tiny.py`, then write a search that returns only `docx` chunks. Predict the number of rows first. Then add a test in `tests/ingestion/test_vector_store.py` that fails if the filter returns a non-`docx` row.

**30-second answer:** "A vector database stores each chunk's embedding with its text and metadata. It supports metadata filters, an approximate index for speed, and add, update and delete of single entries. At small scale I would not pick it for speed, since exact search over tens of thousands of vectors takes milliseconds. I pick it for persistence, filters and incremental updates. I start with local Chroma behind one module, then move to pgvector when I need concurrent writers or SQL joins. A filter does not prove relevance, so I also check the score and keep a floor below which the bot says it does not know."

## 12. Interview questions and answers

**What does a vector database do that an array of vectors does not?**
Persistence, metadata filters, and add, update and delete of single entries. At small scale it is not for speed.

**Why do vector databases use approximate search?**
Comparing against every vector slows down as the collection grows. An index like HNSW skips most vectors and returns the probable nearest ones. It trades a little recall for a lot of speed. In our test it crossed over between 5,000 and 20,000 vectors.

**If HNSW can miss a neighbour, why trust it?**
RAG needs enough good passages, not a perfect ranking. A missed rank-5 chunk costs little if the returned five contain the answer. We measure recall against exact search on real questions, raise `ef_search` until recall is high enough (10 gave 0.78, 100 gave 1.00 in our test), and over-fetch then rerank where a miss is costly.

**When would you not use one?**
Under a few thousand chunks and one user, where a saved array is enough. Or when you already run Postgres, where pgvector avoids a new service.

**Does a filter mean the results are relevant?**
No. A filter only restricts the candidates. Our `pdf` filter returned an unrelated chunk at score 0.05. Check the score and keep a floor.

**How do you keep the index current when documents change?**
Hash files, delete the old chunks of changed and removed files, then add the new ones, and record success last. Relabel renamed files instead of re-embedding.

**Why delete before adding?**
An edited file may now have fewer chunks. If you add first, the old extra chunks stay behind as stale text.

**Why a stable chunk id?**
Same id means upsert replaces the row. Running ingestion twice stays at 8 rows, not 16.

**What happens if you query with a different embedding model?**
Vectors from two models are not comparable. Our collection records the model name and raises an error. The fix is a new collection, re-embedded.

**How do you isolate customers in a shared index?**
Store `tenant_id` on every chunk and always filter on it, with the value taken from the login session. In a stricter setup, use a collection or database per tenant.

**Why did you pick Chroma over pgvector?**
Chroma is installed, runs in-process, and needs no server, which suits learning. The storage sits behind one module, so moving to pgvector later touches one file.

---

## Process notes

- **A benchmark mistake:** the first synthetic generator added too much noise, so the data was near-random and recall read 0.20. It made the index look broken. Fixing the data fixed the result. A benchmark is only as good as its data.
- **A trap:** `data/manifest.json` already listed the PDFs, so a database run sharing it would have skipped files it never stored. That is why the database has its own manifest.

## Sources
- Chroma, metadata filtering (`where`, `$gte` numeric only): https://docs.trychroma.com/docs/querying-collections/metadata-filtering
- Chroma Python collection reference: https://docs.trychroma.com/reference/python/collection.md
- The `configuration={"hnsw": {"space": "cosine"}}` call was checked by running it on Chroma 1.5.9, not against a docs page.
