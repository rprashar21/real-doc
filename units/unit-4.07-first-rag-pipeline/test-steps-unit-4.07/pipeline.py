"""THE WHOLE FLOW, in one file. Read this first, then open each step file.

    ingest():  1 scan -> 2 load -> 3 clean -> 4 chunk -> 5 embed -> 6 store
    ask():     7 retrieve -> 8 prompt -> 9 answer -> 10 verify

Each step is one small function in its own file. This file only calls them in order
and writes a log record after each one (record(...) prints a line and keeps it).
"""

import time
import uuid
from pathlib import Path

from step1_scan import load_manifest, make_plan, save_manifest, scan
from step2_load import load_files
from step3_clean import clean
from step4_chunk import chunk
from step5_embed import MODEL_NAME, embed
from step6_store import open_collection, store
from step7_retrieve import retrieve
from step8_prompt import NOT_FOUND, build_prompt, too_weak
from step10_verify import verify_answer
from steplog import record

# Everything for the learning copy lives here (data/ is ignored by git).
SESSIONS = Path(__file__).resolve().parents[3] / "data" / "test_steps"


def new_session_id():
    return uuid.uuid4().hex[:8]


# One session = one folder: uploads/, chroma/ (the database), manifest.json, log.jsonl
def session_dir(session_id):
    folder = SESSIONS / session_id
    (folder / "uploads").mkdir(parents=True, exist_ok=True)
    return folder


def count_characters(docs):
    total = 0
    for doc in docs:
        total = total + len(doc["text"])
    return total


def ingest(folder, log):
    uploads = folder / "uploads"
    manifest_path = folder / "manifest.json"
    collection = open_collection(folder / "chroma")

    # ---- 1 scan: what changed since last time? ----
    t = time.time()
    current = scan(uploads)                 # {file name: fingerprint}
    manifest = load_manifest(manifest_path)  # what we remembered last time
    if collection.count() == 0:
        manifest = {}  # empty database: ignore a stale manifest, start from scratch
    plan = make_plan(current, manifest)      # new / updated / unchanged / deleted
    # **plan spreads the dict into keyword arguments: new=[...], updated=[...], ...
    record(log, "1_scan", t, files=list(current), **plan)

    # ---- 2 load: only new and updated files ----
    t = time.time()
    docs, failed = load_files(uploads, plan["new"] + plan["updated"])
    record(log, "2_load", t, documents=len(docs), failed=failed)

    # ---- 3 clean ----
    t = time.time()
    before = count_characters(docs)
    docs = clean(docs)
    after = count_characters(docs)
    record(log, "3_clean", t, chars_before=before, chars_after=after)
    log["data"]["docs"] = docs  # full cleaned text, to inspect (run_cli.py --show)

    # ---- 4 chunk ----
    t = time.time()
    chunks = chunk(docs)
    log["data"]["chunks"] = chunks  # full chunks, to inspect (run_cli.py --show)

    sizes = []
    for one_chunk in chunks:
        sizes.append(len(one_chunk["text"]))
    min_avg_max = []
    if sizes:
        min_avg_max = [min(sizes), sum(sizes) // len(sizes), max(sizes)]

    first_two = []
    for one_chunk in chunks[:2]:
        first_two.append(one_chunk["text"][:80])
    record(log, "4_chunk", t, chunks=len(chunks), min_avg_max=min_avg_max, sample=first_two)

    # ---- 5 embed ----
    t = time.time()
    chunk_texts = []
    for one_chunk in chunks:
        chunk_texts.append(one_chunk["text"])

    vectors = []
    dimensions = 0
    if chunk_texts:
        vectors = embed(chunk_texts)   # one list of 384 numbers per chunk
        dimensions = len(vectors[0])
    record(log, "5_embed", t, model=MODEL_NAME, vectors=len(vectors), dimensions=dimensions)

    # ---- 6 store ----
    t = time.time()
    # A file that failed to load keeps its old chunks, so do not delete them.
    updated_ok = []
    for name in plan["updated"]:
        if name not in failed:
            updated_ok.append(name)
    store_plan = dict(plan)            # copy, then replace one entry
    store_plan["updated"] = updated_ok
    stored = store(collection, store_plan, chunks, vectors)

    # Save the manifest ONLY after the database write worked. If store() had crashed,
    # the manifest stays old and the next run retries.
    new_manifest = {}
    for name in current:
        if name not in failed:
            new_manifest[name] = current[name]
    for name in failed:
        if name in manifest:
            new_manifest[name] = manifest[name]  # failed: keep the old entry so it retries
    save_manifest(manifest_path, new_manifest)
    record(log, "6_store", t, chunks_stored=stored, total_in_database=collection.count())

    return collection


# `llm` is a function (instructions, user_text, model) -> (text, usage). Passing it in
# lets the tests use a fake one that costs nothing.
def ask(question, collection, log, llm, model, top_k=3, floor=0.30, doc_type=None):
    # ---- 7 retrieve ----
    t = time.time()
    hits = retrieve(collection, question, top_k, doc_type)
    hit_summaries = []
    for hit in hits:
        hit_summaries.append({
            "score": hit["score"],
            "doc_key": hit["meta"]["doc_key"],
            "section": hit["meta"].get("section"),
            "page": hit["meta"].get("page"),
            "text": hit["text"],  # full text, the terminal line cuts it short
        })
    record(log, "7_retrieve", t, question=question, filter=doc_type, hits=hit_summaries)

    # ---- 8 prompt: weak match -> do not ask the model ----
    t = time.time()
    if too_weak(hits, floor):
        best = 0
        if hits:
            best = hits[0]["score"]
        record(log, "8_prompt", t, sent_to_llm=False, reason=f"best score {best} is below the floor {floor}")
        record(log, "9_answer", time.time(), skipped_llm=True, answer=NOT_FOUND)
        verdict = verify_answer(NOT_FOUND, hits)
        record(log, "10_verify", time.time(), status=verdict["status"])
        return {"answer": NOT_FOUND, "hits": hits, "sent_to_llm": False, "verdict": verdict}
    instructions, user_text = build_prompt(question, hits)
    record(log, "8_prompt", t, sent_to_llm=True, instructions=instructions, user_text=user_text)

    # ---- 9 answer ----
    t = time.time()
    text, usage = llm(instructions, user_text, model)
    record(log, "9_answer", t, model=model, answer=text, **usage)

    # ---- 10 verify (Unit 4.8): is every sentence cited and backed by its passage? ----
    t = time.time()
    verdict = verify_answer(text, hits)
    record(log, "10_verify", t, status=verdict["status"], claims=verdict["claims"],
           note=verdict["note"], sources=verdict["sources"])
    return {"answer": text, "hits": hits, "sent_to_llm": True, "verdict": verdict}
