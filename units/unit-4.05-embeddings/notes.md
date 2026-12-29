# Unit 4.5: Embeddings and semantic search

Curriculum: Module 4, Part 1, Days 30-31.
Code: `app/ingestion/embeddings.py`, `try_search.py`, `try_models.py`, `try_guards.py`. Tests: `tests/ingestion/test_embeddings.py` (6 of 6).
Data: `tests/fixtures/sample_policy.md` and `sample_financial.md`, both made up. About 20 chunks.

Labels: **Ran** = we executed it. **Illustrative** = realistic example, not run here.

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

**This unit:** the Retrieval step, finding passages by meaning instead of exact words.

---

## 1. The problem

An employee asks "How much can I spend on a place to sleep?". The policy says "Hotel stays are capped at 180 dollars per night". They share almost no words. Keyword search finds nothing useful. A bot that searches by exact words fails on the most natural questions.

**By the end you will:** explain how search by meaning works, pick an embedding model, avoid mixing models, and predict which questions it will get wrong.

## 2. What an embedding is

**ELI5.** A map where every passage gets a pin. Passages about the same thing land close together. "Hotel price cap" and "how much for a place to sleep" sit near each other. The pin's coordinates are the **embedding**: a list of numbers.

```
        meaning map (really 384 dimensions, drawn in 2)

            .  Meals: 60 dollars per day
          .
                          * Hotels: capped at 180 a night
                        * <-- question: "place to sleep" lands here
     . Flights: use the portal

     Close pins = similar meaning.   Far pins = unrelated.
```

**Technical.** An embedding model reads text and outputs a fixed-length vector (ours: 384 numbers). We compare vectors with **cosine similarity**: 1.0 is the same direction, near 0 is unrelated.

## 3. Searching by meaning

```
INGEST (once per chunk)                  QUESTION (every time)
chunk text                               "How much can I spend on a place to sleep?"
   |                                           |
   v  embedding model                          v  the SAME embedding model
 vector (384 numbers)                       vector (384 numbers)
   |                                           |
   +-------> cosine similarity, every chunk <--+
                       |
                       v
         top 3 chunks, best score first
```

1. Embed every chunk once and keep the vectors.
2. Embed the question with the **same model**.
3. Score every chunk against the question. Return the top few.

## 4. Build it once by hand (no database)

Three functions in `embeddings.py`. **Ran** (tests 6 of 6).

```python
def embed(texts, model_name=MODEL_NAME):
    # normalize_embeddings=True makes every vector length 1, so similarity is a dot product
    return get_model(model_name).encode(texts, normalize_embeddings=True)

def search(question, chunks, vectors, top_k=3, model_name=MODEL_NAME):
    question_vector = embed([question], model_name)[0]
    scores = vectors @ question_vector            # one score per chunk, all at once
    best = np.argsort(scores)[::-1][:top_k]       # indexes of the highest scores
    return [(float(scores[i]), chunks[i]) for i in best]
```

`keyword_search` is a plain exact-word baseline so we can compare. Java parallel: `vectors @ question_vector` is one matrix-vector multiply, replacing a loop that calls `dot(a, b)` for every chunk.

**What a vector database adds (Unit 4.6):** the same two jobs (store vectors, find nearest), but with indexes so it stays fast at millions of chunks, saves to disk, and filters by metadata. Doing it by hand shows there is no magic.

## 5. Choosing an embedding model

Choose by **retrieval quality, language support, input length, privacy, speed and cost**. A bigger model or a longer vector is not automatically better.

**What our experiment showed (Ran, `try_models.py`).** Two local models, about 20 chunks.

| Factor | `all-MiniLM-L6-v2` | `paraphrase-multilingual-MiniLM-L12-v2` |
|---|---|---|
| Language focus | English | Many languages, including Hindi |
| Model size on disk | About 87 MB | About 458 MB |
| Numbers per vector | 384 | 384 |
| Default maximum input | 256 tokens | 128 tokens |
| Cached model load time | About 0.7 s | About 1.2 s |
| Time to embed the collection | About 0.15 s | About 0.07 s |
| English questions, right chunk first | Similar | Similar |
| Hindi and Hinglish, right chunk first | 2 of 6 | 6 of 6 |

One laptop, a small workload, my own Hindi translations (not checked by a native speaker). It shows a pattern, not a benchmark.

**The big lesson: the model must read the whole chunk.** If a chunk is longer than the model's input limit, the tail is dropped with no error. Text in the dropped part adds nothing to the vector.

- **156 of 273 PDF chunks (57%)** were over the multilingual model's limit.
- None of those chunks were over the English model's limit.
- One financial table was over the English model's limit.

Count with **each model's own tokenizer**. Character counts are only a guess. **Ran** (`try_guards.py`):

```python
def fits_model(text, model_name=MODEL_NAME):
    model = get_model(model_name)
    word_pieces = len(model.tokenizer(text)["input_ids"])
    limit = model.max_seq_length
    return word_pieces, limit, word_pieces <= limit
```

```
fits_model("Hotel stays are capped at 180 dollars per night.")  -> (12, 256, True)
fits_model(<same sentence repeated 60 times>)                   -> (602, 256, False)
```

**Which model for which use case**

| Use case | Starting choice | What to verify |
|---|---|---|
| Small English-only chatbot | Compact English model (MiniLM is a baseline) | Retrieval on real questions |
| Hindi, Hinglish or multilingual users | Multilingual model | Real languages, mixed-language questions, input limit |
| Hindi questions over English documents | Model with cross-language retrieval | Whether the question finds the right English passage |
| Short questions over long passages | Model trained for question-to-passage retrieval | Whether it needs separate query and document prompts |
| Legal, financial, technical text | General model plus specialist candidates | Terminology, numbers, abbreviations |
| Sensitive documents | Local model | Hardware, licence, upkeep |
| No wish to host models | Hosted embedding API | Privacy terms, cost, quotas, latency |
| Search images or diagrams | Multimodal embedding model | Whether text extraction would lose information |

A specialist model cannot repair missing table headers or wrongly extracted numbers (Units 4.3, 4.4).

| Local model | Hosted API |
|---|---|
| No API charge, uses your hardware | Provider charges per token |
| Text stays on your machine | Text leaves your infrastructure |
| You manage memory and model versions | You manage quotas, retries, provider changes |
| Quality must be tested | Quality must be tested |

We did not test hosted models, so we cannot say they would do better.

**Selection process:** define languages, privacy, hardware and volume. Pick a few candidates including a simple baseline. Write 20 to 50 realistic questions with the right passages marked. Check input lengths first. Measure whether the right passage is first and in the top few. Measure speed and cost. Confirm on extra questions.

## 6. Don't mix models

Rule: chunks and questions must use the **same model**. Changing the model means **re-embedding every chunk**.

**Measured (Ran), 10 English questions, about 20 chunks:**

| Chunks embedded with | Question embedded with | Right chunk first | Top score, question 1 |
|---|---|---|---|
| English | English | 9 of 10 | 0.59 |
| Multilingual | Multilingual | 9 of 10 | 0.49 |
| English | **Multilingual** | 9 of 10, but **a different question missed** | **0.36** |
| Multilingual | **English** | 9 of 10 | **0.31** |

The same sentence through both models: vector similarity **0.46**. The same model gives 1.00.

What this shows, honestly:
- **Mixing did not break this small test.** Both models are related MiniLM models with 384 numbers, and 20 chunks is an easy search.
- **It still degrades silently.** Scores fell from 0.59 to 0.36 and a different question went wrong. A "not found below 0.4" cutoff tuned for one model would now reject correct answers.
- **Same size means no error.** A model with a different vector size would raise a shape error (expected from the maths, we did not run it).
- **A bigger collection should hurt more.** Not measured.

**Production habit (Ran, `try_guards.py`):** store the model name with the index and check it before every search.

```python
def assert_same_model(stored_model_name, question_model_name):
    if stored_model_name != question_model_name:
        raise ValueError(f"Index was built with {stored_model_name} "
                         f"but the question uses {question_model_name}.")
```

## 7. Where meaning-based search fails

- **Exact names, product codes, IDs, rare terms.** Measured below.
- **Numbers.** "180 dollars" and "260 dollars" look alike to the model.
- **Negation.** "refunded" and "not refunded" can score close.
- **A language the model was not trained on.** Measured: 2 of 6 on Hindi and Hinglish.
- **Text past the input limit.** Measured above.
- **Fix (Unit 4.9): hybrid search.** Run keyword search and meaning search, merge the results, and add metadata filters.

### Try it (curriculum) (Ran, `try_search.py`)

8 policy chunks, `all-MiniLM-L6-v2`.

| Question | Meaning search | Exact-word search |
|---|---|---|
| "How much can I spend on a place to sleep when I travel?" (own words) | **Hotels first, 0.64.** Meals second (0.48). Correct. | Three-way tie at 1 on the word "travel". No useful answer. |
| "EX-204" (exact form code) | Top hit (Claiming, 0.18) contains the code. The Flights chunk that also has it is **not in the top 3**. Scores near noise. | Finds both chunks that contain it. Correct. |
| "LR-11" (exact form code) | Correct chunk first, but score only 0.16. | Correct chunk, alone. |

```
  Paraphrase question:   meaning search wins       (what embeddings are for)
  Exact code question:   keyword search wins       (meaning scores are near random)
```

Search always returns something, even when nothing is relevant. Treat a low top score as "probably not in the documents". Limits: 8 chunks, 3 questions, one model.

## 8. How production RAG apps use this

| Business | Question style | What they do |
|---|---|---|
| HR or support bot | "Can I expense a taxi?" while the policy says "ride-share" | Meaning search, small local or hosted model |
| Legal team search | "Find clauses like this one" | Meaning search across contracts, top results reviewed by a person |
| Indian customer support | Hindi or Hinglish messages | Multilingual model, tested on real messages (English model: 2 of 6 here) |
| Product catalogue with SKUs | Vague descriptions plus exact codes | Hybrid search, meaning plus keyword |
| Regulated or sensitive data | Any | Local model so text never leaves the machine |

**Hybrid example (Ran, `try_guards.py`).** Merge a meaning ranking and a keyword ranking. A chunk near the top of either list rises. This is Reciprocal Rank Fusion, a common merge method. Unit 4.9 builds the real version.

```python
def rrf_merge(rankings, k=60):
    scores = {}
    for ranking in rankings:
        for position, chunk_id in enumerate(ranking):   # position 0 = best
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + position + 1)
    return sorted(scores, key=scores.get, reverse=True)
```

```
meaning:  ["hotels", "meals", "transport"]     keyword: ["claiming", "flights"]
rrf_merge -> ['hotels', 'claiming', 'meals', 'flights', 'transport']
```

**Not found guard (Illustrative).** A minimum score turns a weak match into "not in the documents". The threshold depends on the model and must be tuned on real questions. We have not tuned one.

```python
MIN_SCORE = 0.30     # placeholder, NOT tuned
results = search(question, chunks, vectors, top_k=3)
if results[0][0] < MIN_SCORE:
    answer = "I could not find this in the documents."
```

### Cost, time, upkeep

- **Cost:** embedding runs once per chunk at ingest and once per question. Local is free but uses CPU and RAM. Hosted is per token, so skipping unchanged files (Unit 4.2) saves money.
- **Time:** ingest time grows with chunk count. A question is one embedding.
- **Upkeep:** changing the model or the chunking means re-embedding everything. Keep the model name and chunk settings in metadata.
- **Disk (calculated, not measured):** 384 numbers as 4-byte floats is about 1.5 KB per chunk, before any index overhead.

## 9. Not tested yet

- Hosted embedding models and their prices.
- Any model other than the two MiniLM models.
- Hindi at scale or with a native speaker's review.
- A different-size model mixed in (the shape error).
- Mixing on a large collection.
- A minimum-score threshold.
- Retrieval on the long PDF with real questions.

## 10. Run it yourself

From the repo root:

```
.venv/bin/python units/unit-4.05-embeddings/try_search.py
.venv/bin/python units/unit-4.05-embeddings/try_models.py
.venv/bin/python units/unit-4.05-embeddings/try_guards.py
.venv/bin/python -m tests.ingestion.test_embeddings
```

`try_models.py` downloads the second model on first run (about 460 MB). All three run locally with no API key.

## 11. Check yourself

**Design questions**
1. Your users write in English, Hindi and Hinglish, and documents are English. Which model, and what 3 checks before you commit?
2. A teammate swaps the embedding model "to try a better one" and search quality drops with no errors. What happened, and what guard stops it?
3. Users search "SKU-88213" and get unrelated results. Why, and what do you add?

**Coding task:** write `is_weak_match(results, min_score)` that returns True when the best score is below the cutoff. Test it on `try_search.py` results for "EX-204".

**30-second answer:** "An embedding model turns each chunk and the question into vectors with the same model. We rank chunks by cosine similarity and return the top few. It finds paraphrases that keyword search misses, but it is weak on exact codes, numbers and negation, so production uses hybrid search. I choose the model by testing real questions in the users' languages, check chunk length against the input limit, and store the model name with the index because mixing models fails silently."

## 12. Interview questions and answers

**What is an embedding?**
A list of numbers that represents the meaning of a text. Similar meanings give vectors that point the same way.

**How does semantic search work?**
Embed the chunks once. Embed the question with the same model. Rank chunks by cosine similarity and return the top few.

**What does a vector database add?**
Fast nearest-neighbour search at scale, persistence and metadata filtering. The idea is the same as our three-line search.

**Why can't you mix embedding models?**
Each model has its own number space. In our test, mixing two same-size models gave no error, scores dropped from 0.59 to 0.36, and a different question went wrong. It fails quietly, so store the model name with the vectors.

**How do you choose a model?**
Test candidates on real questions in the users' language. Compare hit rate, then input limit against chunk size, cost, privacy and upkeep.

**What is the input limit and why care?**
Each model reads only so many word pieces. The rest is dropped without an error. With the multilingual model, 57% of our PDF chunks were over its limit.

**When does semantic search fail?**
Exact codes and names, numbers, negation, unsupported languages, text past the input limit. Hybrid search and filters are the usual fix.

**How do you know a result is bad?**
The top score is low. Search always returns the nearest chunk, even if nothing is close. Set a minimum score and say "not found" below it. The threshold depends on the model and must be tuned on real questions. We have not tuned one.

**Local or hosted model?**
Local when privacy or per-call cost matters and quality is enough. Hosted when you need something bigger and accept the cost and data leaving your machine. Decide by testing both on your own questions.
