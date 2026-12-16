# Unit 4.2: Loading and cleaning documents

Curriculum: Module 4, Part 1, Days 26-27. Code: `building-rag/chatbot_rag.py`. Plan: `tasks/todo.md`. Next unit: `units/unit-4.03-parsing-messy-documents/notes.md` (parser comparison, extractor swap).

Status key used below: **Measured** = we ran it on our files. **General knowledge** = standard practice, not yet tested by us.

---

## 1. The idea in one minute (ELI5)

Think of a photocopier. You feed in a stack of papers and get copies. The copies come out with smudges, a page header on every sheet and page numbers at the bottom.

- **Loading** is running the photocopier: getting the text out of each file.
- **Cleaning** is wiping the smudges and removing the repeated headers and page numbers, without erasing the real writing.
- **Metadata** is the label on each copy: which file it came from, its type and its date.

Why labels matter: when the chatbot answers, it can say "from leave-policy.pdf, page 3", and users can check it.

## 2. Why this matters for a RAG app

Junk text costs money and quality in three ways:
1. **Tokens.** Everything we embed or send to the model is billed by size. Junk is paid for.
2. **Search noise.** "Confidential" on every page makes every chunk look a little alike, which blurs search.
3. **Trust.** A header line inside an answer looks sloppy, and a missing source label makes the answer unverifiable.

The cleaning rule: **remove clutter, keep structure.** Headings, lists and single newlines carry meaning. Chunking (Unit 4.4) splits on that structure later.

## 3. What the unit covers

| Curriculum bullet | What we did | Status |
|---|---|---|
| Getting text out of PDF, Word, text, Markdown | `load_documents` loads TXT, MD, PDF, DOCX from a folder | Done |
| Recognize scanned pages that need OCR | `needs_ocr_review` flag when a PDF page has under 30 non-space characters | Done (flag only) |
| Clean without losing structure | `clean_text`, header and footer removal | Done |
| Keep the details (title, source, section, date) | `add_metadata` adds title, type, date. `source` comes from the loader. | Done except `section` |
| Changes over time (duplicates, updates, deletes) | Not built. Plan: content hashing. | Not done |

## 4. The steps, explained

### Step 1: `clean_text(text)`: tidy whitespace

Works on one page at a time.
- Removes invisible null characters.
- Removes spaces at the end of a line.
- Turns 3 or more blank lines into one.
- Trims the start and end.

It deliberately keeps single newlines. They hold lists and headings together.

Python: `re.sub(pattern, replacement, text)` is find-and-replace by pattern. `r"..."` is a raw string, so `\n` reaches the regex untouched. `[ \t]+` means one or more spaces or tabs, and `\n{3,}` means three or more newlines.

### Step 2: remove headers, footers and page numbers

Idea: a line that repeats on most pages of one PDF is a header or footer. Count lines, drop the frequent ones. Also drop lines that are only a page number.

Four small functions:
1. `PAGE_NUMBER`: a pattern for lines like `3`, `Page 3`, `Page 3 of 10`.
2. `find_repeated_lines`: counts how many pages each line appears on and returns lines on more than half the pages. With fewer than 3 pages it returns nothing, since one page makes every line look repeated.
3. `remove_lines`: rebuilds one page without those lines.
4. `remove_headers_and_footers`: groups pages by file and runs 2 and 3 per file. It only touches PDFs, so a line like `2024` in a text file is safe.

Python: `set` (unique items), `Counter` (a dict that counts), `setdefault(key, []).append(x)` (get the list for a key, create it if missing), `continue` (skip to the next loop pass), `split("\n")` and `"\n".join(lines)` (text to lines and back).

### Step 2, fix A: only look at the top and bottom of a page

**Bug found on real data.** One test PDF put each word on its own line, so a word like "you" appeared as a line on many pages. The first version treated it as a header and deleted it: "Sometimes you are not" became "Sometimes are not". That is silent data loss.

Root cause: we counted lines from the whole page. Headers and footers only live at the edges.

Fix: `edge_line_positions` returns the first 3 and last 3 non-empty line positions (`EDGE_LINES = 3`). We only count and remove lines at those positions, and page-number removal is limited to the edges too. Python: `enumerate(lines)` gives `(position, line)` pairs.

Lesson: read real output. The fake-page test passed with the bug in place.

### Step 2, fix B: footers with page numbers inside

"Commitment, Solved.  3" changes on every page, so it never repeated exactly. `line_key(line)` now swaps every number for `#` before counting and matching, so "Solved.  3" and "Solved.  4" match. `re.sub(r"\d+", "#", text)` does the swap.

### Step 3: `add_metadata`: attach labels

Every LangChain `Document` has `page_content` (the text) and `metadata` (a dict of labels).

| Key | Example | Source |
|---|---|---|
| `source` | `documents/leave.pdf` | Set by the loader, left alone |
| `title` | `leave` | The PDF's own title if it has one, else the file name |
| `doc_type` | `pdf` | File extension |
| `date` | `2026-12-14` | File last-modified date |

Used later for citations, filters ("only PDFs", "after June", Unit 4.6) and debugging.

**Bug found while testing.** The first version always set `title` to the file name, which overwrote a real PDF title ("Commitment, Solved"). Fix: only fill it when empty, with `if not document.metadata.get("title")`.

Python: `.get("key")` reads a dict key safely, `Path.stem` and `.suffix` split a file name, `datetime.fromtimestamp(...)` turns a number into a date, `.lstrip(".")` removes a leading dot.

### Step 4: wire it together

`clean_documents(documents)` runs two stages in order:
1. `remove_headers_and_footers`: needs all pages of a file at once.
2. `clean_text` on each page: tidies the gaps the first stage leaves.

`main()` saves the text before cleaning, runs the cleaning and prints how many characters were removed plus a before and after of the page that changed most.

### Step 5: read the real output

We ran everything on `documents/` and read the result. The findings below were gathered **before** the extractor swap (see Unit 4.3), so many rows no longer apply to PDFs.

| Finding (old loader) | Fixed by our cleaning? | Later outcome |
|---|---|---|
| 94% of lines in the long PDF were single words | No | Fixed by switching extractor (4.3) |
| About 9,500 double-space runs | No | Gone with the new extractor |
| 232 ligature characters ("ﬁxing") | No | Gone with the new extractor |
| Page 1 empty (cover image), flagged for OCR | Flag only | Needs OCR or vision |
| Headings are plain lines, so no `section` | No | Needs a layout-aware parser |
| Resume PDF letters split ("Ja v a") | No | Fixed by switching extractor |
| Real tables | None in our files | Untested |

## 5. Business use cases

| Business | Documents | What cleaning and metadata give them |
|---|---|---|
| HR and policy assistant | Handbooks, policy PDFs | Removing "Company Confidential" and page numbers from every chunk. Citations to "policy X, page N". |
| Customer support | Help articles, manuals | `doc_type` and `date` filters, so the bot prefers the current manual over an old one |
| Legal and compliance | Contracts, regulations | Reliable source and page citations so a lawyer can verify |
| Internal knowledge base | Mixed TXT, MD, DOCX, PDF | One loader that handles all formats with the same labels |
| Sales enablement | Decks and one-pagers | Title and date metadata to avoid quoting an outdated price sheet |

In all of them the value is the same: cheaper ingestion, cleaner search, and answers people can trace back to a file.

## 6. How the code is organised

| Function (in `chatbot_rag.py`) | Role |
|---|---|
| `load_documents(folder)` | Walks a folder, picks a loader per extension, adds metadata and the OCR flag |
| `add_metadata(document, file_path)` | Adds `title`, `doc_type`, `date` |
| `clean_text(text)` | Whitespace tidy for one page |
| `line_key`, `edge_line_positions` | Helpers: normalise numbers, find the top and bottom lines |
| `find_repeated_lines`, `remove_lines` | Detect and remove repeated header and footer lines |
| `remove_headers_and_footers(documents)` | Group pages by file, run detection and removal |
| `clean_documents(documents)` | Run both cleaning stages in order |
| `main()` | Load, clean, print a summary and one before and after sample |

Design choices and their reasons:
- **Cleaning lives in small functions**, so each can be tested and replaced on its own.
- **Per file, never across files.** A header belongs to one document. Counting across files would delete normal shared phrases.
- **PDF only for header removal.** Only PDF pages have a `page` key, which stops `2024` in a text file being treated as a page number.
- **Order matters.** Header removal needs line structure and all pages of a file. Whitespace tidy runs after to clean the gaps.

## 7. Limits and what is not done

- Headers that change on every page (chapter titles) stay.
- Real content repeated on most pages could be removed. Edge-only matching reduces the risk but does not remove it.
- A line that is only a number at a page edge is removed, even if it was real data.
- `date` is the file's modified time, not when the content was written. Copying a file can change it.
- A stray number line (`10`) still survives at the bottom of one page. We have not checked what it is.
- No `section` metadata. Needs headings, which a basic extractor does not give.
- **No change tracking.** Duplicates, updated versions and deleted files are not handled yet. Plan: hash each file or chunk and compare on re-ingest.
- Ligature and double-space normalization is not in code. It only matters for the `pypdf` fallback path now.
- `sample-doc.docx` is a 0-byte file and fails to load.
- Everything here was judged by eye and by counts. We have not measured the effect on search quality (Part 3 of the curriculum).

## 8. How to run it

From `building-rag/`:

```
../.venv/bin/python chatbot_rag.py
```

It loads everything in `documents/`, cleans it, prints characters removed and one before and after sample. To experiment with the pieces on small made-up text, use `units/unit-4.02-loading-cleaning/scratch/rough_work.py`.

## 9. Interview questions and answers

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
Hash each file. On re-ingest, skip unchanged files, re-process changed ones and remove deleted ones from the index. We have not built this yet.

**How do you know the cleaning helped?**
Right now by eye and counts on sample pages. Properly, by measuring retrieval and answer quality with and without cleaning on a test set. We have not done that yet, so we cannot claim a measured gain.

**What did cleaning teach you about the real problem?**
Most of our cleaning rules were repairing damage from a weak PDF loader. After switching extractors (Unit 4.3), the characters our cleaning removed dropped from 25,084 to 2,365. Find which stage is at fault before adding fixes.

## 10. Open questions for when we build the chatbot

- How will users upload and update files, and who can delete them?
- Which metadata do users filter on most (type, date, team)?
- Do we need content hashing before the first real ingest?
- How do we tell users that a page was skipped or could not be read?
