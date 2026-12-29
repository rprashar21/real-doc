"""The whole RAG path with a log record per step (Unit 4.7).

  ingest_session : scan -> load -> clean -> chunk -> embed -> store
  answer_question: retrieve -> prompt -> answer

This reuses the tested pieces in app/ingestion/ and only adds timing, counts and
samples around them. Each step writes to a RunLog (see app/logging_utils.py).
"""

from pathlib import Path

from app.ingestion.change_tracking import load_manifest, plan_ingest, save_manifest, scan_folder, update_manifest
from app.ingestion.cleaning import clean_documents
from app.ingestion.embeddings import MODEL_NAME, embed
from app.ingestion.pipeline import chunk_documents, load_planned_files
from app.ingestion.vector_store import apply_plan, search
from app.rag.generation import build_prompt

NOT_FOUND = "I could not find this in the uploaded documents."


def _preview(text, n=90):
    return " ".join(text.split())[:n]


def ingest_session(folder, collection, manifest_path, log, model_name=MODEL_NAME):
    """Ingest the files in `folder`. Safe to repeat: unchanged files are skipped."""
    folder = Path(folder)

    with log.step("1_scan") as d:
        # basically scan the folder and check if this file exists or not if not its a new file and we have to clean --> chunnk --> ember and store in our vector db
        current = scan_folder(folder)
        manifest = load_manifest(manifest_path)
        if collection.count() == 0:  # empty database: ignore a stale manifest (see 4.6)
            manifest = {}
        plan = plan_ingest(current, manifest)
        d["files_in_folder"] = sorted(current)
        d.update({k: plan[k] for k in ("new", "updated", "unchanged", "deleted", "duplicates", "renamed")})

    with log.step("2_load") as d:
        documents, failed = load_planned_files(folder, plan)
        d["documents"] = len(documents)  # a PDF gives one Document per page
        d["failed"] = failed
        d["by_file"] = _count_by(documents, "doc_key")

    with log.step("3_clean") as d:
        before = sum(len(x.page_content) for x in documents)
        documents = clean_documents(documents)
        after = sum(len(x.page_content) for x in documents)
        d["chars_before"], d["chars_after"], d["chars_removed"] = before, after, before - after

    with log.step("4_chunk") as d:
        chunks = chunk_documents(documents)
        sizes = [len(c.page_content) for c in chunks]
        d["chunks"] = len(chunks)
        if sizes:
            d["chars_min_avg_max"] = [min(sizes), round(sum(sizes) / len(sizes)), max(sizes)]
        d["table_chunks"] = sum(1 for c in chunks if c.metadata.get("content_type") == "table")
        d["by_file"] = _count_by(chunks, "doc_key")
        d["sample"] = [_preview(c.page_content) for c in chunks[:3]]

    with log.step("5_embed") as d:
        vectors = embed([c.page_content for c in chunks], model_name) if chunks else []
        d["model"] = model_name
        d["vectors"] = len(vectors)
        d["dimensions"] = len(vectors[0]) if len(vectors) else 0

    with log.step("6_store") as d:
        # A file that failed to load keeps its old chunks (same rule as ingest_to_database).
        plan = {**plan, "to_remove": [k for k in plan["to_remove"] if k not in failed]}
        stored = apply_plan(collection, plan, chunks, model_name=model_name, vectors=vectors if chunks else None)
        # Manifest saved only after the database write worked.
        save_manifest(manifest_path, update_manifest(manifest, plan, current, failed))
        d["removed_files"] = plan["to_remove"]
        d["chunks_stored"] = stored
        d["total_in_database"] = collection.count()

    return {"plan": plan, "failed": failed, "chunks_stored": stored, "total_in_database": collection.count()}


def answer_question(question, collection, log, llm, model, top_k=3, score_floor=0.30,
                    doc_type=None, model_name=MODEL_NAME):
    """Answer from the stored chunks. `llm(instructions, user_text, model)` returns
    (text, usage). Passing it in lets tests use a fake that costs nothing."""

    with log.step("7_retrieve") as d:
        where = {"doc_type": doc_type} if doc_type else None
        hits = search(collection, question, top_k=top_k, where=where, model_name=model_name)
        d["question"] = question
        d["filter"] = where
        d["top_k"] = top_k
        d["hits"] = [
            {"score": round(score, 3), "doc_key": doc.metadata.get("doc_key"),
             "section": doc.metadata.get("section"), "page": doc.metadata.get("page"),
             "text": _preview(doc.page_content, 120)}
            for score, doc in hits
        ]

    best = hits[0][0] if hits else 0.0
    skip = best < score_floor  # weak or no match: do not ask the model, it would guess
    with log.step("8_prompt") as d:
        if skip:
            d["sent_to_llm"] = False
            d["reason"] = f"best score {best:.2f} is below the floor {score_floor:.2f}"
        else:
            instructions, user_text = build_prompt(question, hits)
            d["sent_to_llm"] = True
            d["instructions"] = instructions
            d["user_text"] = user_text
            d["characters"] = len(instructions) + len(user_text)

    with log.step("9_answer") as d:
        if skip:
            d["skipped_llm"] = True
            d["answer"] = NOT_FOUND
            return {"answer": NOT_FOUND, "hits": hits, "sent_to_llm": False}
        text, usage = llm(instructions, user_text, model)
        d["model"] = model
        d.update(usage)
        d["answer"] = text
        return {"answer": text, "hits": hits, "sent_to_llm": True}


def _count_by(items, key):
    counts = {}
    for item in items:
        counts[item.metadata.get(key)] = counts.get(item.metadata.get(key), 0) + 1
    return counts
