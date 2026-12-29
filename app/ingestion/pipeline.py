"""Glue: run the ingestion steps in order.

  scan changes -> load -> clean -> chunk        (embedding and storing come in Unit 4.6)

Each step lives in its own module. This file only connects them, so every
step can be read and tested on its own.
"""

from pathlib import Path

from app.ingestion.change_tracking import (
    load_manifest,
    plan_ingest,
    save_manifest,
    scan_folder,
    update_manifest,
)
from app.ingestion.chunking import chunk_by_size, chunk_with_tables
from app.ingestion.cleaning import clean_documents
from app.ingestion.loaders import load_file
from app.ingestion.vector_store import apply_plan, get_collection

# Repo root is two folders above this file (app/ingestion/pipeline.py).
REPO_ROOT = Path(__file__).resolve().parents[2]

# Where we remember what we ingested last time (data/ is ignored by git).
MANIFEST_PATH = REPO_ROOT / "data" / "manifest.json"

# The database run keeps its OWN manifest. A manifest says "this file is already
# stored", so it must belong to the store it describes. Sharing one with the plain
# load step would make the database skip files it never received.
DB_MANIFEST_PATH = REPO_ROOT / "data" / "vectorstore_manifest.json"

# Where the documents to ingest live by default (also ignored by git).
DEFAULT_FOLDER = REPO_ROOT / "data" / "raw"


# Load the files a plan says to process. Each Document gets metadata["doc_key"], the
# file's path relative to the folder: the same key the manifest uses, so the database
# can later find and delete everything that came from one file.
# Files that cannot be read are returned in `failed`, so the caller can retry them.
def load_planned_files(folder, plan):
    documents, failed = [], []
    for relative_path in plan["to_process"]:  # new + updated files only
        try:
            loaded = load_file(Path(folder) / relative_path)
        except Exception as error:
            failed.append(relative_path)
            print(f"Failed to load {relative_path}: {error}")
            continue
        for document in loaded:
            document.metadata["doc_key"] = relative_path
        documents.extend(loaded)
    return documents, failed


# Load ONLY what changed since the last run (see change_tracking.py).
# Returns the new Documents, the plan (what was new, updated, deleted ...) and the
# files that failed. The plan's "to_remove" list is what the vector database must
# drop once it exists (Unit 4.6). Until then we only report it.
def ingest_changes(folder_path, manifest_path=MANIFEST_PATH):
    folder = Path(folder_path)
    if not folder.is_dir():
        raise ValueError(f"Folder does not exist: {folder}")

    current = scan_folder(folder)  # fingerprint of every file right now
    manifest = load_manifest(manifest_path)  # what we remembered last time
    plan = plan_ingest(current, manifest)  # compare the two

    documents, failed = load_planned_files(folder, plan)

    # Failed files are not recorded, so the next run tries them again.
    save_manifest(manifest_path, update_manifest(manifest, plan, current, failed))
    return documents, plan, failed


# Split cleaned Documents into chunks (Unit 4.4).
# Markdown has real headings and maybe tables, so it is split by section with tables
# kept whole. TXT, PDF and DOCX have no
# heading markers in our loaders, so they are split by size with overlap.
def chunk_documents(documents):
    markdown = [d for d in documents if d.metadata.get("doc_type") == "md"]
    others = [d for d in documents if d.metadata.get("doc_type") != "md"]

    chunks = []
    if markdown:
        chunks += chunk_with_tables(markdown)
    if others:
        chunks += chunk_by_size(others)
    return chunks


# The whole path in one call: changes -> load -> clean -> chunk -> embed -> database.
# Returns a small summary. Safe to run again and again: unchanged files are skipped,
# edited files have their old chunks replaced, deleted files have their chunks removed.
def ingest_to_database(
    folder_path,
    collection=None,
    manifest_path=DB_MANIFEST_PATH,
):
    folder = Path(folder_path)
    if not folder.is_dir():
        raise ValueError(f"Folder does not exist: {folder}")
    collection = collection if collection is not None else get_collection()

    current = scan_folder(folder)
    manifest = load_manifest(manifest_path)
    # An empty database means nothing is stored, whatever the manifest claims
    # (for example the database folder was deleted). Start from scratch.
    if collection.count() == 0:
        manifest = {}
    plan = plan_ingest(current, manifest)

    documents, failed = load_planned_files(folder, plan)
    chunks = chunk_documents(clean_documents(documents))

    # A file that failed to load keeps its old chunks: removing them would leave
    # a hole in the search results until the next run fixes it.
    plan = {**plan, "to_remove": [k for k in plan["to_remove"] if k not in failed]}
    stored = apply_plan(collection, plan, chunks)

    # Save the manifest ONLY after the database write succeeded. If apply_plan had
    # raised an error, the manifest would be unchanged and the next run would retry.
    save_manifest(manifest_path, update_manifest(manifest, plan, current, failed))
    return {"plan": plan, "failed": failed, "chunks_stored": stored, "total_in_database": collection.count()}
