# words =[
#     "Python is a programming language.",
#     "Python supports functions and classes.",
#     "RAG retrieves information from documents.",
#     "Documents are split into chunks.",
#     "Embeddings help find relevant chunks.",
#     "The model answers using retrieved information."
# ]
# chunks =[]
# for start in range(0,len(words),10):
#
#     chunk_words =words[start:start+10]
#     chunks.append(" ".join(chunk_words))
#
# print(chunks)

def main():
    pages = [
        "Python is a programming language.",
        "Python supports functions and classes.",
        "RAG retrieves information from documents.",
        "Documents are split into chunks.",
        "Embeddings help find relevant chunks.",
        "The model answers using retrieved information.",
    ]

    # 1. Combine pages into one string.
    document = "\n\n".join(pages)
    print("DOCUMENT:")
    print(document)

    # 2. Split the string into a list of words.
    words = document.split()
    print("\nWORDS:")
    print(words)

    # 3. Take 10 words at a time.
    chunk_size = 10
    chunks = []

    for start in range(0, len(words), chunk_size):
        chunk_words = words[start:start + chunk_size]
        chunk = " ".join(chunk_words)
        chunks.append(chunk)

    print("\nCHUNKS:")
    for number, chunk in enumerate(chunks, start=1):
        print(f"Chunk {number}: {chunk}")


if __name__ == "__main__":
    main()
