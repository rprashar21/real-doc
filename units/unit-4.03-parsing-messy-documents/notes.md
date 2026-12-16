# Unit 4.3: Parsing messy documents

Curriculum: Module 4, Part 1, Day 28. Code: `building-rag/pdf_extract.py`, `units/unit-4.03-parsing-messy-documents/loader_compare.py`, `building-rag/test_pdf_extract.py`.

Status key used below: **Measured** = we ran it on our files. **General knowledge** = standard industry practice, not yet tested by us.

---

## 1. The idea in one minute (ELI5)

A PDF is not a document. It is a set of instructions: "draw this word at this spot, draw that word at that spot". It has no idea what a sentence, a table or a column is.

A parser is the person who looks at the drawing and rebuilds the sentences. A basic parser reads the words in the order they were drawn. A smart parser looks at where things sit on the page, notices "these words form a table" or "this is a second column", and rebuilds the order a human would read.

Bad parsing means the AI reads scrambled text. It then answers confidently from scrambled text.

## 2. Why this matters for a RAG app

Everything after parsing (chunking, embeddings, search, the answer) is built from the parsed text. Nothing later can recover information lost here.

| Parsing failure | What the chatbot does wrong |
|---|---|
| Words split ("Spr ing Boot") | Keyword search for "Spring Boot" finds nothing |
| Ligature characters ("ﬁxing") | Search for "fixing" misses the passage |
| Columns read straight across | Sentences from two columns are mixed into nonsense |
| Table rows without column headers | "250" is in the text but nobody knows it is the Q3 revenue |
| Scanned page returns empty text | The document looks ingested but is invisible to search |

Rule to remember: **garbage in, confident garbage out.**

## 3. The tools, from cheap to expensive

| Tier | Tool examples | Good at | Weak at | Cost |
|---|---|---|---|---|
| Basic text extractors | `pypdf`, `pdftotext`, PyMuPDF, pdfminer | Clean digital PDFs, simple layouts | Tables, columns, scans | CPU only, near free, very fast |
| Layout-aware parsers | Docling, Unstructured (open source), Marker | Tables, columns, headings, reading order | Scans (unless they run OCR), slower | Free licence, more compute |
| OCR | Tesseract (free), cloud OCR services | Scanned pages | Layout understanding on its own | Free locally, or per page in the cloud |
| Vision model | Multimodal LLMs, hosted parsers like LlamaParse | The worst pages: scans, forms, charts, handwriting | Slowest, can misread, can invent text | Per page, the most expensive |

General knowledge: hosted options (LlamaParse, Azure Document Intelligence, Google Document AI, Unstructured API) charge per page. Check current prices before budgeting. We have not priced them.

## 4. Tables: the hard case

Why tables break text extraction: a table is a grid, and text extraction flattens it into one line of numbers.

```
Quarter  Revenue  Cost
Q1       100      60
Q2       120      70
```

Flattened and split into chunks, one chunk might be just `Q2 120 70`. Nobody, including the model, knows what 120 means.

The rule from the curriculum: **extract tables as tables, and keep the column headers with every row**, so each row makes sense alone:

```
Quarter: Q2 | Revenue: 120 | Cost: 70
```

A layout-aware parser can output a table as Markdown or structured rows. A basic extractor cannot. Later, in Unit 4.10, we also describe each table in words so search can find it.

Business case: finance reports, price lists, invoices, insurance rate tables, clinical results. Wrong numbers here cost money, so this is where better parsing pays for itself.

## 5. Multi-column pages

Two-column layouts (research papers, newsletters, legal documents) are read left to right across both columns by a naive parser. The result mixes the end of line 1 of column A with line 1 of column B.

A layout-aware parser detects the column regions and reads column A fully, then column B. `pdftotext -layout` keeps the spacing but does not understand columns, so it is not a real fix.

## 6. Scanned pages

A scan is a picture of a page, so there is no text to extract. Parsers return empty or near-empty text.

How we spot it: `needs_ocr_review` in `chatbot_rag.py` flags pages with under 30 non-space characters. It is a warning, not proof. A page that is just a photo will also trigger it.

Fix options: OCR (turn the picture into text), or send the page image to a vision model that reads it. Use these only on flagged pages.

## 7. Cost and speed: the tiered approach

Do not run the expensive tool on everything.

1. Parse every file with the cheap extractor.
2. Check each page (empty, tiny, one-word lines, broken tables).
3. Send only the bad pages or files up a tier.

Reason: most pages in most collections are fine on the cheap tier. The expensive tier is slower and costs per page, so it should earn its place.

Always check the result: compare the extracted text against the original on a few sample pages, per document type. Do not trust a parser because it is popular.

## 8. Business use cases

| Business | Document | Main parsing problem | Likely approach |
|---|---|---|---|
| HR / company policy bot | Policy PDFs, handbooks | Repeated headers and footers | Basic extractor plus cleaning (our Unit 4.2 code) |
| Finance / audit assistant | Annual reports, statements | Tables across pages | Layout-aware parser, tables kept with headers |
| Accounts payable | Invoices, receipts | Tables, forms, scans | Layout-aware plus OCR, or a hosted document parser |
| Legal | Contracts, court filings | Columns, scans, clause numbering | Layout-aware, OCR for old scans |
| Research / knowledge base | Academic papers | Two columns, formulas, references | Layout-aware parser |
| Insurance / claims | Forms, handwritten notes | Forms, handwriting | Vision model on those pages |
| Customer support | Product manuals | Mixed text, diagrams, tables | Layout-aware parser |

## 9. What we measured (our real files)

Measured on the 87-page test PDF and a one-page resume PDF, using `loader_compare.py`.

| | `pypdf` (the old loader) | `pdftotext` | `pdftotext -layout` |
|---|---|---|---|
| Lines that are one word | 94% | 13% | 7% |
| Double-space runs | 9,731 | 0 | 179 |
| Ligature characters | 232 | 0 | 0 |
| Total characters | 178,432 | 142,242 | 152,093 |

- The old loader turned running text into `word`, blank line, `word`. `pdftotext` returned normal sentences.
- Resume PDF: `pypdf` gave "Ja v a" and "Spr ing Boot". `pdftotext` gave "Java" and "Spring Boot".
- Effect on our own cleaning code: characters it had to remove fell from 25,084 to 2,365 after the loader swap. Most cleaning rules were repairing the old loader's damage.

Lesson: find which stage is at fault before adding fixes. Three cleanup rules were treating damage that one tool swap removed.

## 10. What we have NOT tested yet

Be honest about this in an interview. A claim without a test is a guess.

- **Tables.** Neither of our PDFs has a real table.
- **Multi-column pages.** Neither has one.
- **A layout-aware parser** (Docling or Unstructured). Not installed. `pdftotext` is a plain extractor, not layout-aware in this sense.
- **A vision model.** Not run on any page.
- **Scans and OCR.** Only page 1 of the long PDF is empty (a cover image), and we did not OCR it.

The curriculum's try-it needs all of these. It is still open.

## 11. How the code is organised

| File | Purpose |
|---|---|
| `pdf_extract.py` | `load_pdf()`: tries `pdftotext`, falls back to `pypdf`. Adds `extractor` to each page's metadata. `PdfLoader` class gives it the same `.load()` shape as LangChain loaders. |
| `chatbot_rag.py` | `load_documents()` calls `PdfLoader` for PDFs. |
| `loader_compare.py` | Rough tool: runs one PDF through many loaders and prints counts plus a page sample. Add a loader as one function and one line in `LOADERS`. |
| `test_pdf_extract.py` | Five checks. Run `../.venv/bin/python test_pdf_extract.py` from `building-rag/`. |

Design choices and their reasons:
- **Fallback instead of failing.** If `pdftotext` is missing the app still runs, with worse text and a printed warning.
- **Same metadata keys as the old loader.** The cleaning code kept working without changes.
- **`extractor` in metadata.** When an answer looks wrong, we can see which tool produced the text.
- **System dependency.** `pdftotext` comes from poppler. A deployment image must install it, or we move to a Python library with the same job.

## 12. How to run the experiment yourself

From the repo root:

```
.venv/bin/python units/unit-4.03-parsing-messy-documents/loader_compare.py path/to/your-file.pdf
.venv/bin/python units/unit-4.03-parsing-messy-documents/loader_compare.py path/to/your-file.pdf 11
```

What to look at:
1. The numbers (one-word lines, double spaces, ligatures, empty pages).
2. The page sample for each loader. Read it. Numbers can hide problems.
3. For a table page: are the columns still lined up, and does each row keep its header?
4. For a two-column page: does column A finish before column B starts?

## 13. Interview questions and answers

**Why can't you just read text out of a PDF?**
A PDF stores positioned text fragments, not sentences, columns or tables. A parser has to rebuild the reading order from positions, and basic parsers guess it.

**What goes wrong with tables in RAG?**
Flattening loses the grid. After chunking, a row can lose its column headers, so a number has no meaning. The fix is to extract tables as tables and keep headers with every row.

**How do you pick a parser?**
By document type and by evidence. Start with the cheap extractor, check samples, and escalate only the documents or pages that fail. Cost and speed rise at each tier.

**When would you use a vision model for parsing?**
For pages the cheaper tools cannot read: scans, forms, handwriting, charts. It is slower and costs per page, and it can misread or invent text, so it needs checking.

**How do you detect a scanned page?**
Very little extractable text on the page. It is only a warning, since a photo page looks the same. Our rule: under 30 non-space characters flags `needs_ocr_review`.

**Tell me about a time the problem was not where you thought.**
We wrote cleanup rules for broken text. Measuring showed the loader was the cause: 94% of lines were single words. Swapping the extractor removed the damage, and our cleaning rules then removed far less (25,084 characters down to 2,365). We had been treating symptoms.

**How do you control cost at scale?**
Tiered parsing, parse once and store the result, hash files so unchanged documents are skipped on re-ingest, and drop boilerplate before embedding.

**What are the risks of your current setup?**
`pdftotext` is a system dependency. The fallback gives worse text without failing loudly. Tables, columns and scans are untested. PyMuPDF, a popular alternative, is dual-licensed (AGPL or paid), so check the licence before a commercial product.

**How would you prove a parser change helped?**
First by eye and counts on sample pages, as we did. Properly, by measuring Recall@k and answer quality on a test set before and after (Part 3 of the curriculum).

## 14. Open questions for when we build the chatbot

- Which document types will users actually upload? That decides the default tier.
- Do we need Docling or a hosted parser, or is the cheap tier enough?
- Where do we run OCR or vision, and who pays per page?
- How do we show users when a page could not be read properly?
