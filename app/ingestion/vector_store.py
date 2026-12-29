"""Unit 4.6: store chunks and their vectors in a vector database (Chroma), and search them.

What a vector database does for us (we did these by hand in Unit 4.5):
  1. store     : one vector per chunk, plus the chunk text and its metadata
  2. search    : find the closest vectors fast, optionally limited by a filter
  3. stay current : add, update and delete chunks when a document changes

Chroma runs inside our program and saves to a folder (data/vectorstore). It needs
no server. A production system would likely use a server database such as pgvector
(see units/unit-4.06-vector-databases/notes.md for the comparison).

We give Chroma our OWN vectors (from embeddings.py) instead of letting it embed, so
the model is under our control and recorded on the collection (rule: don't mix models).
"""

from pathlib import Path

import chromadb
from langchain_core.documents import Document

from app.ingestion.embeddings import MODEL_NAME, embed

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = REPO_ROOT / "data" / "vectorstore"
DEFAULT_COLLECTION = "rag_chunks"


# Open (or create) the collection. A collection is like one table of chunks.
# "cosine" means closeness is measured the same way as in Unit 4.5.
# The embedding model name is saved on the collection the first time, and checked
# every time after, so vectors from two models can never be mixed by accident.
def get_collection(path=DEFAULT_PATH, name=DEFAULT_COLLECTION, model_name=MODEL_NAME):
    client = chromadb.PersistentClient(path=str(path))
    collection = client.get_or_create_collection(
        name=name,
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"embedding_model": model_name},
        embedding_function=None,  # we supply vectors ourselves
    )
    stored = (collection.metadata or {}).get("embedding_model")
    if stored != model_name:
        raise ValueError(
            f"Collection '{name}' was built with '{stored}', not '{model_name}'. "
            "Vectors from different models cannot be compared. "
            "Use the same model, or re-embed everything into a new collection."
        )
    return collection


# Chroma metadata may only hold str, int, float or bool. We also add two helper keys:
#   date_num : "2026-12-14" -> 20261214, because Chroma can only filter numbers
#              with <, > (not date strings), so range filters on date need a number.
def clean_metadata(metadata):
    clean = {}
    for key, value in metadata.items():
        if value is None:
            continue  # Chroma rejects None
        clean[key] = value if isinstance(value, (str, int, float, bool)) else str(value)
    date = str(clean.get("date", ""))
    if len(date) == 10 and date[4] == "-" and date[7] == "-":
        clean["date_num"] = int(date.replace("-", ""))
    return clean


# Same file + same chunk number = same id. Re-adding a chunk REPLACES it (upsert),
# so running ingestion twice never creates duplicates.
def chunk_id(chunk):
    key = chunk.metadata.get("doc_key") or chunk.metadata.get("source", "")
    return f"{key}#{chunk.metadata.get('chunk_index', 0)}"


# Store chunks with their vectors. Vectors are computed here unless you pass them in.
def add_chunks(collection, chunks, vectors=None, model_name=MODEL_NAME):
    if not chunks:
        return 0
    if vectors is None:
        vectors = embed([c.page_content for c in chunks], model_name)

    batch = 5000  # Chroma refuses very large single calls (its limit is 5,461 here)
    for start in range(0, len(chunks), batch):
        part = chunks[start:start + batch]
        collection.upsert(
            ids=[chunk_id(c) for c in part],
            embeddings=[list(map(float, v)) for v in vectors[start:start + batch]],
            documents=[c.page_content for c in part],
            metadatas=[clean_metadata(c.metadata) for c in part],
        )
    return len(chunks)


# Search with a vector you already have. `where` is a filter, for example
#   {"doc_type": "pdf"}                       only PDFs
#   {"date_num": {"$gte": 20260101}}          only documents dated 2026 or later
#   {"$and": [{"doc_type": "pdf"}, {...}]}    both conditions
# The filter is applied INSIDE the database, so top_k results all satisfy it.
# Score = 1 - distance, so higher is better, 1.0 is identical (same as Unit 4.5).
def search_vector(collection, query_vector, top_k=3, where=None):
    result = collection.query(
        query_embeddings=[list(map(float, query_vector))],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for text, metadata, distance in zip(
        result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        hits.append((1.0 - distance, Document(page_content=text, metadata=metadata)))
    return hits


# Search with a question: embed it with the SAME model, then search.
def search(collection, question, top_k=3, where=None, model_name=MODEL_NAME):
    stored = (collection.metadata or {}).get("embedding_model")
    if stored != model_name:
        raise ValueError(f"Question model '{model_name}' differs from collection model '{stored}'.")
    return search_vector(collection, embed([question], model_name)[0], top_k, where)


# Remove every chunk that came from one file. doc_key is the file's path relative to
# the ingest folder, the same key the manifest uses (Unit 4.2).
def delete_document(collection, doc_key):
    collection.delete(where={"doc_key": doc_key})


# A renamed file has the same content, so its chunks stay. Only their doc_key label
# changes. Without this, deleting the file later (under its NEW name) would find
# nothing, and the old chunks would stay in the database for good.
def rename_document(collection, old_key, new_key):
    ids = collection.get(where={"doc_key": old_key})["ids"]
    if ids:
        collection.update(ids=ids, metadatas=[{"doc_key": new_key} for _ in ids])


# Keep the database current. This is where Unit 4.2's plan finally gets used:
#   renamed   (same content, new name) -> relabel their chunks, no re-embedding
#   to_remove (deleted + updated files) -> delete their old chunks
#   chunks    (new + updated files)     -> add the fresh chunks
# Deleting BEFORE adding matters: if an edited file now has fewer chunks, the old
# extra chunks would otherwise stay behind as stale text.
def apply_plan(collection, plan, chunks, model_name=MODEL_NAME, vectors=None):
    for old_key, new_key in plan.get("renamed", []):
        rename_document(collection, old_key, new_key)
    for doc_key in plan["to_remove"]:
        delete_document(collection, doc_key)
    # `vectors` lets a caller embed first (to time and log that step on its own).
    return add_chunks(collection, chunks, vectors=vectors, model_name=model_name)
