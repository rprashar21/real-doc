"""Unit 4.2: read files into LangChain Documents and attach metadata.

A PDF becomes one Document per page. TXT, MD and DOCX become one Document each.
Every Document carries labels (source, title, doc_type, date) so a passage found
by search later can say where it came from.
"""

from datetime import datetime
from pathlib import Path

from langchain_community.document_loaders import Docx2txtLoader, TextLoader
from langchain_core.documents import Document

from app.ingestion.change_tracking import SUPPORTED_EXTENSIONS
from app.ingestion.pdf_extract import PdfLoader


# Attach labels (metadata) to ONE Document.
# A PDF becomes one Document per page, and later steps (chunking, embedding, search)
# treat each piece on its own. So every piece must carry its own labels, or a passage
# found by search could not say which file it came from. Used for citations and filters.
def add_metadata(document, file_path):
    # st_mtime = the file's last-modified time as a number; datetime turns it into a date.
    modified = datetime.fromtimestamp(file_path.stat().st_mtime)

    # .get returns None if "title" is missing, so this only runs when the file has no
    # real title. Some PDFs carry their own title, and we should not overwrite it.
    if not document.metadata.get("title"):
        document.metadata["title"] = file_path.stem  # .stem: "leave-policy.pdf" -> "leave-policy"

    # .suffix is ".PDF" or ".pdf"; .lower() normalises it; .lstrip(".") drops the dot.
    document.metadata["doc_type"] = file_path.suffix.lower().lstrip(".")
    document.metadata["date"] = modified.date().isoformat()  # "2026-12-15"
    # "source" is already set by the loader (the file path), so we leave it alone.
    return document


# Load ONE file into Documents (one per PDF page, one for other types).
# It raises an error if the file cannot be read. The caller decides what to do about it.
def load_file(file_path):
    file_path = Path(file_path)
    extension = file_path.suffix.lower()
    source = str(file_path)

    if extension in {".txt", ".md"}:
        loader = TextLoader(source, encoding="utf-8")
    elif extension == ".pdf":
        loader = PdfLoader(source)  # pdftotext first, pypdf as backup (see pdf_extract.py)
    elif extension == ".docx":
        loader = Docx2txtLoader(source)
    else:
        raise ValueError(f"Unsupported file type: {extension}")

    # Every loader has .load(). A PDF returns one Document per page, a TXT or
    # DOCX returns one Document for the whole file.
    loaded_documents = loader.load()

    # Each page is its own Document, so each page gets its own labels.
    for document in loaded_documents:
        add_metadata(document, file_path)
        if extension == ".pdf":
            # "".join(text.split()) removes ALL whitespace, so we count real
            # characters only. Under 30 suggests a scan or image page.
            # A warning signal, not definitive scan detection.
            text_length = len("".join(document.page_content.split()))
            document.metadata["needs_ocr_review"] = text_length < 30  # True or False

    return loaded_documents


# Load every supported file in a folder.
def load_documents(folder_path):
    # this can later be extended to accept a list of file paths or URLs, but for now we just load all files in a folder
    folder = Path(folder_path)

    if not folder.is_dir():
        raise ValueError(f"Folder does not exist: {folder}")

    documents = []
    # folder.rglob("*") finds everything under the folder, including subfolders. The r means recursive. "*" matches any name. You can narrow it with "*.pdf".
    for file_path in sorted(folder.rglob("*")):
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            print(f"Skipping unsupported file: {file_path.name}")
            continue

        # try/except: if one file is broken, report it and carry on with the others.
        try:
            loaded = load_file(file_path)
            for document in loaded:
                document.metadata["doc_key"] = file_path.relative_to(folder).as_posix()
            documents.extend(loaded)
            print(f"Loaded: {file_path.name}")
        except Exception as error:
            print(f"Failed to load {file_path.name}: {error}")

    return documents


# Read a Markdown file as one Document with the same metadata keys as above.
# Used by the try-it scripts and tests, which need one Markdown Document without
# a date taken from the file system.
def load_markdown(path):
    path = Path(path)
    return Document(
        page_content=path.read_text(encoding="utf-8"),
        metadata={"source": str(path), "title": path.stem, "doc_type": "md"},
    )
