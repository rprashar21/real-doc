# Unit 4.3: Parsing messy documents

Curriculum: Module 4, Part 1, Day 28.
Code: `app/ingestion/pdf_extract.py`, `try_helpers.py`, `loader_compare.py`. Extra reference: `parser-options.md` (cost and upkeep per tool).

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

**This unit:** getting clean text out of messy files. That text is the raw material retrieval searches.

---

## 1. The problem

Your company has 10,000 PDFs: policies, invoices, annual reports, old scans. You load them and ask "What was Q2 revenue?". The bot answers "70". That is the Q2 **cost**. The parser flattened the table, so nobody knew which number belonged to which column.

**By the end you will:** know why basic loaders fail, pick a parser per document type, handle tables and scans, and use the cheap tool first and the expensive one only when needed.

## 2. Intuition

A PDF is not a document. It is a list of drawing instructions: "draw this word at this spot". It has no idea what a sentence, a column or a table is. A **parser** looks at the drawing and rebuilds the text a human would read.

```
   PDF page                        What a PDF really stores
  +-----------------+             +------------------------------+
  | Revenue   120   |   ------>   | draw "Revenue" at (50, 700)  |
  | Cost       70   |             | draw "120"     at (200, 700) |
  +-----------------+             | draw "Cost"    at (50, 680)  |
                                  | draw "70"      at (200, 680) |
                                  +------------------------------+
                                             |
              +------------------------------+--------------------+
              v                                                   v
     Basic parser                                       Layout-aware parser
     "Revenue 120 Cost 70"                              Revenue | 120
     (a flat stream of words)                           Cost    |  70
```

Everything after parsing (chunking, embeddings, search, the answer) is built from this text. Nothing later can recover what was lost here. **Garbage in, confident garbage out.**

## 3. Why basic loaders fail

| Page content | What the basic loader does | What the chatbot does wrong |
|---|---|---|
| Words with odd spacing | Splits them ("Spr ing Boot") | Search for "Spring Boot" finds nothing |
| Ligatures | Keeps "ﬁ" as one character | Search for "fixing" misses |
| Two columns | Reads straight across both | Sentences from two columns merge into nonsense |
| Tables | Flattens to one line | "120" has no column, so it has no meaning |
| Headers and footers | Repeats them on every page | Noise in every chunk (Unit 4.2) |
| Scanned page | Returns empty text | The document looks ingested but is invisible to search |

## 4. The tools, from cheap to expensive

| Tier | Tool examples | Good at | Weak at | Cost |
|---|---|---|---|---|
| Basic text extractors | `pypdf`, `pdftotext`, PyMuPDF, pdfminer | Clean digital PDFs, simple layouts | Tables, columns, scans | CPU only, near free, very fast |
| Layout-aware parsers | Docling, Unstructured (open source), Marker | Tables, columns, headings, reading order | Scans (unless they run OCR), slower | Free licence, more compute |
| OCR | Tesseract (free), cloud OCR services | Scanned pages | Layout understanding on its own | Free locally, or per page in the cloud |
| Vision model | Multimodal LLMs, hosted parsers like LlamaParse | The worst pages: scans, forms, charts, handwriting | Slowest, can misread, can invent text | Per page, the most expensive |

Hosted options (LlamaParse, Azure Document Intelligence, Google Document AI) charge per page. We have not priced them, so check current prices.

**Pick by what the page looks like:**

```
  Is there selectable text on the page?
     |-- yes --> Plain layout?
     |             |-- yes --> pdftotext / PyMuPDF
     |             |-- no (tables, columns) --> layout-aware parser (Docling)
     |
     |-- no (scan) --> OCR (Tesseract)
                         |-- readable? --> done
                         |-- poor / handwriting / chart --> vision model
```

## 5. The tools in code

**Basic extractor (Ran).** This is what `pdf_extract.py` does. `pdftotext` first, `pypdf` as the backup.

```python
import subprocess
out = subprocess.run(["pdftotext", "file.pdf", "-"], capture_output=True, text=True).stdout
pages = out.split("\f")          # a form-feed character ends every page
```

**Layout-aware parser (Illustrative).** Returns tables as Markdown and labels headings.

```python
from docling.document_converter import DocumentConverter
markdown = DocumentConverter().convert("report.pdf").document.export_to_markdown()
```

**OCR (Illustrative).** For scans. Render the page to an image, then read it.

```python
# pdftoppm -r 300 -png -f 1 -l 1 scan.pdf page      (poppler, writes page-1.png)
import pytesseract
from PIL import Image
text = pytesseract.image_to_string(Image.open("page-1.png"))
```

**Vision model (Illustrative).** For the worst pages. Confirm the model name in the current docs.

```python
import base64, anthropic
client = anthropic.Anthropic()
image = base64.standard_b64encode(open("page-1.png", "rb").read()).decode()
reply = client.messages.create(
    model="claude-sonnet-5-6", max_tokens=2000,
    messages=[{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image}},
        {"type": "text", "text": "Transcribe this page as Markdown. Keep tables as Markdown tables. "
                                 "Do not add any text that is not on the page."},
    ]}],
)
text = reply.content[0].text
```

## 6. Tables: extract as tables, keep headers with every row

Flattened and split into chunks, one chunk might be just `Q2 120 70`. Nobody, including the model, knows what 120 means. The fix is a layout-aware parser that returns the table, then one line per row with the headers repeated.

```
  Flat text:    Quarter Revenue Cost Q1 100 60 Q2 120 70       (headers far from values)

  Per row:      Quarter: Q2 | Revenue: 120 | Cost: 70          (each row stands alone)
```

**Ran** (`try_helpers.py`):

```python
def markdown_table_to_rows(markdown_table):
    lines = [line.strip() for line in markdown_table.strip().splitlines() if line.strip()]
    headers = [cell.strip() for cell in lines[0].strip("|").split("|")]
    rows = []
    for line in lines[2:]:                     # lines[1] is the |---|---| separator
        cells = line.strip("|").split("|")
        parts = [f"{h}: {c.strip()}" for h, c in zip(headers, cells)]
        rows.append(" | ".join(parts))
    return rows
```

```
Quarter: Q1 | Revenue: 100 | Cost: 60
Quarter: Q2 | Revenue: 120 | Cost: 70
```

(The file itself uses plain loops. The list form above is shorter for the page.) Unit 4.10 later adds a plain-language description of each table so search can find it.

## 7. Multi-column pages and scans

**Two columns.** A basic parser reads straight across and mixes the columns. A layout-aware parser detects the column regions and reads column A fully, then column B.

```
  Basic (across):     "Leave policy  Expense policy You get 25 days  Keep receipts for 90 days"
  Layout-aware:       "Leave policy. You get 25 days."
                      "Expense policy. Keep receipts for 90 days."
```

`pdftotext -layout` keeps spacing but does not understand columns, so it is not a real fix.

**Scans.** A scan is a picture, so there is no text to extract. We spot it with the `needs_ocr_review` flag from Unit 4.2 (under 30 non-space characters). It is a warning, not proof, since a page that is just a photo also triggers it. Then use OCR, or a vision model for handwriting, forms and charts. Run these only on flagged pages.

## 8. How production RAG apps do it: tier, check, escalate

Do not run the expensive tool on everything. Most pages are fine on the cheap tier.

```
  Every PDF
      |
      v
  pdftotext (free, fast)  --->  check_page(text)
                                    |
              no problems ----------+--> done (most pages end here)
              one_word_lines -------+--> try another extractor
              table / column page --+--> layout-aware parser (Docling)
              empty_or_scan --------+--> OCR --> still bad --> vision model (per page cost)
                                    |
                      record which tool read each page ("extractor" in metadata)
```

**The check (Ran, `try_helpers.py`):**

```python
def check_page(text):
    problems = []
    if len("".join(text.split())) < 30:
        problems.append("empty_or_scan")
    lines = [line for line in text.splitlines() if line.strip()]
    if lines:
        one_word = sum(1 for line in lines if len(line.split()) == 1)
        if one_word / len(lines) > 0.30:        # the pattern pypdf gave on our long PDF
            problems.append("one_word_lines")
    return problems
```

```
check_page("")                                   -> ['empty_or_scan']
check_page("Of\ncourse\nan\nentire\nindustry...") -> ['one_word_lines']
check_page("Of course, an entire industry ...")  -> []
```

**The router (Illustrative).** `parse_with_docling`, `run_ocr` and `ask_vision_model` stand for the tools in section 5.

```python
def parse_page(pdf_path, page_number, cheap_text):
    problems = check_page(cheap_text)
    if not problems:
        return cheap_text, "pdftotext"                  # most pages stop here
    if "empty_or_scan" in problems:
        text = run_ocr(pdf_path, page_number)
        if check_page(text):                            # OCR still bad
            return ask_vision_model(pdf_path, page_number), "vision"
        return text, "ocr"
    return parse_with_docling(pdf_path, page_number), "docling"
```

### Use cases: which tier and why

| Business | Document | Main problem | Approach |
|---|---|---|---|
| HR and policy bot | Handbooks, policy PDFs | Repeated headers and footers | `pdftotext` plus Unit 4.2 cleaning |
| Finance and audit assistant | Annual reports, statements | Tables across pages | Layout-aware parser, rows with headers |
| Accounts payable | Invoices, receipts | Tables, forms, scans | OCR, then a vision model that returns fields |
| Legal | Contracts, old filings | Columns, scans, clause numbers | Layout-aware, OCR for old scans |
| Research knowledge base | Academic papers | Two columns, formulas | Layout-aware parser |
| Insurance claims | Forms, handwritten notes | Handwriting | Vision model on those pages only |

**Invoice example (Illustrative).** Production apps often ask the vision model for fields, not prose, so the result goes straight into a database and a human can spot-check it.

```python
prompt = ("Read this invoice. Return JSON only: "
          '{"vendor": str, "invoice_number": str, "date": "YYYY-MM-DD", '
          '"lines": [{"item": str, "qty": int, "price": float}], "total": float}. '
          "Use null for anything you cannot read. Do not guess.")
# send page image + prompt as in section 5, then:
# import json; invoice = json.loads(reply.content[0].text)
# sanity check: sum(line["qty"] * line["price"]) should equal invoice["total"]
```

The total check is cheap and catches the vision model misreading or inventing a number.

## 9. Check the result and control cost

- **Compare, do not trust.** Read the extracted text next to the original on a few sample pages, per document type. Do not trust a parser because it is popular.
- **Golden pages.** Keep 5 to 10 representative pages. Re-compare after any tool or version change.
- **Parse once.** Hash files and skip unchanged ones (Unit 4.2), so you never pay twice for the same page.
- **Budget.** Set a page limit for OCR and vision per run, so a big upload cannot create a surprise bill.
- **Record the tool.** Our `extractor` metadata key shows which tool read each page, which helps when an answer looks wrong.

## 10. What we measured (Ran)

87-page test PDF and a one-page resume, using `loader_compare.py`.

| | `pypdf` (old loader) | `pdftotext` | `pdftotext -layout` |
|---|---|---|---|
| Lines that are one word | 94% | 13% | 7% |
| Double-space runs | 9,731 | 0 | 179 |
| Ligature characters | 232 | 0 | 0 |

```
  Share of lines that hold a single word (lower is better)
  pypdf (old)          94%  ###################################
  pdftotext            13%  #####
  pdftotext -layout     7%  ###
```

- Resume PDF: `pypdf` gave "Ja v a" and "Spr ing Boot". `pdftotext` gave "Java" and "Spring Boot".
- Our Unit 4.2 cleaning code had to remove 25,084 characters before the swap and 2,365 after. Most of our cleaning rules were repairing the old loader's damage.
- **Lesson:** find which stage is at fault before adding fixes.

## 11. Not tested yet

The curriculum's try-it (one table, one multi-column page, three parsers) is still open.

- **Tables and multi-column pages.** Neither of our PDFs has one.
- **A layout-aware parser.** Docling and Unstructured are not installed. `pdftotext` is a plain extractor.
- **A vision model and OCR.** Not run on any page. Page 1 of the long PDF is a cover image, and we did not OCR it.

The Illustrative code above has not been run here.

## 12. Run it yourself

From the repo root:

```
.venv/bin/python units/unit-4.03-parsing-messy-documents/try_helpers.py
.venv/bin/python units/unit-4.03-parsing-messy-documents/loader_compare.py path/to/your-file.pdf
```

Read the page sample for each loader, not only the numbers. For a table page, check whether each row keeps its header. For a two-column page, check that column A finishes before column B starts.

## 13. Check yourself

**Design questions**
1. A bank uploads 5,000 scanned loan forms and 200,000 digital statements. Which tier does each get, and why?
2. Your vision-model bill doubled after a user uploaded a 2,000-page PDF. What controls would have prevented it?
3. Search for "Spring Boot" returns nothing, but the PDF clearly contains it. Where do you look first?

**Coding task:** extend `check_page` to flag a page that has the text `Table` but no `|` characters. Add one test.

**30-second answer:** "A PDF stores positioned text, not sentences or tables, so basic parsers scramble tables and columns, and scans come out empty. I start with a cheap extractor, check each page automatically, and escalate only failing pages to a layout-aware parser, OCR or a vision model. I keep table headers with every row, spot-check output on golden pages, and cap the per-run page budget."

## 14. Interview questions and answers

**Why can't you just read text out of a PDF?**
A PDF stores positioned text fragments, not sentences, columns or tables. A parser rebuilds the reading order from positions, and basic parsers guess it.

**What goes wrong with tables in RAG?**
Flattening loses the grid. After chunking, a row can lose its column headers, so a number has no meaning. Extract tables as tables and keep headers with every row.

**How do you pick a parser?**
By document type and by evidence. Start with the cheap extractor, check samples, and escalate only the documents or pages that fail.

**When would you use a vision model for parsing?**
For pages the cheaper tools cannot read: scans, forms, handwriting, charts. It is slower, costs per page, and can misread or invent text, so it needs checking.

**How do you detect a scanned page?**
Very little extractable text. Our rule: under 30 non-space characters flags `needs_ocr_review`. It is a warning, since a photo page looks the same.

**Tell me about a time the problem was not where you thought.**
We wrote cleanup rules for broken text. Measuring showed the loader was the cause: 94% of lines were single words. Swapping the extractor cut what cleaning removed from 25,084 characters to 2,365. We had been treating symptoms.

**How do you control cost at scale?**
Tiered parsing, parse once and store the result, hash files so unchanged documents are skipped, and a page budget on OCR and vision.

**What are the risks of your current setup?**
`pdftotext` is a system dependency, so the deployment image must install poppler. The fallback gives worse text without failing loudly. Tables, columns and scans are untested. PyMuPDF is dual-licensed (AGPL or paid), so check the licence before a commercial product.

**How would you prove a parser change helped?**
By eye and counts on sample pages first, as we did. Properly, by measuring Recall@k and answer quality on a test set before and after (Part 3 of the curriculum).
