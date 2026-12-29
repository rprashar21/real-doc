# Unit 4.2: Loading and cleaning documents

Curriculum: Module 4, Part 1, Days 26-27. Code: `app/ingestion/` (`loaders.py`, `pdf_extract.py`, `cleaning.py`, `change_tracking.py`, `pipeline.py`) and `scripts/run_ingestion.py`.
Next unit: `units/unit-4.03-parsing-messy-documents/notes.md` (parser comparison, extractor swap).

Status key: **Measured** = we ran it on our files. **General knowledge** = standard practice, not tested by us.

---

## What is RAG?

**RAG = Retrieval-Augmented Generation.**

**Simple definition:** RAG lets an AI answer questions from your own documents.
It first looks up the relevant pages, then writes the answer using only those pages.

| Word | Meaning | What happens |
|---|---|---|
| **Retrieval** | Fetching | Search your documents for the passages most relevant to the question |
| **Augmented** | Added to | Paste those passages into the prompt next to the question |
| **Generation** | Writing | The model writes the answer, using those passages |

RAG is a pattern, not a model. Your code searches your own documents at question time, puts the best passages into the prompt, and asks the model to answer from them. The model is unchanged. Only its input is better.

```
  Question --> RETRIEVE passages --> AUGMENT the prompt --> GENERATE answer + sources
```

**This unit:** preparing the documents (loading and cleaning) so retrieval has good text to search.

---

## 1. The idea in one minute (ELI5)

A photocopier. You feed in a stack of papers and get copies. The copies come out with smudges, a page header on every sheet and page numbers at the bottom.

- **Loading** is running the photocopier: getting the text out of each file.
- **Cleaning** is wiping the smudges and removing repeated headers and page numbers, without erasing the real writing.
- **Metadata** is the label on each copy: which file, what type, what date.

Why labels matter: the chatbot can answer "from leave-policy.pdf, page 3", and a user can check it.

```
  Files (TXT, MD, PDF, DOCX)
            |
            v
  1. LOAD + LABEL        one Document per PDF page (text + title, type, date, page)
            |
            v
  2. REMOVE HEADERS      needs ALL pages of one file
     AND FOOTERS
            |
            v
  3. TIDY WHITESPACE     one page at a time
            |
            v
  Clean Documents  --->  Chunking (Unit 4.4)
```

## 2. Loaders

A loader takes a file path and returns a list of `Document` objects. Each `Document` has `page_content` (the text) and `metadata` (a dict of labels).

### The loaders we use

| Loader | File types | Use it when | Pros | Cons |
|---|---|---|---|---|
| `TextLoader` | `.txt`, `.md` | The file is already plain text or Markdown | Exact text, nothing lost. Markdown headings stay as `#` lines, which chunking uses later. | One Document per file. We assume UTF-8, so other encodings fail. |
| `pdftotext` (poppler), wrapped by `PdfLoader` | `.pdf` | First choice for any PDF with real text | Clean sentences, fast, one Document per page. **Measured:** read our long test PDF as normal text. | A system program, not a pip package. If it is missing, we fall back. No OCR, no table or column understanding. |
| `PyPDFLoader` (pypdf), the fallback in `PdfLoader` | `.pdf` | `pdftotext` is not installed | Pure Python, installs anywhere with pip, so the app still runs | **Measured:** turned our long test PDF into 94% one-word lines, split letters ("Ja v a"), ligatures ("ﬁxing") and double spaces |
| `Docx2txtLoader` | `.docx` | Word documents that are mostly prose | Simple, no setup | Text only. Headings, tables and lists lose their structure (general knowledge). One Document for the whole file, so no page numbers. |

**Not used yet:** OCR for scanned pages, vision models, layout-aware parsers. They come in Unit 4.3. A scanned PDF page has almost no extractable text, so we only flag it (see below).

### How `load_file` picks one

```
  extension                 loader
  .txt / .md   ------->     TextLoader(utf-8)
  .pdf         ------->     PdfLoader   (pdftotext first, pypdf as backup)
  .docx        ------->     Docx2txtLoader
  anything else ------>     ValueError("Unsupported file type")
```

`load_documents(folder)` walks the folder, calls `load_file` on each supported file, and keeps going if one file fails. A broken file is reported, not fatal.

### Scanned pages: the OCR flag

OCR (Optical Character Recognition) turns an image of text, such as a scan or a photo, into real text. We do not run it yet. We only detect the need: if a PDF page has fewer than 30 non-space characters, it gets `needs_ocr_review = True`. It is a warning signal, not proof of a scan (a cover page with a logo looks the same).

### Which loader should I choose?

```
  Is it plain text or Markdown?   --> TextLoader
  Is it a PDF?
     Has real, selectable text?   --> pdftotext (pypdf if unavailable)
     Is it a scan or an image?    --> needs OCR or vision (Unit 4.3)
  Is it a Word file?              --> Docx2txtLoader
  Tables, columns, complex layout --> layout-aware parser (Unit 4.3)
```

Python: `TextLoader(source, encoding="utf-8")` is like constructing a reader object in Java. Every loader has `.load()`, so `load_file` can treat them the same way, which is what an interface does in Java.

## 3. Metadata: the labels

Every page is its own Document, so every page gets its own labels. Later, search returns one piece alone. Only its own label can say where it came from.

```
  leave.pdf (3 pages)         After loading: 3 separate Documents
  +------+                    +------------------------------------------+
  |  p1  |  --------------->  | text of p1 | leave.pdf, page 0, pdf, date |
  |  p2  |  --------------->  | text of p2 | leave.pdf, page 1, pdf, date |
  |  p3  |  --------------->  | text of p3 | leave.pdf, page 2, pdf, date |
  +------+                    +------------------------------------------+
```

| Key | Example | Source |
|---|---|---|
| `source` | `documents/leave.pdf` | Set by the loader |
| `title` | `leave` | The PDF's own title if it has one, else the file name |
| `doc_type` | `pdf` | File extension |
| `date` | `2026-12-14` | File last-modified date |

Used for citations, filters ("only PDFs", "after June") and debugging.

**Bug found while testing.** The first version always set `title` to the file name, which overwrote a real PDF title ("Commitment, Solved"). Fix: only fill it when empty, with `if not document.metadata.get("title")`.

## 4. Cleaning

**The rule: remove clutter, keep structure.** Junk costs in three ways:
1. **Tokens.** Everything we embed or send to the model is billed by size.
2. **Search noise.** "Confidential" on every page makes every chunk look a little alike, which blurs search.
3. **Trust.** A header line inside an answer looks sloppy.

Headings, lists and single newlines carry meaning. Chunking (Unit 4.4) splits on that structure, so cleaning must not flatten it.

### Step 1: `clean_text(text)`, tidy whitespace (one page at a time)

- Removes invisible null characters and spaces at the end of a line.
- Turns 3 or more blank lines into one, and trims the start and end.
- Swaps ligatures for plain letters ("ﬁ" becomes "fi"), so a search for "fixing" can match. We use an explicit list, not full Unicode normalization, because that would also rewrite characters like fractions.
- Collapses runs of spaces between words to one space. Indentation at the start of a line is left alone.
- **Keeps single newlines.** They hold lists and headings together.

Python: `re.sub(pattern, replacement, text)` is find-and-replace by pattern. `r"..."` is a raw string, so `\n` reaches the regex untouched.

### Step 2: remove headers, footers and page numbers

Idea: a line that repeats on most pages of one PDF is a header or footer. Count lines, drop the frequent ones. Also drop lines that are only a page number.

```
   Page 1            Page 2            Page 3
 +--------------+  +--------------+  +--------------+
 | ACME Handbook|  | ACME Handbook|  | ACME Handbook|   <- on every page: REMOVE
 | Leave policy |  | Sick days    |  | Expenses     |   <- different: KEEP
 | 25 days...   |  | Call your... |  | Keep receipts|   <- different: KEEP
 | Confidential |  | Confidential |  | Confidential |   <- on every page: REMOVE
 | Page 1 of 3  |  | Page 2 of 3  |  | Page 3 of 3  |   <- "Page # of #": REMOVE
 +--------------+  +--------------+  +--------------+
```

Rules:
- **Per file, never across files.** A header belongs to one document.
- **PDF only.** Only PDF pages have a `page` key, so `2024` in a text file is never treated as a page number.
- **At least 3 pages.** With fewer, every line looks repeated.
- **A line must repeat on more than half the pages.**

**Fix A (bug found on real data): only look at the top and bottom 3 lines.** One test PDF put each word on its own line, so "you" appeared as a line on many pages and was deleted. "Sometimes you are not" became "Sometimes are not". Root cause: we counted lines from the whole page. Headers and footers only live at the edges. The fake-page test passed with the bug in place, so we only found it by reading real output.

**Fix B: footers with page numbers inside.** "Commitment, Solved.  3" changes on every page, so it never repeated exactly. `line_key` now swaps every number for `#` before counting, so "Solved.  3" and "Solved.  4" match.

### Step 3: wire it together

`clean_documents(documents)` runs the stages in order:
1. `remove_headers_and_footers`: needs all pages of a file at once.
2. `clean_text` on each page: tidies the gaps the first stage leaves.

Order matters. Header removal needs line structure, so whitespace tidy runs after it.

### What the real output taught us (Measured)

| Finding (old loader) | Fixed by our cleaning? | Later outcome |
|---|---|---|
| 94% of lines in the long PDF were single words | No | Fixed by switching extractor |
| About 9,500 double-space runs | No | Gone with the new extractor |
| 232 ligature characters ("ﬁxing") | No | Gone with the new extractor |
| Page 1 empty (cover image), flagged for OCR | Flag only | Needs OCR or vision |
| Headings are plain lines, so no `section` | No | Needs a layout-aware parser |
| Resume PDF letters split ("Ja v a") | No | Fixed by switching extractor |

Lesson: most cleaning rules were repairing damage from a weak PDF loader. The right fix was a better loader, not more cleaning.

## 5. Changes over time (duplicates, updates, deletes)

Without this, every run re-reads and re-embeds every file. That costs time and money, and an edited or deleted file leaves stale answers behind.

How: a fingerprint (SHA-256 hash) of each file is saved in a manifest (`data/manifest.json`, ignored by git). Next run we hash the folder again and compare.

```
   Last run (manifest)            Folder now                 Decision
   a.pdf   hash 111              a.pdf   hash 111           UNCHANGED  skip
   b.pdf   hash 222              b.pdf   hash 999           UPDATED    re-process, drop old
   c.pdf   hash 333              (missing)                  DELETED    drop from index
   (none)                        d.pdf   hash 444           NEW        process
   (none)                        e.pdf   hash 111           DUPLICATE  skip (copy of a.pdf)
   f.pdf   hash 555              g.pdf   hash 555           RENAMED    keep, no re-embedding
```

Decisions:
- **Hash the bytes, not the modified date.** A date changes when you merely copy or re-save a file.
- **Rename is its own state**, so a rename does not cost a re-embed.
- **Duplicates are skipped**, or two copies would crowd the search results.
- **Failed files are not recorded**, so the next run retries them.
- **`plan_ingest` only decides and changes nothing**, which makes it easy to test.

Measured on a temporary folder over 8 runs: first run loaded everything, an unchanged run loaded 0 pages, an edit loaded only that file, and a broken `.docx` was reported and retried.

## 6. Limits

- Headers that change on every page (chapter titles) stay.
- Real content repeated on most pages could be removed. Edge-only matching reduces the risk but does not remove it.
- A line that is only a number at a page edge is removed, even if it was real data.
- `date` is the file's modified time, not when the content was written.
- No `section` metadata. A basic extractor gives no headings.
- Change tracking decides what to remove but cannot remove from the index yet. That needs the vector database (Unit 4.6).
- File-level hashing re-processes the whole file after a one-character edit. A re-saved PDF can look changed when the text is identical.
- Collapsing double spaces would also squash aligned columns in plain-text tables.
- We judged cleaning by eye and by counts. We have not measured the effect on search quality (Part 3 of the curriculum).

## 7. How to run it

From the repo root:

```
.venv/bin/python -m scripts.run_ingestion
```

It loads everything in `data/raw/`, cleans it, and prints characters removed plus one before and after sample. For the incremental version, which loads only new and changed files:

```
.venv/bin/python -m scripts.run_ingestion --changes
```

Run it twice. The second run should report everything unchanged. Delete `data/manifest.json` to start fresh. All tests: `.venv/bin/python -m tests.ingestion`.

## 8. Interview questions and answers

**Why clean before chunking and embedding?**
Junk wastes tokens, adds noise to search and can show up in answers. Cleaning is one of the cheapest quality gains in the pipeline.

**How do you remove headers and footers?**
A frequency rule per file: lines that repeat at the top or bottom of most pages are furniture. Production systems often use layout-aware parsers that label header and footer elements, and keep rules like this as a last pass.

**What are the failure modes of that rule?**
Short documents, headers that change per page, real content that repeats, and number-only lines. Mitigations: a minimum page count, edge-only matching, a threshold, and checking samples by eye.

**Tell me about a bug you found in your own code.**
Our repeated-line rule deleted the word "you" from a PDF that put one word per line. Cause: counting lines from the whole page. Fix: only look at the first and last 3 lines. We found it by reading real output, because the fake test passed.

**Why not strip all newlines?**
Newlines mark lists and headings. Chunking uses that structure to split sensibly.

**Why per file and not across the collection?**
Furniture is specific to a document. Cross-file counting would delete legitimate shared phrases.

**What is metadata, and why store it on every page?**
Labels such as title, source, type and date. They power citations, filters and debugging. After chunking, a passage is searched alone, so each one must carry its own labels.

**What would you add in production?**
Section heading, author, version, access permissions (Unit 4.24), and a content hash to detect duplicates and updates.

**Is the file's last-modified time a good date?**
Only a rough one. A date from the document itself or from the ingestion system is better.

**How do you handle documents that change over time?**
Hash each file and keep the hashes in a manifest. On re-ingest, compare: skip unchanged files, re-process changed ones, remove deleted ones from the index, skip copies, and treat a rename as a rename so nothing is re-embedded. Retry files that failed. We built this with a JSON manifest. Removing from the index waits for the vector database in Unit 4.6.

**Why hash the content and not use the modified date?**
Dates change when a file is merely copied or re-saved, and can stay the same after an edit made by a tool that preserves them. A content hash changes exactly when the bytes change.

**What are the weaknesses of file-level hashing?**
A tiny edit re-processes the whole file, and a re-saved PDF can look changed when the text is identical. Chunk-level hashing fixes the first. Comparing extracted text instead of bytes fixes the second.

**How would this work with many users uploading at once?**
Move the manifest from a JSON file to a database table with a unique constraint on the content hash, 
so two uploads cannot overwrite each other or both ingest the same file.

**How do you know the cleaning helped?**
Right now by eye and counts on sample pages. Properly, by measuring retrieval and answer quality with and without cleaning on a test set. We have not done that yet, so we cannot claim a measured gain.

**What did cleaning teach you about the real problem?**
Most of our cleaning rules were repairing damage from a weak PDF loader. After switching extractors (Unit 4.3), the characters our cleaning removed dropped from 25,084 to 2,365. Find which stage is at fault before adding fixes.

**Which loader would you pick for a PDF, and why?**
`pdftotext` first, because it read our test PDF as clean sentences. `pypdf` as a fallback, because it installs anywhere. Neither does OCR or tables, so scans and layout-heavy files need a different tool.

**How do you detect a scanned PDF page?**
Count non-space characters. Under 30 is a warning to review for OCR. It is a signal, not proof, since a cover page with only a logo looks the same.
