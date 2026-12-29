"""STEP 2: load. Read a file into text, plus labels (metadata) saying where it came from.

Every loader returns a list of "docs". A doc is a plain dict:
    {"text": "...", "meta": {"doc_key": "policy.md", "doc_type": "md", "page": 3}}
A PDF gives one doc per page. Markdown, txt and docx give one doc per file.
"""

from pathlib import Path


def load_file(path):
    path = Path(path)
    kind = path.suffix.lower().lstrip(".")  # "Policy.PDF" -> "pdf"
    meta = {"doc_key": path.name, "doc_type": kind}

    if kind in ("md", "txt"):
        return [{"text": path.read_text(encoding="utf-8"), "meta": meta}]

    if kind == "pdf":
        from pypdf import PdfReader  # imported here so other types do not need it

        pages = PdfReader(str(path)).pages
        docs = []
        # enumerate(..., start=1) gives (1, page1), (2, page2) ... like a Java loop with a counter.
        for page_number, page in enumerate(pages, start=1):
            page_text = page.extract_text()
            if page_text is None:
                page_text = ""  # a scanned page has no text layer
            page_meta = dict(meta)          # copy, so pages do not share one dict
            page_meta["page"] = page_number
            docs.append({"text": page_text, "meta": page_meta})
        return docs

    if kind == "docx":
        import docx2txt

        return [{"text": docx2txt.process(str(path)), "meta": meta}]

    raise ValueError(f"unsupported file type: {path.name}")


# Load several files. A file that fails is reported and skipped, so one bad file
# does not stop the rest.
def load_files(folder, names):
    docs, failed = [], []
    for name in names:
        try:
            docs += load_file(Path(folder) / name)
        except Exception as error:
            print(f"   could not load {name}: {error!r}")
            failed.append(name)
    return docs, failed
