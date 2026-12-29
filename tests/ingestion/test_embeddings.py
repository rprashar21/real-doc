"""Plain-assert tests for embeddings.py. Run from the repo root:
    .venv/bin/python -m tests.ingestion.test_embeddings
Needs two models in the local cache (first run downloads them):
all-MiniLM-L6-v2 and paraphrase-multilingual-MiniLM-L12-v2 (about 460 MB).
"""

import numpy as np
from langchain_core.documents import Document

from app.ingestion.embeddings import MODEL_NAME, embed, get_model, keyword_search, search


def test_shape_and_unit_length():
    vectors = embed(["hello world", "another sentence"])
    assert vectors.shape == (2, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4)


def test_same_text_same_vector():
    a, b = embed(["refund policy"]), embed(["refund policy"])
    assert np.allclose(a, b)


def test_similar_meaning_beats_unrelated():
    chunks = [
        Document(page_content="Hotel rooms are capped at 180 dollars per night.", metadata={}),
        Document(page_content="Submit the claim form within 30 days.", metadata={}),
    ]
    vectors = embed([c.page_content for c in chunks])
    top = search("What is the maximum price for a place to sleep?", chunks, vectors, top_k=1)
    assert "Hotel" in top[0][1].page_content


def test_keyword_search_matches_whole_words_and_codes():
    chunks = [
        Document(page_content="Use form EX-204 for claims.", metadata={}),
        Document(page_content="Use form EX-205 for refunds.", metadata={}),
    ]
    top = keyword_search("EX-204", chunks, top_k=1)
    assert "EX-204" in top[0][1].page_content and top[0][0] == 1


def test_model_name_is_respected_and_models_differ():
    # Regression: get_model used to ignore the name once any model was loaded.
    other = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    assert get_model(MODEL_NAME) is not get_model(other)
    a, b = embed(["hotel price limit"], MODEL_NAME)[0], embed(["hotel price limit"], other)[0]
    assert float(np.dot(a, b)) < 0.9  # the same model would give 1.0


def test_top_k_respected():
    chunks = [Document(page_content=f"text number {i}", metadata={}) for i in range(5)]
    vectors = embed([c.page_content for c in chunks])
    assert len(search("text", chunks, vectors, top_k=2)) == 2


if __name__ == "__main__":
    tests = [t for name, t in sorted(globals().items()) if name.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print("ok  ", test.__name__)
        except AssertionError as error:
            failed += 1
            print("FAIL", test.__name__, error)
    print(f"\n{len(tests) - failed} of {len(tests)} passed")
