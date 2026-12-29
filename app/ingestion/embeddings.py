"""Unit 4.5: turn chunks into embeddings and search them by meaning, by hand.

An embedding is a list of numbers (a vector) that captures what a passage is
about. Passages about similar things get vectors that point the same way.

No vector database here on purpose. A database (Unit 4.6) does exactly the
two things below, only faster and at scale:
  1. store one vector per chunk
  2. find the vectors closest to the question's vector

Model: all-MiniLM-L6-v2 from sentence-transformers.
  - runs on your laptop, free, no API key, text never leaves the machine
  - 384 numbers per passage, English only, reads about 256 word pieces per passage
  - NOT multilingual. For Hindi or mixed Hindi-English use a multilingual model.

Try it on a real file: units/unit-4.05-embeddings/try_search.py
"""

import re

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# Common words that say nothing about the topic. Skipped by keyword_search.
STOPWORDS = {"a", "an", "the", "i", "to", "of", "on", "in", "is", "are", "can",
             "how", "much", "when", "for", "and", "or", "do", "my", "what"}

_models = {}  # model name -> loaded model. Loading takes seconds, so we keep each one.


def get_model(name=MODEL_NAME):
    if name not in _models:
        _models[name] = SentenceTransformer(name)
    return _models[name]


def embed(texts, model_name=MODEL_NAME):
    """Turn a list of strings into a 2D array: one row (vector) per string.

    normalize_embeddings=True scales every vector to length 1.
    Then "how similar are two passages" is just a dot product (see search).
    Chunks and questions must be embedded with the SAME model_name.
    """
    return get_model(model_name).encode(texts, normalize_embeddings=True)


def search(question, chunks, vectors, top_k=3, model_name=MODEL_NAME):
    """Return the top_k chunks closest in meaning to the question.

    Steps: embed the question with the SAME model as the chunks, compare it to
    every chunk vector, sort by score. Cosine similarity: 1.0 = same direction
    (same meaning), 0 = unrelated. Because vectors have length 1, it is a dot product.
    """
    question_vector = embed([question], model_name)[0]
    scores = vectors @ question_vector  # one score per chunk, all at once
    best = np.argsort(scores)[::-1][:top_k]  # indexes of the highest scores
    return [(float(scores[i]), chunks[i]) for i in best]


def keyword_search(question, chunks, top_k=3):
    """Naive exact-word search, to compare with meaning search.

    Scores a chunk by how many of the question's words appear in it.
    (Real systems use BM25, which weights rare words. Unit 4.9.)
    """
    # Whole words only. [a-z0-9-]+ keeps codes like "ex-204" as ONE word.
    words = set(re.findall(r"[a-z0-9-]+", question.lower())) - STOPWORDS
    scored = []
    for chunk in chunks:
        chunk_words = set(re.findall(r"[a-z0-9-]+", chunk.page_content.lower()))
        scored.append((len(words & chunk_words), chunk))  # & = words in both
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[:top_k]
