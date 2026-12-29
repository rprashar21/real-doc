"""Try it (Unit 4.6): exact search vs the database's approximate search, as the collection grows.

From the repo root:
    .venv/bin/python units/unit-4.06-vector-databases/try_scale.py [sizes...]
    e.g.  ... try_scale.py 1000 10000 50000

SYNTHETIC data: we only have a few hundred real chunks, so this builds random
vectors grouped into clusters (a rough stand-in for topics). Real embeddings
behave differently, so read the pattern, not the exact numbers.

For each size it measures:
  exact   : compare the question to EVERY vector (what we did by hand in Unit 4.5)
  chroma  : the HNSW index (approximate shortcut)
  recall  : of the true top 10, how many did the shortcut also return
  quality : average similarity of what the shortcut returned, divided by the exact
            top 10's average. 1.00 = just as close. This is fairer than recall when
            many vectors are nearly tied, which happens in clustered data.

Then, at the largest size, it sweeps the index setting ef_search (how many
candidates the index checks per query): more checking = slower but more accurate.
If the three ef_search rows come out identical, the setting did not take effect.
"""

import sys
import tempfile
import time

import numpy as np
import chromadb

DIM = 384
TOP_K = 10
QUERIES = 100


def make_vectors(rng, count, centers):
    """Points scattered around cluster centers, scaled to length 1.

    The noise has length about 0.8 against a center of length 1, so two points in
    the same cluster have cosine similarity around 0.6 (like related passages) and
    points in different clusters are close to 0 (like unrelated ones). My first
    version used far more noise, which made the data almost random and unfairly
    hard for any index.
    """
    picks = rng.integers(0, len(centers), size=count)
    noise = (0.8 / np.sqrt(DIM)) * rng.standard_normal((count, DIM)).astype("float32")
    points = centers[picks] + noise
    return points / np.linalg.norm(points, axis=1, keepdims=True)


def measure(collection, vectors, queries, ids):
    """Return (exact_ms, chroma_ms, recall, quality) for one collection."""
    start = time.perf_counter()
    exact = [np.argsort(vectors @ q)[::-1][:TOP_K] for q in queries]
    exact_ms = (time.perf_counter() - start) / QUERIES * 1000

    start = time.perf_counter()
    results = [collection.query(query_embeddings=[q.tolist()], n_results=TOP_K, include=["distances"])
               for q in queries]
    chroma_ms = (time.perf_counter() - start) / QUERIES * 1000

    recalls, qualities = [], []
    for q, e, r in zip(queries, exact, results):
        found_ids = r["ids"][0]
        recalls.append(len({str(i) for i in e} & set(found_ids)) / TOP_K)
        exact_sim = np.mean(vectors[e] @ q)
        found_sim = np.mean([1.0 - d for d in r["distances"][0]])
        qualities.append(found_sim / exact_sim)
    return exact_ms, chroma_ms, float(np.mean(recalls)), float(np.mean(qualities))


def build(client, name, vectors, ids, ef_search=100):
    """Create a collection, fill it, return (collection, insert_seconds)."""
    collection = client.create_collection(
        name,
        configuration={"hnsw": {"space": "cosine", "ef_search": ef_search}},
        embedding_function=None,
    )
    start = time.perf_counter()
    batch = client.get_max_batch_size()
    for s in range(0, len(ids), batch):
        collection.add(ids=ids[s:s + batch], embeddings=vectors[s:s + batch].tolist())
    return collection, time.perf_counter() - start


def main(sizes):
    rng = np.random.default_rng(42)
    centers = rng.standard_normal((200, DIM)).astype("float32")
    centers /= np.linalg.norm(centers, axis=1, keepdims=True)

    print(f"{'vectors':>8} {'insert':>8} {'exact ms':>9} {'chroma ms':>10} {'recall@10':>10} {'quality':>8}   ({QUERIES} queries each)")
    for size in sizes:
        vectors = make_vectors(rng, size, centers)
        queries = make_vectors(rng, QUERIES, centers)
        ids = [str(i) for i in range(size)]

        with tempfile.TemporaryDirectory() as folder:
            client = chromadb.PersistentClient(path=folder)
            collection, insert_seconds = build(client, "scale_test", vectors, ids)
            exact_ms, chroma_ms, recall, quality = measure(collection, vectors, queries, ids)
            print(f"{size:>8} {insert_seconds:>7.1f}s {exact_ms:>9.2f} {chroma_ms:>10.2f} {recall:>10.2f} {quality:>8.3f}")

            if size == sizes[-1]:
                # ef_search is fixed when the collection is created, so build one per setting.
                print(f"\nef_search sweep at {size} vectors (default is 100):")
                print(f"{'ef_search':>10} {'chroma ms':>10} {'recall@10':>10} {'quality':>8}")
                for ef in (10, 100, 400):
                    sweep, _ = build(client, f"sweep_{ef}", vectors, ids, ef_search=ef)
                    _, ms, rec, qual = measure(sweep, vectors, queries, ids)
                    print(f"{ef:>10} {ms:>10.2f} {rec:>10.2f} {qual:>8.3f}")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or [1000, 10000, 50000])
