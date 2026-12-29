"""Read a PDF into LangChain Documents, one Document per page.

Why this file exists: the default loader (PyPDFLoader, built on pypdf) turned the
long test PDF into 94% one-word lines. The command-line tool pdftotext (part of
poppler) read the same PDF as normal sentences. So pdftotext is the first choice.
If it is not installed, we fall back to PyPDFLoader so the app still works.
"""

import shutil
import subprocess
from pathlib import Path

from langchain_core.documents import Document


def pdftotext_available():
    # shutil.which looks for a program on the PATH, like typing "which pdftotext"
    return shutil.which("pdftotext") is not None

def load_pdf_with_pdftotext(path):
    # "-" means "print the text here instead of writing a file", so we capture it.
    result = subprocess.run(
        ["pdftotext", str(path), "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,  # raise an error if pdftotext fails
    )

    # pdftotext puts a "form feed" character (\f) at the end of every page.
    pieces = result.stdout.split("\f")
    if pieces and pieces[-1] == "":  # nothing after the last \f, drop that empty piece
        pieces.pop()

    return [
        Document(
            page_content=text,
            metadata={
                "source": str(path),
                "page": index,  # starts at 0, same as PyPDFLoader
                "page_label": str(index + 1),
                "total_pages": len(pieces),
                "extractor": "pdftotext",
            },
        )
        for index, text in enumerate(pieces)
    ]

def load_pdf_with_pypdf(path):
    from langchain_community.document_loaders import PyPDFLoader

    documents = PyPDFLoader(str(path), mode="page").load()
    for document in documents:
        document.metadata["extractor"] = "pypdf"
    return documents


def load_pdf(path):
    path = Path(path)

    if pdftotext_available():
        try:
            return load_pdf_with_pdftotext(path)
        except subprocess.CalledProcessError as error:
            print(f"pdftotext failed on {path.name}, using pypdf instead: {error}")
    else:
        print("pdftotext not installed, using pypdf (install with: brew install poppler)")

    return load_pdf_with_pypdf(path)


class PdfLoader:
    """Gives load_pdf the same shape as LangChain's loaders: PdfLoader(path).load()."""

    def __init__(self, path):  # __init__ runs when you write PdfLoader(path)
        self.path = path

    def load(self):
        return load_pdf(self.path)
