"""Unit 4.9 try-it: meaning search vs keyword search (BM25) vs hybrid (merged with RRF).

Run from the repo root:
    .venv/bin/python units/unit-4.09-hybrid-search/try_hybrid.py

Input:  the three sample files in tests/fixtures (policy, financial, messy).
Output: for each of 5 questions, the top 3 chunks from each search, and a summary
        table saying which search put the right chunk at rank 1.
Nothing is saved: the vector database lives in a temporary folder.
"""

import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "units" / "unit-4.07-first-rag-pipeline" / "test-steps-unit-4.07"))

from rank_bm25 import BM25Okapi  # noqa: E402

import step4_chunk  # noqa: E402
from step2_load import load_file  # noqa: E402
from step3_clean import clean  # noqa: E402
from step5_embed import embed  # noqa: E402
from step6_store import open_collection, store  # noqa: E402
from step7_retrieve import retrieve  # noqa: E402

FILES = ["sample_policy.md", "sample_financial.md", "sample_messy.md"]
RRF_K = 60  # the usual default; see notes.md section 4
LIST_SIZE = 10  # how many hits each search hands to the merge

# (question, text the RIGHT chunk must contain, kind)
QUESTIONS = [
    ("What is form LR-11?", "LR-11", "code"),
    ("Which cities are on list C-9?", "C-9", "code"),
    ("How do I claim the internet allowance, form EX-310?", "EX-310", "code"),
    ("Which form goes with the approval for business class?", "Business class needs written approval", "code + words"),
    # Meant as a pure paraphrase: the key idea is "accommodation", and the hotel chunk never uses that word.
    ("How expensive can my accommodation be?", "Hotel stays are capped", "paraphrase (control)"),
]


def tokenize(text):
    # Lowercase, then keep letters and digits. A hyphen inside a word stays, so EX-310 is ONE word.
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


def chunk_id(meta):
    return meta["doc_key"] + "#" + str(meta["chunk_index"])


def build_index(temp_folder):
    step4_chunk.CHUNK_SIZE = 400  # smaller than the app default (800) so there are more chunks to rank
    step4_chunk.CHUNK_OVERLAP = 50

    docs = []
    for name in FILES:
        docs = docs + load_file(ROOT / "tests" / "fixtures" / name)
    chunks = step4_chunk.chunk(clean(docs))

    texts = []
    for one_chunk in chunks:
        texts.append(one_chunk["text"])
    vectors = embed(texts)

    collection = open_collection(temp_folder / "chroma")
    store(collection, {"updated": [], "deleted": []}, chunks, vectors)

    tokenized = []
    for text in texts:
        tokenized.append(tokenize(text))
    return chunks, collection, BM25Okapi(tokenized)


def meaning_search(collection, question):
    hits = retrieve(collection, question, top_k=LIST_SIZE)
    results = []
    for hit in hits:
        results.append((chunk_id(hit["meta"]), hit["score"], hit["text"]))
    return results


def keyword_search(chunks, bm25, question):
    scores = bm25.get_scores(tokenize(question))
    order = sorted(range(len(chunks)), key=lambda position: -scores[position])
    results = []
    for position in order[:LIST_SIZE]:
        if scores[position] > 0:  # a score of 0 means "no shared word", not a match
            results.append((chunk_id(chunks[position]["meta"]), round(float(scores[position]), 2), chunks[position]["text"]))
    return results


def rrf_merge(meaning_hits, keyword_hits):
    points = {}
    texts = {}
    for hits in (meaning_hits, keyword_hits):
        for rank, (one_id, score, text) in enumerate(hits, start=1):
            points[one_id] = points.get(one_id, 0.0) + 1.0 / (RRF_K + rank)
            texts[one_id] = text
    merged = []
    for one_id in sorted(points, key=lambda key: -points[key]):
        merged.append((one_id, round(points[one_id], 4), texts[one_id]))
    return merged


def show(title, hits, must_contain):
    print(f"  {title}")
    if not hits:
        print("    (no hits)")
    for rank, (one_id, score, text) in enumerate(hits[:3], start=1):
        mark = "<-- right chunk" if must_contain in text else ""
        preview = text[:70].replace("\n", " ")
        print(f"    {rank}. {one_id:<22} {score:<7} {preview!r} {mark}")


def right_rank(hits, must_contain):
    for rank, (one_id, score, text) in enumerate(hits, start=1):
        if must_contain in text:
            return rank
    return None


def main():
    with tempfile.TemporaryDirectory() as temp:
        chunks, collection, bm25 = build_index(Path(temp))
        print(f"{len(chunks)} chunks from {len(FILES)} files (chunk size 400, overlap 50)\n")

        summary = []
        for question, must_contain, kind in QUESTIONS:
            meaning_hits = meaning_search(collection, question)
            keyword_hits = keyword_search(chunks, bm25, question)
            hybrid_hits = rrf_merge(meaning_hits, keyword_hits)

            print(f"Q: {question}   [{kind}]")
            show("meaning only", meaning_hits, must_contain)
            show("keyword only (BM25)", keyword_hits, must_contain)
            show("hybrid (RRF)", hybrid_hits, must_contain)
            print()
            summary.append((question, right_rank(meaning_hits, must_contain), right_rank(keyword_hits, must_contain), right_rank(hybrid_hits, must_contain)))

        print("Rank of the right chunk (1 is best, - means not in the top 10):")
        print(f"  {'question':<56} meaning keyword hybrid")
        for question, meaning_rank, keyword_rank, hybrid_rank in summary:
            print(f"  {question:<56} {meaning_rank or '-':^7} {keyword_rank or '-':^7} {hybrid_rank or '-':^6}")


if __name__ == "__main__":
    main()
