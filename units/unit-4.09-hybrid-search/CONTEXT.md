# Unit 4.09: Keyword and hybrid search

- Curriculum: [Module 4, Part 2, Day 37](../../docs/curriculum.md). Uses 4.5 to 4.7.
- Status: stages 1 and 2 done (`notes.md`, `try_hybrid.py` ran). Stage 3 (learning-copy step plus app search-mode switch) not started.
- Reads: chunk text and vectors; `try_hybrid.py` builds its own index from `tests/fixtures` in a temporary folder.
- Does: BM25 keyword search (`rank-bm25`), merge with meaning search by reciprocal rank fusion (k = 60).
- Scripts: `try_hybrid.py` (5 questions, 30 chunks) and `try_example.py` (5 docs, a lookalike code fools meaning search, hybrid fixes it).
- Result (ran, 30 chunks, 5 questions): hybrid fixed one code question (rank 3 to 1), tied on three, and moved the right chunk from 1 to 2 on one paraphrase.
- Writes: nothing.
- Open: larger test set, BM25 kept in sync with Chroma, weighted hybrid, app switch.
