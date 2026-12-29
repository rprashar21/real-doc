"""Run the ingestion steps on a folder and print what happened.

From the repo root:
    .venv/bin/python -m scripts.run_ingestion             # load everything in data/raw
    .venv/bin/python -m scripts.run_ingestion --changes   # only new or changed files
    .venv/bin/python -m scripts.run_ingestion some/folder # another folder

This file only prints. The real work is in app/ingestion/.
"""

import sys
from collections import Counter

from app.ingestion.chunking import label
from app.ingestion.cleaning import clean_documents
from app.ingestion.loaders import load_documents
from app.ingestion.pipeline import DEFAULT_FOLDER, chunk_documents, ingest_changes


# Print how the chunks look: counts per file type, size spread, and a few samples.
def show_chunks(chunks, samples=3):
    print(f"\nChunks: {len(chunks)}")
    if not chunks:
        return

    sizes = [len(chunk.page_content) for chunk in chunks]
    print(f"  shortest {min(sizes)}, longest {max(sizes)}, average {sum(sizes) // len(sizes)} characters")

    by_type = Counter(chunk.metadata.get("doc_type") for chunk in chunks)
    print("  per file type:", dict(by_type))

    # Pages that were empty after cleaning give no chunks, so a flagged scan page
    # simply does not appear here. That is expected.
    for chunk in chunks[:samples]:
        print(f"\n  [{label(chunk)}]")
        print("  " + chunk.page_content[:300].replace("\n", "\n  "))


# Load everything, clean it, show a before/after report, then chunk.
def run_all(folder):
    documents = load_documents(folder)
    # A PDF gives one Document per page, other files give one each,
    # so this counts pages for PDFs, not files.
    print(f"\nTotal documents loaded: {len(documents)}")

    # 1) Snapshot the text BEFORE cleaning. clean_documents edits the Documents
    #    in place, so without this copy we could not compare before and after.
    #    [... for ... in ...] is a list comprehension: it builds a list in one line.
    before = [document.page_content for document in documents]
    print(f"Characters before cleaning: {sum(len(text) for text in before)}")

    # 2) Run the cleaning: headers and footers first, then the whitespace tidy-up.
    clean_documents(documents)

    # 3) How many characters did each page lose? zip() walks two lists side by
    #    side, so we pair every old text with its cleaned Document.
    removed = [len(old) - len(doc.page_content) for old, doc in zip(before, documents)]
    print(f"Characters removed by cleaning: {sum(removed)}")

    # 4) Show the page that changed the most, to see what the cleaning did.
    #    The "if" guards an empty folder: max() of an empty list would crash.
    if removed:
        biggest = removed.index(max(removed))  # position of the largest number
        after = documents[biggest].page_content
        print(f"\nBiggest change: {documents[biggest].metadata['source']}, page index {biggest}")
        print("before start:", repr(before[biggest][:120]))  # [:120] = first 120 characters
        print("after  start:", repr(after[:120]))
        print("before end:  ", repr(before[biggest][-120:]))  # [-120:] = last 120 characters
        print("after  end:  ", repr(after[-120:]))

    # 5) Pages that might be scans. This flag was set by load_file.
    flagged = [doc for doc in documents if doc.metadata.get("needs_ocr_review")]
    print(f"\nPages flagged for OCR review: {len(flagged)}")
    for doc in flagged:
        print(f"  {doc.metadata['source']}, page index {doc.metadata.get('page')}")

    # 6) One example of the labels every Document carries.
    if documents:
        print("\nExample metadata (first document):", documents[0].metadata)

    # 7) Split the cleaned pages into chunks (Unit 4.4).
    show_chunks(chunk_documents(documents))


# Incremental run: only new and changed files are loaded, cleaned and chunked.
def run_changes(folder):
    documents, plan, failed = ingest_changes(folder)
    clean_documents(documents)
    show_chunks(chunk_documents(documents))

    for state in ("new", "updated", "unchanged", "deleted"):
        print(f"{state:10} {len(plan[state])}  {plan[state]}")
    for path, original in plan["duplicates"]:
        print(f"duplicate  {path} has the same content as {original}, skipped")
    for old, new in plan["renamed"]:
        print(f"renamed    {old} -> {new}, no re-processing needed")
    print(f"\nLoaded and cleaned {len(documents)} pages from {len(plan['to_process'])} files")
    print("To remove from the index (Unit 4.6):", plan["to_remove"])
    if failed:
        print("Failed, will retry next run:", failed)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]  # a folder, if given
    folder = args[0] if args else DEFAULT_FOLDER
    if "--changes" in sys.argv:
        run_changes(folder)
    else:
        run_all(folder)
