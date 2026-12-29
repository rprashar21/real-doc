# Unit 4.4: Chunking

Curriculum: Module 4, Part 1, Day 29.
Code: `app/ingestion/chunking.py`. Tests: `tests/ingestion/test_chunking.py` (17 of 17 pass). Demos in this folder: `try_chunking.py`, `try_overlap.py`, `try_other_ways.py`, `try_tables.py`. Test files: `tests/fixtures/sample_policy.md` and `sample_financial.md` (both made up).

Labels: **Ran** = we executed it. **Illustrative** = realistic example, not run here. Check the library docs before using it.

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

**This unit:** cutting documents into the passages that retrieval returns.

---

## 1. The problem

An employee asks "What is the hotel limit?". Your policy is one 40-page document. If you send all of it, you pay for 40 pages of tokens to answer one line. If you embed it as one piece, the vector is a blurry average of travel, meals, claims and lost receipts, so search cannot tell which part answers the question.

Cut it badly and it is worse. Search returns a passage that ends on the heading "1.2 Hotels" with the hotel rule on the next page.

**By the end you will:** split a document four ways, choose size and overlap, keep labels on every passage, and judge a split by reading it.

## 2. Intuition

A textbook is too big to hand someone who asks one question. You tear out the right page. Chunking is cutting the book into pages **before** anyone asks, so search can return the right page. A good page makes sense alone.

```
  cleaned page text
        |
        v
  +-----------+     by size:      |chunk|chunk|chunk|            (cuts at natural breaks)
  |  splitter | --> by sections:  |## Flights|## Hotels|## Meals|   (cuts at headings)
  +-----------+
        |
        v
  chunks, each with labels:  title | section | source | page | chunk_index | start_index
```

## 3. Why split documents

- **Search precision.** Search compares the question to passages. A whole document is one blurry average of many topics.
- **Model limits and cost.** The model has a limited context and you pay per token. Send the right 200 tokens, not 20,000.
- **Passages travel alone.** Search returns a chunk with no page around it, so each chunk must carry its own labels (section 6).

## 4. Ways to split

The curriculum names four. We built the first two. Status is honest.

| # | Way | How it cuts | Best for | Watch out | Status |
|---|---|---|---|---|---|
| 1 | **By size** | About N characters, preferring paragraph, line, sentence, then word breaks | Text with no headings: reports, transcripts, PDFs | A heading can be split from its text (we saw it) | **Built** `chunk_by_size` |
| 2 | **By paragraphs and sentences** | At blank lines or sentence ends, grouped up to a size | FAQs, articles, chat | Question and answer can land in different chunks | **Ran** `try_other_ways.py` |
| 3 | **By the document's own sections** | At headings or numbered clauses | Policies, manuals, wikis, contracts | Needs real headings. `pdftotext` output has none (Unit 4.3) | **Built** `chunk_by_sections` (Markdown) |
| 4 | **By change in meaning (semantic)** | Embed sentences, cut where the topic shifts | Long essays with no headings | One embedding call per sentence at ingest. Gain over recursive is not guaranteed. | Not built |

```
  Does the document have structure (headings, clauses)?
     |-- yes --> cut at the structure
     |            |-- a section is still too long? --> cut it again by size (we do this)
     |-- no  --> by size with overlap (we do this)
                  |-- chunks read badly alone? --> add labels or context (section 6)
```

Other methods exist, such as small-to-big (search small, send the larger parent) and an LLM-written context note per chunk. They are outside this unit.

## 5. Size and overlap

```
chunk 1: [................ end of idea A ....]
chunk 2:                     [.. end of idea A ..... idea B ....]
                              ^^^^^^^^^^^^^^^
                              overlap: repeated, so an idea cut at the edge appears whole in one chunk
```

- **Small chunk:** precise match, but may lose context ("it" refers to what?).
- **Large chunk:** keeps context, but holds several topics and adds noise for the model.
- **Overlap:** repeats the edge so a cut idea survives. Cost: a little more storage and embedding. A common start is 10 to 15 percent of the chunk size.
- **Our start:** 800 characters (about 200 tokens in English) with 100 overlap. It is a starting value, not a tuned one.

**Does overlap confuse the LLM?** The model cannot tell which text is overlap. If search returns two neighbouring chunks, the shared text appears twice in the prompt. It wastes a few tokens and can read as emphasis. The fix: every chunk stores `start_index` (its position in the parent text), so `merge_overlaps` can sort neighbours and add only the new part.

**Ran** (`try_overlap.py`, `sample_policy.md`, size 800, overlap 100):

```
chunk 0 starts at 0, length 635
chunk 1 starts at 621
shared characters (overlap): 14
characters sent as-is:       1215
characters after merging:    1201  (1 passage)
```

The splitter overlaps at the nearest natural break, so the shared part is up to 100 characters, and only 14 here. An earlier toy test with a full overlap sent 396 characters and 349 after merging. Merging all chunks of a text rebuilds the original exactly (3 tests). Chunks from different sections never merge. With no overlap there are no duplicates, but an idea cut at the edge is lost to both halves.

## 6. Keep the labels

Each chunk carries its document title and section, so it still makes sense alone and can be cited.

```python
label(chunk)   # "sample_policy | Acme Travel and Expense Policy > 1. Booking travel > 1.2 Hotels | #2"
```

| Key | Example | Set by |
|---|---|---|
| `title`, `source`, `page` | `sample_policy`, `documents/policy.md`, `3` | Loader (Unit 4.2) |
| `section` | `1. Booking travel > 1.2 Hotels` | `chunk_by_sections` |
| `chunk_index` | `2` | Numbered per source file |
| `start_index` | `621` | Position in the parent text, used by `merge_overlaps` |

Why section is not optional: a chunk reading "The cap is 260 dollars" is useless without "Hotels" above it.

## 7. The two splitters in code

**By size (Ran).** Python library: LangChain `RecursiveCharacterTextSplitter`. It tries a blank line, then a newline, then a space, then a character. It only falls to the next separator if a piece is still too big.

```python
from langchain_text_splitters import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(
    chunk_size=800,        # characters, not tokens
    chunk_overlap=100,     # end of one chunk repeats at the start of the next
    add_start_index=True,  # adds metadata["start_index"]
)
chunks = splitter.split_documents(documents)   # copies each Document's metadata to its chunks
```

**By sections (Ran).** `MarkdownHeaderTextSplitter` cuts at `#`, `##`, `###`, then the size splitter cuts any section that is still too long. Every piece keeps its section label.

```python
header_splitter = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
    strip_headers=False,   # keep the heading inside the chunk so it reads well alone
)
```

**By sentences and by clauses (Ran, `try_other_ways.py`).** Plain `re` rules so you can see the logic:

```python
sentences = re.split(r"(?<=[.!?])\s+", text)        # cut after . ! ?
clauses   = re.split(r"\n(?=\d+\.\d+ )", text)      # cut before "1.1 ", "2.1 " ...
```

```
=== by sentences (max 80 characters) ===
  'How do I reset my password? Click Forgot password on the login page.'
  'We email a link. The link expires in 1 hour. How do I change my email?'   <- next question started
  'Open Settings, then Profile.'                                              <- its answer is cut off
=== by clauses ===
  '1.1 The supplier delivers within 30 days.'
  '1.2 Late delivery costs 2 percent per week.'
  '2.1 Either party may end this contract with 60 days notice.'
```

The sentence split shows the failure to watch: a question and its answer land in different chunks.

**By meaning (Illustrative, not built).** Needs an embedding model, so one call per sentence at ingest.

```python
from langchain_experimental.text_splitter import SemanticChunker
from langchain_openai import OpenAIEmbeddings

chunks = SemanticChunker(OpenAIEmbeddings()).split_documents(documents)
```

## 8. Tables: the failure plain size-cutting causes

A table row only makes sense with its header. A size cutter does not know tables exist.

```
Whole table:                           After a size cut:
| Line item        | 2025   | 2024 |   chunk A: | Line item | 2025 | 2024 |
|---|---|---|                                    | Revenue   | 412,300 | 380,300 |
| Revenue          | 412,300| ...  |
| Operating profit | 51,900 | 42,400|  chunk B: | Operating profit | 51,900 | 42,400 |
                                                  ^ which number is 2025? the header is in chunk A
```

**What we built: `chunk_with_tables`.** Split at headings, keep each table whole, and if a table is too long cut it **between rows only**, repeating the header on every piece. Each table chunk starts with `Section: ...` and the caption line above the table (for example "All figures are in USD thousands").

**Measured (Ran, `try_tables.py`, one made-up report with 3 tables).** An "orphan" is a chunk with table rows but no header line.

| Chunk size | By size | By headings only | Table-aware |
|---|---|---|---|
| 800 | 0 orphans | 0 orphans | 0 orphans |
| 500 | **1 orphan** | **2 orphans** | **0 orphans** |

- At 800 there is no difference **on this sample**, because every table is shorter than 800 characters. Real statements have dozens of rows.
- Tests (7, all pass): every table chunk keeps its header at 300, 500 and 800 characters, no row is cut in the middle, all 25 data rows survive.
- **Limit:** this works on Markdown `|` tables only. Our PDF path gives flattened text, so PDFs need a layout parser first (Unit 4.3, still untested).
- We did not run a retrieval test on these chunks.

## 9. How production RAG apps choose

| Business | Document | Way to split | Label to keep |
|---|---|---|---|
| HR or expense policy bot | Markdown or Word policy | Sections, then size for long ones | title, section |
| Legal | Contract with numbered clauses | Clauses (section 7) | clause number, party |
| Support | Help articles, wikis | Sections | article title, section |
| Support | Chat or email threads | One message or paragraph per chunk | thread id, date, sender |
| Research or reports | Long PDF, no headings | Size with 10 to 15 percent overlap | title, page |
| Finance | Reports with tables | Table-aware (section 8) | section, table caption |
| Training | Slide decks | One slide per chunk | deck title, slide number |

**How to choose in practice**
1. Look at the documents. Headings or clauses present: start with sections.
2. No structure: size with 10 to 15 percent overlap.
3. Write 10 to 20 real questions. For each, check whether the right chunk comes back and reads fine alone.
4. Only add the costly methods (semantic, LLM-written context) if step 3 shows a gap the cheap ones leave.

**Cost, time, upkeep.** The splitters run locally, so no API cost, and take milliseconds per document. Smaller chunks mean more chunks, so more embeddings (Unit 4.5) and more vectors. Changing the size changes every chunk, so everything must be re-embedded. Pick early and record the strategy in the metadata.

## 10. Try it: measured on `sample_policy.md` (Ran)

2,943 characters, 4 sections, 6 subsections. `try_chunking.py`.

| | By size | By sections |
|---|---|---|
| Chunks | 4 | 8 |
| Shortest / longest / average (characters) | 439 / 687 / 585 | 154 / 467 / 286 |

Reading the chunks:
- **By size, chunk #0 ends with the heading `### 1.2 Hotels`.** The hotel text starts chunk #1. Alone, chunk #0 ends on a title with nothing under it.
- **By size, one chunk mixes topics.** Chunk #2 holds meals, local transport and the start of claims. A question about taxis pulls in meals and claims.
- **By sections, each chunk is one topic.** The Hotels chunk holds the whole rule (180 and 260 dollars) and its label says where it came from.
- **By sections, the shortest is 154 characters.** Very short chunks can lack context. Merging tiny sections is a known improvement, not built.

Verdict for this document: sections. It is one document, so it does not prove sections win everywhere.

## 11. Not done yet

- **PDFs get size splitting only.** `pdftotext` output has no heading markers.
- **Characters, not tokens.** Models count tokens. `tiktoken` is installed if we switch.
- **No answer-quality measurement.** We judged chunks by reading five of them. Testing whether one split gives better answers needs the retrieval test from Unit 4.7 onward.
- **Semantic chunking** and the other advanced methods are not built.
- **Section label repeats the document title** (harmless). **Trailing double spaces** appear in section chunks, and `clean_text` removes them if run first.

## 12. Run it yourself

From the repo root:

```
.venv/bin/python units/unit-4.04-chunking/try_chunking.py
.venv/bin/python units/unit-4.04-chunking/try_overlap.py
.venv/bin/python units/unit-4.04-chunking/try_other_ways.py
.venv/bin/python units/unit-4.04-chunking/try_tables.py
.venv/bin/python -m tests.ingestion.test_chunking
```

`try_chunking.py` also takes your own Markdown file as an argument. Read five chunks from each split and ask: would this make sense to a reader with no other context?

## 13. Check yourself

**Design questions**
1. A 300-page contract PDF has numbered clauses but `pdftotext` returns no headings. How do you split it, and what label do you keep?
2. Users ask short factual questions ("hotel limit?") and long reasoning questions ("compare our flight and rail rules"). One chunk size or two? What would you test?
3. You halve the chunk size. Name two costs that change besides search quality.

**Coding task:** write `chunk_by_paragraphs(text, max_chars)` that groups blank-line paragraphs up to a size, in the style of `chunk_by_sentences`. Add one test that no chunk cuts a paragraph in half.

**30-second answer:** "Whole documents are too blurry to search and too big to send, so I split them into passages. I cut at the document's own structure first, headings or clauses, and use a size splitter with about 10 to 15 percent overlap only inside long sections or when there is no structure. Every chunk keeps its title and section, and tables are kept whole with their headers. I judge a split by reading chunks and testing real questions, and I re-embed everything if I change the size."

## 14. Interview questions and answers

**Why not embed whole documents?**
One vector for a whole document blurs many topics together. Search gets vague, and you send far more text to the model than the answer needs.

**What is overlap for?**
An idea cut at a chunk edge would be half in each chunk, and neither half matches the question well. Repeating the edge keeps the idea whole in at least one chunk.

**How do you pick chunk size?**
Start near 200 to 500 tokens, then test with real questions. Short factual answers like small chunks. Questions that need reasoning across a paragraph like larger ones. The test is "does the right chunk come back and make sense alone".

**Why keep labels on each chunk?**
Search returns the chunk alone. The label lets the model and the user know where it came from, and lets you show a citation.

**When do sections beat fixed size?**
When the document has real structure (headings, clauses). The cut then follows the author's own topic boundaries.

**What breaks fixed-size splitting?**
Headings separated from their text, tables cut in half, and chunks that mix topics.

**Does overlap confuse the LLM?**
It cannot tell which text is overlap, so shared text appears twice. It costs a few tokens. We store `start_index` on each chunk and merge neighbours before building the prompt.
