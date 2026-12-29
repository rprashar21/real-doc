**BM25** (Best Matching 25) is a classic, probabilistic keyword-based ranking algorithm used to score how relevant a document is to a search query. As the page you're reading notes in Unit 4.9 (*Keyword and Hybrid Search*), it excels at finding exact names, product codes, IDs, numbers, and literal phrases that semantic (vector) search often misses.

### How It Works (Definition)

BM25 improves on basic TF-IDF by scoring each query term against a document using three main signals:

* **Term Frequency (TF) with saturation:** Appearing once vs. a few times matters a lot, but repeating a word 50 times yields diminishing returns (controlled by parameter $k_1$).
* **Document Length Normalization:** Short passages shouldn't be penalized, and long documents shouldn't win just because they contain more words (controlled by parameter $b$).
* **Inverse Document Frequency (IDF):** Rare words (like `ERR-4092` or `pgvector`) boost the score far more than common words (like `the` or `document`).

In standard form, the score of document $D$ for query $Q$ is:

$$\text{score}(D, Q) = \sum_{i=1}^{n} \text{IDF}(q_i) \cdot \frac{f(q_i, D) \cdot (k_1 + 1)}{f(q_i, D) + k_1 \cdot \left(1 - b + b \cdot \frac{\vert{}D\vert{}}{\text{avgdl}}\right)}$$

where $f(q_i, D)$ is term $q_i$'s frequency in $D$, $\vert{}D\vert{}$ is document length, and $\text{avgdl}$ is the average document length across the collection.

---

### Example (Why BM25 Matters in RAG)

Suppose a user asks: **"What changed in SKU-8841 after the Q3 patch?"**

* **Passage A (long, semantically close):** *"Our quarterly infrastructure release improved latency across microservices and updated team onboarding guides."* — High semantic similarity, but **zero** match on `SKU-8841` or `Q3`.
* **Passage B (short, exact match):** *"SKU-8841: updated voltage limit to 12V in the Q3 patch."* — Exact token matches on `SKU-8841` and `Q3` give BM25 a strong score.

In **hybrid RAG**, you run BM25 and dense vector search in parallel, then merge their rankings—commonly with **Reciprocal Rank Fusion (RRF)**—so exact identifiers and conceptual matches both surface.



Here is a complete, concrete walkthrough using a **3-document knowledge base** so you can see every step from raw documents → BM25 scoring → Hybrid Search + RRF merging → Reranking → Document Improvement workflow.

---

### 1. Example Documents & Query

**User Query:** `"How do I fix ERR-504 timeout in gateway?"`

* **Doc 1 (Short, exact match):**
> `ERR-504 timeout occurs when the gateway fails to receive a response from the upstream service within 30s. Fix: increase gateway_timeout in config.yaml.`


* **Doc 2 (Medium, partial keyword match):**
> `Gateway timeout troubleshooting: check network latency, firewall rules, and load balancer health checks. Timeout errors often indicate an overloaded backend.`


* **Doc 3 (Long, mostly unrelated):**
> `Our deployment guide covers gateway setup, SSL certificates, routing rules, logging, monitoring dashboards, authentication tokens, rate limiting, and scaling policies for production environments.`



---

### 2. How BM25 Scores Each Document

BM25 tokenizes the query into terms: `err-504`, `timeout`, `gateway` (ignoring stop words like `how`, `do`, `i`, `in`).

For each term, BM25 computes:

* **IDF (Inverse Document Frequency):** How rare the term is across the 3 docs.
* `err-504` appears in only **1 of 3** docs → **High IDF** (e.g., `1.10`)
* `timeout` appears in **2 of 3** docs → **Medium IDF** (e.g., `0.41`)
* `gateway` appears in **3 of 3** docs → **Low IDF** (e.g., `0.00` or near-zero)


* **TF Saturation & Length Normalization:** Rewards matching terms without letting long docs dominate.

| Doc | Matching Terms | Raw Keyword Intuition | BM25 Rank |
| --- | --- | --- | --- |
| **Doc 1** | `err-504` (1x), `timeout` (2x), `gateway` (2x) | Hits the **rare exact code** `ERR-504` + short length | **#1** |
| **Doc 2** | `timeout` (2x), `gateway` (1x) | Good match on `timeout`, misses `err-504` | **#2** |
| **Doc 3** | `gateway` (1x) | Only hits the common word `gateway` + long doc | **#3** |

*(In contrast, a dense vector search might rank Doc 2 higher if it focuses heavily on the concept of "troubleshooting timeout errors" and misses the literal token `ERR-504`.)*

---

### 3. How Merging Works: Reciprocal Rank Fusion (RRF)

BM25 scores (e.g., `0` to `15+`) and Vector similarity scores (e.g., `0.0` to `1.0`) are on completely different scales, so you **don't add raw scores**. Instead, **RRF** combines their **rank positions** using:

$$\text{RRF}(d) = \sum_{r \in \text{lists}} \frac{1}{k + \text{rank}_r(d)} \quad (\text{usually } k = 60)$$

Suppose **BM25** and **Vector Search** return these rankings:

* **BM25 list:** 1st = Doc 1, 2nd = Doc 2, 3rd = Doc 3
* **Vector list:** 1st = Doc 2, 2nd = Doc 1, 3rd = Doc 3

| Doc | BM25 Rank | Vector Rank | RRF Calculation | Merged Rank |
| --- | --- | --- | --- | --- |
| **Doc 1** | #1 | #2 | $\frac{1}{61} + \frac{1}{62} = 0.03252$ | **#1 (tie)** |
| **Doc 2** | #2 | #1 | $\frac{1}{62} + \frac{1}{61} = 0.03252$ | **#1 (tie)** |
| **Doc 3** | #3 | #3 | $\frac{1}{63} + \frac{1}{63} = 0.03175$ | **#3** |

Any document that ranks well in **both** lists floats straight to the top.

---

### 4. How Reranking Works

Hybrid search + RRF is fast, so it typically grabs the **top 20–50 candidates**. A **Reranker** (a cross-encoder model) then reads the **query and each candidate passage together** word-by-word to judge true relevance:

1. Input pair 1: `("How do I fix ERR-504 timeout in gateway?", Doc 1)` → Relevance score: **0.96** (contains exact fix: `increase gateway_timeout`)
2. Input pair 2: `("How do I fix ERR-504 timeout in gateway?", Doc 2)` → Relevance score: **0.71** (general troubleshooting, no exact fix)
3. Input pair 3: `("How do I fix ERR-504 timeout in gateway?", Doc 3)` → Relevance score: **0.08** (irrelevant)

You send only the **top 3–5 reranked passages** (Doc 1, then Doc 2) to the LLM.

---

### 5. Document Improvement Workflow

Even the best BM25 + RRF + Reranker pipeline fails if the documents are poorly prepared. Use this workflow before indexing:

1. **Parse cleanly (keep structure):** Use layout-aware parsers (like Docling or Unstructured) so headings, lists, and tables stay intact—don't flatten tables into unreadable text.
2. **Enrich with context (contextual chunking):** Prepend the document title, section, and metadata to every chunk so a chunk never loses its subject:
* *Before:* `Fix: increase gateway_timeout in config.yaml.`
* *After:* `[Doc: API Gateway Troubleshooting | Section: Error Codes | Error: ERR-504] Fix: increase gateway_timeout in config.yaml.`


3. **Standardize exact terms:** Keep canonical error codes, IDs, SKUs, and acronyms alongside plain-English descriptions so **both** BM25 and vector search catch them.
4. **Attach metadata for filtering:** Store `doc_type`, `version`, `date`, and `access_role` so you can filter outdated or restricted docs **during** retrieval.
5. **Measure & iterate:** Track **Recall@5** on a golden test set of 20–30 real questions before and after each change (chunking → hybrid → reranking).