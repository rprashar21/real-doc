# Unit 4.9: Keyword and hybrid search

Curriculum: Module 4, Part 2, Day 37.
Library: `rank-bm25` 0.2.2 (`uv add rank-bm25`).
Code: `try_hybrid.py` (five-question test) and `try_example.py` (the lookalike-code example) in this folder. Learning copy step and app switch: not built yet (stage 3).
Run it: `.venv/bin/python units/unit-4.09-hybrid-search/try_hybrid.py` (about 30 chunks, temporary folder).

Labels: **Ran** = we executed it and pasted the output. **Illustrative** = realistic example, not run here. **Not run** = still to do.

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

**This unit:** makes the RETRIEVE step find exact names and codes, not just similar meaning.

---

## In one sentence

**Hybrid search** runs two searches, one by meaning and one by exact words (BM25), and merges their ranked lists into one.

## 1. The problem

Our search so far (Units 4.5 and 4.6) finds chunks by **meaning**. It is good at "how much can I spend on a hotel?". It is weaker on exact strings such as `EX-310`, `C-9` or `LR-11`. A code has no meaning to a model, and similar-looking codes get blurred together.

## 2. ELI5

Two librarians.

- **Librarian Meaning** knows what every book is *about*. Ask for "somewhere to sleep on a trip" and she points at the hotel shelf. Ask for "LR-11" and she shrugs.
- **Librarian Keyword** has an index of every word. Ask for "LR-11" and she goes straight to the page. Ask for "accommodation" and she finds nothing, because the book says "hotel".

Ask both, merge the lists. A page both point to goes on top.

## 3. How BM25 (keyword search) works

BM25 scores each chunk against the question using its **words**:

| Idea | Plain meaning |
|---|---|
| Term frequency | More uses of the word in a chunk, higher score (with diminishing returns) |
| Rare words count more | `EX-310` is in one chunk: a strong signal. `form` is in many: a weak one |
| Length | A short chunk containing the word beats a long chunk mentioning it once |

The library takes the question as a **list of words** and returns one score per chunk.

> **Python note:** BM25 wants pre-split words, so we write a small `tokenize()`. The pattern keeps the hyphen, so `EX-310` stays one word.

> **Java parallel:** same idea as a Lucene or Elasticsearch text index, held in memory.

### Ran: four tiny chunks

| Question | Scores (4 chunks) | What it shows |
|---|---|---|
| `EX-310` | 0.0, **0.92**, 0.0, 0.0 | An exact code finds its chunk |
| `form EX-204` | **0.8**, 0.0, 0.0, 0.0 | The rare code beat "form", which was in 2 of 4 chunks and scored 0 |
| `how much can I spend on accommodation` | 0.0, 0.0, 0.0, 0.0 | No shared words, so nothing found, though the hotel chunk is the right answer |

## 4. Merging two lists: scores, ranks and RRF

### 4.1 The problem

Each search scores chunks on its **own scale**:
- Meaning search gives numbers like 0.62 (always between 0 and 1).
- BM25 gives numbers like 9.4 (no upper limit).

You cannot add a 0.62 to a 9.4 and call the result fair.

### 4.2 The idea: compare positions, not scores

Think of two judges at a talent show. One scores out of 10, the other out of 100. Adding their scores would let the second judge decide everything. But if each judge only says "my 1st, 2nd, 3rd favourite", those positions can be compared.

That is **reciprocal rank fusion (RRF)**:
1. Each search sorts its chunks and numbers them 1, 2, 3 (this number is the **rank**).
2. A chunk earns `1 / (60 + rank)` **points** from each list it appears in.
3. Add the points. Sort by total. Highest first.

```
  points from one list = 1 / (60 + rank)
  total score          = points from meaning list + points from keyword list
```

The 60 is a common default, not a tuned value (more on it in 4.5).

```
   Question
      |
      +--> meaning search --> ranked list 1 --+
      |                                       +--> RRF merge --> one list --> top k
      +--> BM25 keyword  --> ranked list 2 --+
```

### 4.3 A worked example with 5 chunks (Illustrative, hand arithmetic)

**Step 1. Each search scores every chunk, on its own scale.**

| Chunk | Meaning score | Keyword score (BM25) |
|---|---|---|
| A | 0.62 | 3.1 |
| B | 0.55 | 0 (no shared word) |
| C | 0.20 | 9.4 |
| D | 0.18 | 0 |
| E | 0.10 | 1.2 |

**Step 2. Sort each column and number it. That is the rank.** Chunks with a keyword score of 0 are dropped from the keyword list, as `keyword_search` does in our script.

| Rank | Meaning list | Keyword list |
|---|---|---|
| 1 | A | C |
| 2 | B | A |
| 3 | C | E |
| 4 | D | (none) |
| 5 | E | (none) |

**Step 3. Convert each rank to points with `1 / (60 + rank)`.**

| Rank | Points |
|---|---|
| 1 | 1/61 = 0.01639 |
| 2 | 1/62 = 0.01613 |
| 3 | 1/63 = 0.01587 |
| 4 | 1/64 = 0.01563 |
| 5 | 1/65 = 0.01538 |

**Step 4. Each chunk adds up the points from every list it is in.**

| Chunk | Meaning rank, points | Keyword rank, points | Total |
|---|---|---|---|
| A | 1, 0.01639 | 2, 0.01613 | **0.03252** |
| C | 3, 0.01587 | 1, 0.01639 | **0.03227** |
| E | 5, 0.01538 | 3, 0.01587 | 0.03126 |
| B | 2, 0.01613 | not listed | 0.01613 |
| D | 4, 0.01563 | not listed | 0.01563 |

**Final order: A, C, E, B, D.**

### 4.4 How to read the result

- **A wins.** Both searches put it near the top (1st and 2nd).
- **E beats B**, even though E was 5th in meaning and B was 2nd. Both searches found E. Only one found B.
- **A chunk found by only one list (B, D) cannot catch a chunk found by both.** This is the core effect of hybrid search: agreement counts.
- **C is a close second** though meaning search ranked it only 3rd, because keyword search ranked it 1st.

### 4.5 Two "what if" checks

**What if we just added the raw scores?**

| Chunk | Meaning + keyword |
|---|---|
| C | 0.20 + 9.4 = **9.60** |
| A | 0.62 + 3.1 = 3.72 |
| E | 0.10 + 1.2 = 1.30 |
| B | 0.55 + 0 = 0.55 |
| D | 0.18 + 0 = 0.18 |

C wins only because BM25 uses bigger numbers. The meaning score barely matters. Ranks remove that problem.

**What does the 60 do?** It softens the gap between neighbouring ranks. With 60, rank 1 earns 0.0164 and rank 2 earns 0.0161, almost the same, so one list's top pick cannot dominate. With a small constant like 1, rank 1 would earn 0.5 and rank 2 only 0.33. Try it: change `RRF_K` in `try_hybrid.py` (the coding task in section 9).

### 4.6 Where it lives in code

`rrf_merge` in `try_hybrid.py` (line 94). It loops over both lists, takes the rank from `enumerate(hits, start=1)`, and adds `1.0 / (RRF_K + rank)` into a dict keyed by chunk id. Then it sorts by points, highest first.

### 4.7 A real example: the lookalike code (Ran)

Section 4.3 used made-up numbers to teach the arithmetic. This one uses real scores from `try_example.py`, and it shows the two searches **disagreeing**, which is the reason to merge.

**Five documents** (a help centre, shortened):

| Id | Text |
|---|---|
| D1 | **ERR-504** timeout occurs when the gateway fails to get a response. Fix: raise the gateway timeout in config.yaml. |
| D2 | Gateway timeout troubleshooting: check latency, firewall, load balancer. |
| D3 | Deployment guide: gateway setup, SSL, routing, logging. |
| D4 | **ERR-502** bad gateway means the upstream service sent an invalid response. Restart it. |
| D5 | How to rotate API keys. |

D4 is a **decoy**: a different code that looks almost the same. The right answer to the question below is D1.

**Question:** "What does ERR-504 mean?"

**Step 1. Meaning search** (embed the question, compare vectors):

| Rank | Doc | Similarity |
|---|---|---|
| 1 | **D4** (wrong) | 0.468 |
| 2 | D1 (right) | 0.356 |
| 3 | D2 | 0.145 |
| 4 | D3 | 0.074 |
| 5 | D5 | 0.011 |

The model reads "ERR-502 ... means ..." as the closest match to "what does ... mean". The one digit that matters barely changes the vector. Right answer: **2nd**.

**Step 2. Keyword search** (look for the words `what, does, err-504, mean`):

| Rank | Doc | BM25 score |
|---|---|---|
| 1 | **D1** (right) | 0.96 |
| (none) | D2 to D5 | 0, left out |

Only D1 contains `err-504`. The word "mean" does not match "means" in D4, because BM25 here does not reduce words to their stems. Right answer: **1st**.

**Step 3. Merge** (`1/(60 + rank)` points from each list):

| Doc | Meaning rank, points | Keyword rank, points | Total |
|---|---|---|---|
| **D1** | 2, 0.01613 | 1, 0.01639 | **0.03252** |
| D4 | 1, 0.01639 | not listed | 0.01639 |
| D2 | 3, 0.01587 | not listed | 0.01587 |
| D3 | 4, 0.01563 | not listed | 0.01562 |
| D5 | 5, 0.01538 | not listed | 0.01538 |

```
meaning only : D4 (wrong), D1 ...      <- fooled by the lookalike code
keyword only : D1                      <- exact, but finds nothing else
hybrid       : D1 (right), D4, D2 ...  <- D1 is in BOTH lists, so its points add up
```

**Why it works:** D1 is the only document both searches agree on. D4 earned points from one list only, so it cannot catch up. The keyword list acts as a vote for exactness, and the meaning list is the fallback when no word matches.

**Also tested** (same pattern each time, rank of D1: meaning 2, keyword 1, hybrid 1): "What is ERR-504?", "Explain error ERR-504", "ERR-504".

**Limits:** five documents is tiny, so only the ranks matter, not the absolute scores. We have not tried paraphrases or a larger collection with this example. A first version using the question "How do I fix ERR-504 timeout in gateway?" did not work as a demo: D1 won in every list, and BM25 ranked the API-keys document 2nd only because "how" and "to" matched. Common words like these are why production systems often remove stop words before BM25.

Run it: `.venv/bin/python units/unit-4.09-hybrid-search/try_example.py`

## 5. The flow, step by step (for a newbie)

Read this section first. It answers: **when do we build the keyword index, and what happens at question time?**

### 5.1 The idea in one picture

There are two moments in a RAG app:
- **Ingest** (a file arrives): prepare the data so search is fast. Happens once per file change.
- **Question** (a user asks): search the prepared data. Happens on every question.

Hybrid search adds **one new preparation step at ingest** and **one new merge step at question time**. Chunking and embedding do not change.

```
INGEST (once per file)
  scan -> load -> clean -> chunk -+--> embed (MiniLM) ---> Chroma: id, vector, text, labels
                                  |
                                  +--> split into words --> BM25: word counts per chunk   <- NEW

QUESTION (every time)
  question --+--> embed --> Chroma nearest vectors ----> list 1 (by meaning)
             |
             +--> split into words --> BM25 scores -----> list 2 (by exact words)   <- NEW

  list 1 + list 2 --> merge by rank (RRF) <- NEW --> top chunks --> prompt --> answer --> verify
```

**Do we build BM25 "when moving from chunking to embedding"?** Right after chunking, yes, but as a **side branch**, not as part of embedding. The two branches only share the chunk text and chunk ids. BM25 needs no model and no vectors, so the order between A and B does not matter.

### 5.2 Ingest, with a tiny example (Illustrative)

A new file `travel.md` arrives. After step 4 (chunk) we have 3 chunks:

| id | text |
|---|---|
| `travel.md#0` | Business class needs approval. Attach form EX-204. |
| `travel.md#1` | Hotels are capped at 180 dollars per night. |
| `travel.md#2` | Lost a receipt? Fill in form LR-11. |

**Branch A: embedding (already built).** Each chunk becomes 384 numbers and is saved in Chroma with its text and labels. The numbers capture meaning.

**Branch B: keyword index (new).** Each chunk is split into lowercase words:
- `#0` becomes `business, class, needs, approval, attach, form, ex-204`
- `#2` becomes `lost, a, receipt, fill, in, form, lr-11`

BM25 keeps, per chunk, how often each word appears and how long the chunk is. It also records how many chunks contain each word:

| Word | Chunks that contain it | Signal |
|---|---|---|
| `form` | 2 of 3 | Weak. Common word |
| `lr-11` | 1 of 3 | Strong. Rare word |

That count is why a rare code beats a common word later.

### 5.3 Question time, same example (Illustrative)

Question: **"What is form LR-11?"**

1. **Meaning search.** Embed the question, ask Chroma for the nearest chunks. `LR-11` means nothing to the model, so `#2` may not come first.
2. **Keyword search.** Split the question into `what, is, form, lr-11`. Score each chunk:
   - `#2` has `form` and the rare `lr-11`: highest score.
   - `#0` has only `form`: a small score.
   - `#1` has neither: 0.
3. **Merge.** Each search gives each chunk a rank. A chunk earns `1/(60 + rank)` from each list and the points are added. `#2` is near the top of the keyword list, so it rises.
4. **Pass on.** The merged top chunks go to step 8 (prompt) exactly as before. Steps 8 to 10 do not change.

### 5.4 What happens when a file changes

An edit or delete must update **both** stores:
1. Delete the file's old chunks from Chroma (step 6 already does this).
2. Remove its old words from BM25.
3. Add the new chunks to both.

If you forget BM25, keyword search keeps returning text that no longer exists. Our try-it script avoids this by rebuilding BM25 from scratch on every run. The app plan (stage 3) does the same: build BM25 from the chunks stored in Chroma when a session opens, so the two stay in step.

### 5.5 Where each piece lives in `try_hybrid.py`

| Piece | Moment | Function (line) |
|---|---|---|
| Chunk, embed, store in Chroma, build BM25 | Ingest | `build_index` (53) |
| Split text into words | Both | `tokenize` (44) |
| Search by meaning | Question | `meaning_search` (76) |
| Search by words | Question | `keyword_search` (84) |
| Merge by rank | Question | `rrf_merge` (94) |
| Where did the right chunk land? | Test only | `right_rank` (117) |

## 6. Try it (Ran)

### 6.1 What we are trying to find out

For a question with an exact code in it, does **keyword** or **hybrid** search find the right chunk better than **meaning** search alone? We run the same 5 questions through all three and write down where the right chunk lands. Rank 1 is best.

### 6.2 What the column names mean

| Column | Meaning |
|---|---|
| **Kind** | A label we wrote on each question: a code, a code plus words, or a pure paraphrase. It is only a label. No calculation uses it |
| **Meaning** | Search by meaning (embeddings in Chroma) |
| **Keyword** | Search by exact words (BM25) |
| **Hybrid** | Meaning and keyword lists merged by rank (RRF) |
| Cell value | The rank of the **right chunk** in that list. `-` means it was not in the keyword top 10 |

"Right chunk" is the chunk that contains the answer. The script checks this by looking for a known piece of text in it (`must_contain` in `QUESTIONS`, lines 34 to 42).

### 6.3 The setup

`try_hybrid.py` builds 30 chunks (400 characters, overlap 50) from the three sample files. Then, for each question, it runs `meaning_search`, `keyword_search` and `rrf_merge`, and prints the top 3 of each plus a summary table.

### 6.4 The result

| Question | Kind | Meaning | Keyword | Hybrid |
|---|---|---|---|---|
| What is form LR-11? | code | 3 | **1** | **1** |
| Which cities are on list C-9? | code | 1 | 1 | 1 |
| How do I claim the internet allowance, form EX-310? | code | 1 | 1 | 1 |
| Which form goes with the approval for business class? | code + words | 1 | 1 | 1 |
| How expensive can my accommodation be? | paraphrase | 1 | `-` | 2 |

### 6.5 One question, how we reached the numbers: "What is form LR-11?"

The right chunk is `sample_policy.md#11` (the "Lost receipts" paragraph).

**Meaning search** returned these, with similarity scores:

| Rank | Chunk | Score |
|---|---|---|
| 1 | `sample_financial.md#0` | 0.193 |
| 2 | `sample_policy.md#0` | 0.175 |
| 3 | `sample_policy.md#11` (right) | 0.175 |

All scores are low and nearly tied. The model cannot read `LR-11`, so it guessed. Right chunk: **rank 3**.

**Keyword search.** `lr-11` appears in only one chunk, so that chunk scored 4.7 and the next best scored 2.37. Right chunk: **rank 1**.

**Hybrid merge.** The points are `1/(60 + rank)` from each list:

| Chunk | Meaning rank | Keyword rank | Points | Total |
|---|---|---|---|---|
| `policy#11` (right) | 3 | 1 | 1/63 + 1/61 | **0.0323** |
| `financial#0` | 1 | 8 | 1/61 + 1/68 | 0.0311 |

`financial#0` scored only 0.29 in keyword search (it shares common words like "what" and "form"), but it was still on the list at rank 8, so it collected a few points. The right chunk wins by a narrow margin: **rank 1**. The gap (0.0323 vs 0.0311) is small, which is a reminder that hybrid is not a strong guarantee on a corpus this small.

### 6.6 Why the other rows look like that

- **C-9, EX-310, business class (1, 1, 1):** words in the question ("cities", "internet", "approval") also appear in the right chunk, so meaning search already got it right. Hybrid had nothing to fix.
- **"How expensive can my accommodation be?" (1, `-`, 2):** the hotel chunk never uses "accommodation" or "expensive", so keyword search had no good match. Its top hit was an unrelated chunk (the home office stipend), and it did not list the hotel chunk in its top 10. Hybrid gave the stipend chunk keyword points and the hotel chunk only meaning points, so the stipend chunk edged ahead. Right chunk: **rank 2**.

### 6.7 Caveats

- **Small corpus.** 30 chunks in 3 documents on different topics. Differences may grow on thousands of similar chunks. We have not run that.
- **Wording decides the result.** Two earlier paraphrase questions ("a place to sleep in London", "the most I can pay for accommodation") shared a word with the hotel chunk ("London", "most"), so keyword search found it anyway. The final wording is the first true paraphrase.

### 6.8 Takeaway

Keyword search rescues exact codes. Meaning search rescues paraphrases. Hybrid keeps what both agree on, so it fixes the first case and can add noise to the second. Decide with your own questions (Unit 4.19).

## 7. From tutorial to production app

| Step | Tutorial (`try_hybrid.py`) | Production app |
|---|---|---|
| Keyword index | `BM25Okapi` built in memory from chunk text | Search engine or database full-text search once chunks reach the many thousands |
| Keep in sync | Rebuilt every run | Update BM25 whenever Chroma changes (add, edit, delete), or deleted text still comes back |
| Filters | None | Apply the same date, type and permission filters to both searches |
| Merge | RRF, k = 60 | RRF, then optionally rerank (Unit 4.11) |
| Choose per question | Always both | Route: code-like questions get keyword weight, vague ones lean on meaning |
| Prove it | 5 questions | A test set and retrieval metrics (Unit 4.19) |

Production use cases (Illustrative): support bots (users paste `ERR_CONN_RESET`), contract search (clause numbers, party names), product catalogues (SKUs), this policy bot (form codes).

**Next, stage 3 (not built):** add `step7b_hybrid.py` to the learning copy and a "Search mode" switch (Meaning, Keyword, Hybrid) in `app.py`, with the retrieval table showing each hit's rank in both lists.

## 8. Explain it to someone new (60 seconds)

"Search by meaning is great until someone types a code like EX-310. A code has no meaning, so the AI blurs it with similar codes. Keyword search is the old-school fix: it matches exact words and is great for codes, but it can't tell that 'accommodation' means 'hotel'. So we run both. Each gives a ranked list. We merge by rank, not score, because the scores aren't comparable. A chunk both searches like goes to the top. In our small test it fixed a code question that meaning search had ranked third, tied on three, and made one paraphrase slightly worse. So we measure before we keep it."

## 9. Check yourself

1. Why can't we add a meaning score of 0.51 to a BM25 score of 16.57?
2. A user asks about the "staff discount" and the policy says "employee reduction". Which search finds it?
3. In our test, why did hybrid rank the right chunk 2nd for the accommodation question?
4. A chunk is found by only one search. What does RRF give it?

**Coding task:** change `RRF_K` from 60 to 5 in `try_hybrid.py` and rerun. Does the summary table change? Why or why not?

## 10. Interview Q&A

**What is BM25?** A keyword scoring function. A chunk scores higher when it uses the question's words often, when those words are rare across all chunks, and when the chunk is short.

**Why not meaning search alone?** Embeddings capture meaning, not exact strings. Codes, IDs and rare names get blurred.

**Why not keyword search alone?** It cannot match synonyms. "accommodation" finds nothing when the text says "hotel".

**What is hybrid search?** Run both and merge the ranked lists.

**Why reciprocal rank fusion?** The two scores are on different scales, so RRF uses rank position. No score tuning needed.

**What does hybrid cost?** Two searches, a second index to keep in sync, and a need to measure whether it helps. It can also add noise.

**30-second answer:** Meaning search handles paraphrase and blurs exact codes. BM25 handles exact codes and misses paraphrase. Hybrid merges both by rank with RRF. Use it when questions contain IDs, names or exact wording, and prove it on your own test set.

## Not tested

- Large collections (thousands of similar chunks), timing, memory.
- PDFs and real tokenizer choices (accents, hyphens beyond the simple pattern).
- Weighted hybrid (giving keyword more or less weight).
- Keeping BM25 in sync with Chroma after edits and deletes.
- The RRF constant 60 and the 2009 paper (Cormack, Clarke, Buettcher) are from general knowledge, not re-checked.
