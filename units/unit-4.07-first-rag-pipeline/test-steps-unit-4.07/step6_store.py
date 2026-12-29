"""STEP 6: store. Keep chunks, vectors and labels in Chroma (a small vector database).

One row per chunk: id, vector, text, metadata. id = "<file>#<chunk number>".
Upsert = insert, or replace if the id already exists (like INSERT ... ON CONFLICT UPDATE).
"""

import chromadb


def open_collection(chroma_dir):
    client = chromadb.PersistentClient(path=str(chroma_dir))  # saves to a folder
    return client.get_or_create_collection(
        "chunks",
        configuration={"hnsw": {"space": "cosine"}},  # measure closeness as cosine
        embedding_function=None,  # we give Chroma our own vectors
    )


def store(collection, plan, chunks, vectors):
    # Delete BEFORE adding. An edited file may now have fewer chunks, and the old
    # extra ones would stay behind and keep showing up in answers.
    for name in plan["updated"] + plan["deleted"]:
        collection.delete(where={"doc_key": name})
        print(f"   deleted old chunks of {name}")

    batch_size = 5000  # Chroma refuses one huge call, so send in batches
    for start in range(0, len(chunks), batch_size):
        end = start + batch_size
        batch_chunks = chunks[start:end]       # slice, like list.subList(start, end)
        batch_vectors = vectors[start:end]

        ids = []
        texts = []
        metadatas = []
        for one_chunk in batch_chunks:
            meta = one_chunk["meta"]
            ids.append(meta["doc_key"] + "#" + str(meta["chunk_index"]))  # "policy.md#3"
            texts.append(one_chunk["text"])
            metadatas.append(meta)

        collection.upsert(ids=ids, embeddings=batch_vectors, documents=texts, metadatas=metadatas)
    return len(chunks)
