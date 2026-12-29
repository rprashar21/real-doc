"""STEP 7: retrieve. Find the stored chunks closest in meaning to the question.

The question is embedded with the SAME model, then Chroma returns the top_k nearest rows.
score = 1 - distance, so 1.0 means identical and about 0.1 means unrelated.
An optional filter limits the search to one file type. A filter never says "nothing
relevant": it always returns the nearest rows inside it, so look at the score.
"""

from step5_embed import embed


def retrieve(collection, question, top_k=3, doc_type=None):
    where = None  # None = search everything
    if doc_type:
        where = {"doc_type": doc_type}

    question_vector = embed([question])[0]  # embed() takes a list, returns a list
    result = collection.query(
        query_embeddings=[question_vector],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    # Chroma answers one list per question. We asked one question, so take [0].
    texts = result["documents"][0]
    metas = result["metadatas"][0]
    distances = result["distances"][0]

    hits = []
    # zip walks three lists side by side: (text1, meta1, dist1), (text2, ...)
    for text, meta, distance in zip(texts, metas, distances):
        score = round(1 - distance, 3)
        hits.append({"score": score, "text": text, "meta": meta})
    return hits
