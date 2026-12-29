"""Unit 4.9 worked example: a lookalike code fools meaning search, keyword search catches it.

Run from the repo root:
    .venv/bin/python units/unit-4.09-hybrid-search/try_example.py

Input:  5 tiny help-centre documents and 4 wordings of one question about ERR-504.
Output: for each question, the meaning list, the keyword list and the merged (RRF) list,
        each with scores, so you can see where the lists disagree and how the merge settles it.
D4 mentions ERR-502, a different code that looks almost the same. It is the decoy.
"""

import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "units" / "unit-4.07-first-rag-pipeline" / "test-steps-unit-4.07"))

from rank_bm25 import BM25Okapi  # noqa: E402

from step5_embed import embed  # noqa: E402

RRF_K = 60

DOCS = {
    "D1": "ERR-504 timeout occurs when the gateway fails to receive a response from the upstream service within 30 seconds. Fix: raise the gateway timeout setting in config.yaml.",
    "D2": "Gateway timeout troubleshooting: check network latency, firewall rules and load balancer health checks. Timeout errors often point to an overloaded backend.",
    "D3": "Our deployment guide covers gateway setup, SSL certificates, routing rules, logging, monitoring dashboards, authentication tokens and rate limiting.",
    "D4": "ERR-502 bad gateway means the upstream service sent an invalid response. Restart the upstream service.",
    "D5": "How to rotate API keys: open the admin console, create a new key, update your apps and delete the old key.",
}
RIGHT_DOC = "D1"
QUESTIONS = ["What does ERR-504 mean?", "What is ERR-504?", "Explain error ERR-504", "ERR-504"]


def tokenize(text):
    # Lowercase, keep letters and digits. A hyphen inside a word stays, so ERR-504 is ONE word.
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


def main():
    names = list(DOCS)  # ["D1", ..., "D5"], keeps the order of the dict

    texts = []
    tokenized = []
    for name in names:
        texts.append(DOCS[name])
        tokenized.append(tokenize(DOCS[name]))
    bm25 = BM25Okapi(tokenized)  # the keyword index, built once
    doc_vectors = embed(texts)   # the meaning index, built once

    for question in QUESTIONS:
        # 1. meaning search: dot product of normalized vectors = cosine similarity
        question_vector = embed([question])[0]
        meaning_scores = {}
        for name, vector in zip(names, doc_vectors):
            meaning_scores[name] = float(np.dot(vector, question_vector))
        meaning_list = sorted(names, key=lambda name: -meaning_scores[name])

        # 2. keyword search: a score of 0 means "no shared word", so those docs are left out
        raw_scores = bm25.get_scores(tokenize(question))
        keyword_scores = {}
        for name, score in zip(names, raw_scores):
            if score > 0:
                keyword_scores[name] = float(score)
        keyword_list = sorted(keyword_scores, key=lambda name: -keyword_scores[name])

        # 3. merge: each list gives 1/(60 + rank) points, then add them up
        points = {}
        for ranked_list in (meaning_list, keyword_list):
            for rank, name in enumerate(ranked_list, start=1):
                points[name] = points.get(name, 0.0) + 1.0 / (RRF_K + rank)
        hybrid_list = sorted(points, key=lambda name: -points[name])

        print(f"== {question}")
        print("  meaning:", [(name, round(meaning_scores[name], 3)) for name in meaning_list])
        print("  keyword:", [(name, round(keyword_scores[name], 2)) for name in keyword_list])
        print("  hybrid :", [(name, round(points[name], 5)) for name in hybrid_list])
        print(f"  right doc ({RIGHT_DOC}) rank -> meaning {meaning_list.index(RIGHT_DOC) + 1}, "
              f"keyword {keyword_list.index(RIGHT_DOC) + 1 if RIGHT_DOC in keyword_list else '-'}, "
              f"hybrid {hybrid_list.index(RIGHT_DOC) + 1}")
        print()


if __name__ == "__main__":
    main()
