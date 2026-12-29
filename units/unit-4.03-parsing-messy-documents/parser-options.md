# Unit 4.3 reference: parser options, before and after

Companion to `notes.md`. Use it to pick a parser by document condition, cost, time and upkeep.

Labels used below:
- **Measured**: we ran it on our files.
- **Illustrative**: a realistic example, written by hand. We have **not** run it. Treat the code as a starting point and check the library docs before using it.

---

## 1. Pick by what the document looks like

| The document | Use | Why |
|---|---|---|
| Normal digital PDF, mostly running text | `pdftotext` or PyMuPDF | Fast, free, good enough |
| Tables you need as rows and columns | Layout-aware parser (Docling, Unstructured) | Keeps the grid and the headers |
| Two or more columns | Layout-aware parser | Reads column A, then column B |
| Scanned pages (a picture, no text) | OCR (Tesseract) | Turns the picture into text |
| Handwriting, forms, charts, bad scans | Vision model | Understands the page as a human would |
| Lots of documents, small budget | Tiered: cheap first, upgrade only bad pages | Most pages never need the expensive tool |

```
  Is there selectable text on the page?
     |-- yes --> Is it a plain layout?
     |             |-- yes --> pdftotext / PyMuPDF
     |             |-- no (tables, columns) --> layout-aware parser
     |
     |-- no (scan) --> OCR
                         |-- readable? --> done
                         |-- poor / handwriting / chart --> vision model
```

## 2. Cost, time and upkeep at a glance

These are general expectations, not our measurements. Check current prices and version notes before committing.

| Option | Money | Speed | Setup | Upkeep | Main risk |
|---|---|---|---|---|---|
| `pypdf` | Free | Very fast | `pip` only | Low | Scrambled text on some layouts (we measured it) |
| `pdftotext` (poppler) | Free | Very fast | System tool | Low, but must be in the server image | Flat text, no tables |
| PyMuPDF | Free or paid licence | Very fast | `pip` only | Low | Licence (AGPL or commercial): check before shipping |
| Docling / Unstructured | Free licence, pays in compute | Slower, may want a GPU | Heavy: model downloads | Medium: big dependencies, version changes | Slow ingest, bigger images |
| Tesseract OCR | Free | Slow per page | System tool plus language packs | Medium: image quality and settings matter | Typos on poor scans |
| Vision model | Per page, usually the highest | Slowest | API key | Medium: model versions and prompts change | Can invent text, needs checking |
| Hosted parsers | Per page | Depends on vendor | Account | Low code, vendor lock-in | Data leaves your network |

Rule of thumb: the further down the table, the more it costs per page, so use it only on pages that need it.

---

## 3. The options, with before and after

### A. Basic extractor: `pypdf` (our old loader)

**Before and after (Measured).** Same page of our 87-page test PDF.

```
pypdf:
'Of  course,  an  entire  industry  is  built  on  the  promise  of  ﬁxing  this.  Conventional  \nself-help\n \ntakes\n \npeople\n \nwho\n \nfeel\n ...'

pdftotext:
'Of course, an entire industry is built on the promise of fixing this. Conventional\nself-help takes people who feel trapped, people with no agency, no options, no\n...'
```

Measured over the whole file: 94% one-word lines with `pypdf`, 13% with `pdftotext`.

```python
from pypdf import PdfReader
pages = [page.extract_text() or "" for page in PdfReader("file.pdf").pages]
```

- **Best for:** simple PDFs, quick scripts.
- **Avoid when:** you see one-word lines, split words or ligatures. Test it on your own files first.
- **Cost:** none. **Time:** very fast. **Upkeep:** low.

### B. Better text extractors: `pdftotext` and PyMuPDF

Our current choice. `pdftotext` is Measured. PyMuPDF is Illustrative.

```python
# What we run in pdf_extract.py (simplified)
import subprocess
out = subprocess.run(["pdftotext", "file.pdf", "-"], capture_output=True, text=True).stdout
pages = out.split("\f")          # a form-feed character ends every page

# PyMuPDF alternative (Illustrative)
import fitz                      # pip install pymupdf
pages = [page.get_text() for page in fitz.open("file.pdf")]
```

- **Best for:** the default tier for digital PDFs.
- **Avoid when:** the content is tables, columns or scans. Both return flat text.
- **Cost:** free. PyMuPDF is dual-licensed, so confirm the licence for commercial use.
- **Upkeep:** `pdftotext` is a system program. The server image or Docker file must install poppler, or the app falls back to `pypdf` (our code does this and prints a warning).

### C. Layout-aware parsers: Docling, Unstructured

Illustrative. Neither is installed in this project.

**Before and after, a table (Illustrative).**

```
Basic extractor (flat):
Quarter Revenue Cost Q1 100 60 Q2 120 70

Layout-aware (Markdown):
| Quarter | Revenue | Cost |
|---------|---------|------|
| Q1      | 100     | 60   |
| Q2      | 120     | 70   |

Better for search (each row keeps its headers):
Quarter: Q2 | Revenue: 120 | Cost: 70
```

**Before and after, two columns (Illustrative).**

```
Basic (reads straight across):
"Leave policy  Expense policy You get 25 days  Keep receipts for 90 days"

Layout-aware (column A, then column B):
"Leave policy. You get 25 days."
"Expense policy. Keep receipts for 90 days."
```

```python
# Docling (Illustrative; check the current docs)
from docling.document_converter import DocumentConverter
result = DocumentConverter().convert("report.pdf")
markdown = result.document.export_to_markdown()

# Unstructured (Illustrative; the "hi_res" strategy has extra system requirements)
from unstructured.partition.pdf import partition_pdf
elements = partition_pdf(filename="report.pdf", strategy="hi_res")
for element in elements:
    print(element.category, element.text[:60])   # e.g. Title, Table, NarrativeText
```

- **Best for:** finance reports, invoices, research papers, manuals with tables.
- **Avoid when:** the PDF is plain text. You pay compute for nothing.
- **Cost:** free licence, but slower and needs more memory, possibly a GPU.
- **Upkeep:** large dependencies and model downloads, so the container grows. Pin versions, because output format can change between releases.
- **Bonus:** headings come back labeled, which gives us the `section` metadata we are missing.

### D. OCR: Tesseract

Illustrative. Not installed in this project.

**Before and after (Illustrative).**

```
Scanned page, basic extractor:   ''      (empty, flagged needs_ocr_review)
After OCR:                       'Leave policy\nYou get 25 days.'
Poor scan, OCR may say:          'Ieave po1icy\nYou get 25 days.'   (l/I and 1/l mix-ups)
```

```python
# 1) Turn the page into an image with poppler (already installed here):
#    pdftoppm -r 300 -png -f 1 -l 1 scan.pdf page
#    This writes page-1.png (the number is zero-padded for long PDFs).
# 2) Read the image:
import pytesseract
from PIL import Image
text = pytesseract.image_to_string(Image.open("page-1.png"))
```

- **Best for:** clean scans of printed text.
- **Avoid when:** handwriting, low-resolution photos, complex layouts. Accuracy drops fast.
- **Cost:** free. **Time:** slow per page, so run it only on flagged pages.
- **Upkeep:** needs the Tesseract program and language packs (Hindi or mixed Hindi-English needs the right pack). Image quality and resolution matter more than code.

### E. Vision model

Illustrative. Needs an API key. We have not run it or priced it.

**Before and after (Illustrative).**

```
Invoice scan, basic extractor:  ''
Vision model, asked for Markdown:
| Item      | Qty | Price |
|-----------|-----|-------|
| Widget A  | 2   | 40.00 |
Total: 80.00
```

```python
# Anthropic SDK (Illustrative; confirm the model name and prices in the current docs)
import base64, anthropic
client = anthropic.Anthropic()
image = base64.standard_b64encode(open("page-1.png", "rb").read()).decode()
reply = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=2000,
    messages=[{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image}},
        {"type": "text", "text": "Transcribe this page as Markdown. Keep tables as Markdown tables. "
                                 "Do not add any text that is not on the page."},
    ]}],
)
text = reply.content[0].text
```

- **Best for:** forms, handwriting, charts, tables in scans, pages OCR got wrong.
- **Avoid when:** the PDF already has clean text, or you have thousands of pages and a tight budget.
- **Cost:** charged per page (image tokens plus output). Usually the highest per page.
- **Time:** slowest, and it depends on the API.
- **Upkeep:** prompts and model versions change over time, so keep a few "golden pages" and re-check output after any change. It can invent or drop text, so spot-check numbers against the original.
- **Privacy:** the page image goes to the provider. Check your data rules first.

### F. Hosted parsers (LlamaParse, Azure Document Intelligence, Google Document AI, Unstructured API)

Not tested. A paid service does the parsing for you.

- **Best for:** a team with no time to run parsers, mixed and messy documents at volume.
- **Avoid when:** documents cannot leave your network, or volume makes per-page fees large.
- **Cost:** per page. **Upkeep:** low code, but vendor lock-in and a dependency on their uptime and pricing.

---

## 4. A cheap, safe rollout

```
 1. Parse everything with pdftotext.            (free, fast)
 2. Flag bad pages automatically:
      empty text            -> OCR
      one-word lines > 30%  -> try another extractor
      table or column pages -> layout-aware parser
 3. Vision model only for pages OCR could not read.
 4. Record which tool read each page (our `extractor` metadata key).
 5. Keep 5 to 10 "golden pages" and compare output after any tool or version change.
```

## 5. Upkeep checklist

- Put system tools (poppler, Tesseract) in the Docker image, and fail loudly if they are missing in production.
- Pin parser versions. A parser upgrade can change text and break search.
- Re-run the golden pages after changes (this is what Unit 4.21 regression tests automate).
- Set a per-run page budget for OCR and vision so a big upload cannot create a surprise bill.
- Hash files and parse once (see the change-tracking plan in `tasks/todo.md`), so unchanged files are never re-parsed.
- Check licences: PyMuPDF (AGPL or commercial) and any hosted service terms.

## 6. When we come back to build it

The failure-lab plan, with the optional OCR, Docling and vision steps, is in `tasks/todo.md` and is parked. Decisions still open: install Tesseract, which test files to use (synthetic or real), and whether to include Docling and a vision call.
