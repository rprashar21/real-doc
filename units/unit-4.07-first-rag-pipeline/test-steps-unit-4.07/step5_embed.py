"""STEP 5: embed. Turn text into 384 numbers so that similar meaning = similar numbers.

The same model must embed the chunks (here) and the questions (step 7).
Vectors from different models cannot be compared.
"""

from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_model = None  # loaded once, on first use (loading takes a second or more)


def get_model():
    global _model  # `global`: assign to the module-level variable, not a new local one
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


# normalize_embeddings=True makes every vector length 1, so "closeness" (cosine) is
# just a dot product. .tolist() turns the NumPy array into plain Python lists.
def embed(texts):
    return get_model().encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()
