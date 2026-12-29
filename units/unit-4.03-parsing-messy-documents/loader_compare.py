"""Rough tool: run one PDF through several loaders and compare the text.

Usage (from the repo root):
    .venv/bin/python units/unit-4.03-parsing-messy-documents/loader_compare.py path/to/file.pdf
    .venv/bin/python units/unit-4.03-parsing-messy-documents/loader_compare.py path/to/file.pdf 11     # show page 11

Each loader is a small function that takes a file path and returns a list of
strings, one string per page. To test a new loader, write one more function
like those below and add it to LOADERS at the bottom.
"""

import re
import subprocess
import sys
import warnings

warnings.filterwarnings("ignore")


# ---------- the loaders: path in, list of page texts out ----------

def load_with_pypdf(path):
    from pypdf import PdfReader  # what LangChain's PyPDFLoader uses underneath

    return [page.extract_text() or "" for page in PdfReader(path).pages]


def run_pdftotext(path, layout):
    # pdftotext is a command-line program, so we start it and read what it prints.
    command = ["pdftotext"] + (["-layout"] if layout else []) + [path, "-"]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    return result.stdout.split("\f")[:-1]  # \f (form feed) separates pages


def load_with_pdftotext(path):
    return run_pdftotext(path, layout=False)


def load_with_pdftotext_layout(path):
    return run_pdftotext(path, layout=True)  # tries to keep columns and spacing


def load_with_pymupdf(path):
    import fitz  # pip name: pymupdf. Not installed yet, so this will be skipped.

    return [page.get_text() for page in fitz.open(path)]


def load_with_pdfplumber(path):
    import pdfplumber  # not installed yet, so this will be skipped.

    with pdfplumber.open(path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


# name shown in the report -> function. Add yours here.
LOADERS = {
    "pypdf": load_with_pypdf,
    "pdftotext": load_with_pdftotext,
    "pdftotext -layout": load_with_pdftotext_layout,
    "pymupdf": load_with_pymupdf,
    "pdfplumber": load_with_pdfplumber,
}


# ---------- the measurements ----------

def measure(pages):
    text = "\n".join(pages)
    lines = [line for line in text.split("\n") if line.strip()]
    one_word_lines = sum(1 for line in lines if len(line.split()) == 1)
    return {
        "pages": len(pages),
        "empty pages": sum(1 for page in pages if len(page.split()) < 5),
        "non-empty lines": len(lines),
        "one-word lines %": 100 * one_word_lines // max(1, len(lines)),
        "double-space runs": len(re.findall(r"\S  +\S", text)),
        "ligatures (ﬁ ﬂ)": len(re.findall("[ﬀ-ﬆ]", text)),
        "characters": len(text),
    }


def main():
    if len(sys.argv) < 2:
        print("Usage: python loader_compare.py <file.pdf> [page_number]")
        return

    path = sys.argv[1]
    page_number = int(sys.argv[2]) if len(sys.argv) > 2 else 1  # humans count from 1

    results = {}
    for name, loader in LOADERS.items():
        try:
            results[name] = loader(path)
        except ImportError:
            print(f"skipped {name}: library not installed")
        except Exception as error:
            print(f"skipped {name}: {error}")

    print(f"\nFile: {path}\n")
    for name, pages in results.items():
        print(f"== {name}")
        for label, value in measure(pages).items():
            print(f"   {label}: {value}")

    print(f"\n----- page {page_number}, first 300 characters -----")
    for name, pages in results.items():
        if page_number <= len(pages):
            print(f"\n[{name}]")
            print(repr(pages[page_number - 1][:300]))


if __name__ == "__main__":
    main()
