import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from langchain_community.document_loaders import (
    Docx2txtLoader,
    TextLoader,
)

from pdf_extract import PdfLoader

#  ): remove clutter but keep headings and lists
def clean_text(text):
    text = text.replace("\x00", "")  # null characters some PDFs contain
    text = re.sub(r"[ \t]+\n", "\n", text)  # spaces/tabs at the end of a line
    text = re.sub(r"\n{3,}", "\n\n", text)  # 3+ newlines -> one blank line
    return text.strip()  # spaces/newlines at the very start and end


# Matches a line that is only a page number: "3", "Page 3", "Page 3 of 10"
PAGE_NUMBER = re.compile(r"(page\s*)?\d+(\s*of\s*\d+)?", re.IGNORECASE)


# Headers and footers sit at the top or bottom of a page, so we only look at
# the first and last few lines. Middle lines (like the word "you") are never touched.
EDGE_LINES = 3


def line_key(line):
    # Swap every number for "#" so "Solved.  3" and "Solved.  4" count as the same line.
    return re.sub(r"\d+", "#", line.strip())


def edge_line_positions(lines):
    # positions (indexes) of the first and last EDGE_LINES non-empty lines
    non_empty = [i for i, line in enumerate(lines) if line.strip()]
    return set(non_empty[:EDGE_LINES] + non_empty[-EDGE_LINES:])


# step 2 clean the text (b): find lines that repeat on most pages of ONE file
def find_repeated_lines(pages, threshold=0.5):
    # Too few pages to tell a header from real content, so find nothing.
    if len(pages) < 3:
        return set()

    counts = Counter()  # line -> number of pages it appears on
    for page in pages:
        lines = page.page_content.split("\n")
        # set() so a line repeated inside one page still counts once for that page
        lines_on_page = {line_key(lines[i]) for i in edge_line_positions(lines)}
        counts.update(lines_on_page)

    return {
        line
        for line, pages_seen in counts.items()
        if line != "" and pages_seen > len(pages) * threshold
    }


# step 2 clean the text (c): drop repeated lines and page numbers from one page
def remove_lines(text, repeated):
    kept_lines = []
    lines = text.split("\n")
    edges = edge_line_positions(lines)
    for position, line in enumerate(lines):  # enumerate gives (0, first), (1, second), ...
        stripped = line.strip()
        is_junk = line_key(line) in repeated or PAGE_NUMBER.fullmatch(stripped)
        if position in edges and is_junk:
            continue  # skip this line
        kept_lines.append(line)
    return "\n".join(kept_lines)


# step   2 clean the text (d): run (b) and (c) once per PDF file
def remove_headers_and_footers(documents):
    # Only PDF pages have a "page" key. TXT/MD/DOCX are left alone, so a line
    # like "2024" in a text file is never mistaken for a page number.
    pages_by_source = {}
    for document in documents:
        if "page" in document.metadata:
            source = document.metadata["source"]
            pages_by_source.setdefault(source, []).append(document)

    for pages in pages_by_source.values():
        repeated = find_repeated_lines(pages)
        for page in pages:
            page.page_content = remove_lines(page.page_content, repeated)

    return documents


# step 3 attach details (metadata) to a document, used later for filters and citations
def add_metadata(document, file_path):
    modified = datetime.fromtimestamp(file_path.stat().st_mtime)  # last edit time of the file

    # Keep a real title if the file has one (some PDFs do), else use the file name.
    if not document.metadata.get("title"):
        document.metadata["title"] = file_path.stem  # "leave-policy.pdf" -> "leave-policy"
    document.metadata["doc_type"] = file_path.suffix.lower().lstrip(".")  # "pdf", "md", "txt", "docx"
    document.metadata["date"] = modified.date().isoformat()  # "2026-12-15"
    # "source" is already set by the loader (the file path), so we leave it alone.
    return document


# step 1 load the different types of documents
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

        extension = file_path.suffix.lower()
        source = str(file_path)

        if extension in {".txt", ".md"}:
            loader = TextLoader(source, encoding="utf-8")
        elif extension == ".pdf":
            loader = PdfLoader(source)  # pdftotext first, pypdf as backup (see pdf_extract.py)
        elif extension == ".docx":
            loader = Docx2txtLoader(source)
        else:
            print(f"Skipping unsupported file: {file_path.name}")
            continue

        try:
            loaded_documents = loader.load()

            for document in loaded_documents:
                add_metadata(document, file_path)
                if extension == ".pdf":
                    # A warning signal, not definitive scan detection.
                    text_length = len("".join(document.page_content.split()))
                    document.metadata["needs_ocr_review"] = text_length < 30

            documents.extend(loaded_documents)
            print(f"Loaded: {file_path.name}")

        except Exception as error:
            print(f"Failed to load {file_path.name}: {error}")

    return documents


# step 4 run all the cleaning: first the repeated lines, then the whitespace tidy-up
def clean_documents(documents):
    remove_headers_and_footers(documents)  # needs all pages of a file at once
    for document in documents:
        document.page_content = clean_text(document.page_content)  # one page at a time
    return documents


def main():
    # Put your TXT, MD, PDF and DOCX files inside this folder.
    documents = load_documents("./doc-sample")
    print(f"\nTotal documents loaded: {len(documents)} ")

    # Save the text before cleaning, so we can compare after.
    print("\nBefore cleaning:")
    for document in documents:
        print(document)
    # before = [document.page_content for document in documents]
    # print(f"\nCharacters before cleaning: {sum(len(text) for text in before)}")
    # clean_documents(documents)
    #
    # removed = [len(old) - len(doc.page_content) for old, doc in zip(before, documents)]
    # print(f"Characters removed by cleaning: {sum(removed)}")
    #
    # if removed:
    #     biggest = removed.index(max(removed))  # the page that changed the most
    #     after = documents[biggest].page_content
    #     print(f"\nBiggest change: {documents[biggest].metadata['source']}, page index {biggest}")
    #     print("before start:", repr(before[biggest][:120]))
    #     print("after  start:", repr(after[:120]))
    #     print("before end:  ", repr(before[biggest][-120:]))
    #     print("after  end:  ", repr(after[-120:]))
    #
    # for document in documents:
    #     print("\nMetadata:", document.metadata)
    #
    #     if document.metadata.get("needs_ocr_review"):
    #         print("Warning: check whether this page needs OCR.")


if __name__ == "__main__":
    main()