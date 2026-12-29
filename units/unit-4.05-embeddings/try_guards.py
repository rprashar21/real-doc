"""Unit 4.5: three small production habits from the notes, with a demo.

From the repo root:
    .venv/bin/python units/unit-4.05-embeddings/try_guards.py

1. fits_model: will this chunk be cut off by the model's input limit?
2. assert_same_model: refuse to search when chunks and question used different models.
3. rrf_merge: merge a meaning ranking and a keyword ranking (the idea behind hybrid search, Unit 4.9).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.embeddings import MODEL_NAME, get_model  # noqa: E402


# Count word pieces with the model's OWN tokenizer. Character counts are only a guess.
# Input: chunk text and model name. Output: (word_pieces, limit, fits).
def fits_model(text, model_name=MODEL_NAME):
    model = get_model(model_name)
    word_pieces = len(model.tokenizer(text)["input_ids"])  # includes the model's special tokens
    limit = model.max_seq_length
    return word_pieces, limit, word_pieces <= limit


# Store the model name next to the vectors, and check it before every search.
# Same-size models give no shape error, so this check is the only protection.
def assert_same_model(stored_model_name, question_model_name):
    if stored_model_name != question_model_name:
        raise ValueError(
            f"Index was built with {stored_model_name} but the question uses {question_model_name}. "
            "Re-embed the chunks or use the same model."
        )


# Reciprocal Rank Fusion: merge several ranked lists of chunk ids.
# A chunk near the top of ANY list gets a high score. k=60 is the usual default.
def rrf_merge(rankings, k=60):
    scores = {}
    for ranking in rankings:
        for position, chunk_id in enumerate(ranking):  # position 0 = best
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + position + 1)
    return sorted(scores, key=scores.get, reverse=True)


if __name__ == "__main__":
    short = "Hotel stays are capped at 180 dollars per night."
    long_text = "Hotel stays are capped at 180 dollars per night. " * 60
    print(fits_model(short))
    print(fits_model(long_text))

    try:
        assert_same_model("all-MiniLM-L6-v2", "paraphrase-multilingual-MiniLM-L12-v2")
    except ValueError as error:
        print("blocked:", error)

    meaning_ranking = ["hotels", "meals", "transport"]   # "EX-204" by meaning: noise
    keyword_ranking = ["claiming", "flights"]            # "EX-204" by keyword: exact hits
    print(rrf_merge([meaning_ranking, keyword_ranking]))
