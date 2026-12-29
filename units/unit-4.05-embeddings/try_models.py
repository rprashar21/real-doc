"""Try it (Unit 4.5): compare two embedding models on the same chunks.

From the repo root:
    .venv/bin/python units/unit-4.05-embeddings/try_models.py

Four checks, on the chunks of tests/fixtures/sample_policy.md plus sample_financial.md
(about 20 chunks, so the financial chunks act as distractors for the policy questions):
  1. speed and size  : load time, embed time, numbers per vector
  2. English quality : 10 questions in our own words, is the right chunk first?
  3. Hindi / Hinglish: 6 questions, same check (the English policy is the document)
  4. mixing models   : chunks embedded with model A, question with model B

The first run downloads the second model.
Small test: about 20 chunks, 16 questions. It shows a pattern, it is not a benchmark.
The Hindi questions are my own translations and have not been checked by a native speaker.
"""

import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.ingestion.chunking import chunk_with_tables  # noqa: E402
from app.ingestion.embeddings import embed, get_model, search  # noqa: E402
from app.ingestion.loaders import load_markdown  # noqa: E402

MODELS = {
    "MiniLM-L6 (English)": "sentence-transformers/all-MiniLM-L6-v2",
    "multilingual-MiniLM-L12": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
}

# (question, text that must appear in the right chunk's section label)
ENGLISH = [
    ("How much can I spend on a place to sleep?", "Hotels"),
    ("Can I get money back for a drink with dinner?", "Meals"),
    ("What do I do if I lose a receipt?", "Lost receipts"),
    ("How long do I have to submit my expenses?", "Claiming"),
    ("When am I allowed to rent a car?", "Rental"),
    ("Can I fly business class?", "Flights"),
    # Questions about the financial report, so the policy chunks act as distractors.
    ("How much profit did the company make in the year?", "income statement"),
    ("How much of the loan was paid back?", "Borrowings"),
    ("What dividend is the board proposing?", "Highlights"),
    ("What happens to profit if packaging gets more expensive?", "Risk factors"),
]
HINDI = [
    ("एक रात के होटल का अधिकतम खर्च कितना है?", "Hotels"),
    ("यात्रा के दौरान खाने के लिए रोज़ कितना पैसा मिलता है?", "Meals"),
    ("खर्च का दावा कितने दिन में जमा करना होता है?", "Claiming"),
    ("hotel ka ek raat ka limit kitna hai?", "Hotels"),
    ("meal allowance kitna milta hai?", "Meals"),
    ("claim kitne din ke andar submit karna hai?", "Claiming"),
]


def hit_rate(name, model_name, chunks, vectors, questions):
    """How many questions get the right chunk first? Returns (hits, list of misses)."""
    hits, misses = 0, []
    for question, expected in questions:
        score, top = search(question, chunks, vectors, top_k=1, model_name=model_name)[0]
        if expected.lower() in top.metadata["section"].lower():
            hits += 1
        else:
            misses.append((question, top.metadata["section"].split(" > ")[-1], round(score, 2)))
    return hits, misses


if __name__ == "__main__":
    fixtures = ROOT / "tests" / "fixtures"
    chunks = chunk_with_tables([load_markdown(fixtures / "sample_policy.md"),
                                load_markdown(fixtures / "sample_financial.md")])
    texts = [c.page_content for c in chunks]
    vectors = {}

    print("1. SPEED AND SIZE (this laptop, CPU, all chunks)")
    for name, model_name in MODELS.items():
        start = time.perf_counter()
        model = get_model(model_name)  # downloads on first ever use, then loads from disk
        load_seconds = time.perf_counter() - start

        start = time.perf_counter()
        vectors[name] = embed(texts, model_name)
        embed_seconds = time.perf_counter() - start

        print(f"  {name:26} load {load_seconds:5.1f}s   embed all chunks {embed_seconds:5.2f}s   "
              f"numbers per vector {vectors[name].shape[1]}   max input {model.max_seq_length} word pieces")

    for title, questions in (("2. ENGLISH QUESTIONS", ENGLISH), ("3. HINDI AND HINGLISH QUESTIONS", HINDI)):
        print(f"\n{title} (right chunk first?)")
        for name, model_name in MODELS.items():
            hits, misses = hit_rate(name, model_name, chunks, vectors[name], questions)
            print(f"  {name:26} {hits} of {len(questions)}")
            for question, got, score in misses:
                print(f"      missed: {question!r} -> got {got!r} ({score})")

    print("\n4. MIXING MODELS: chunks from one model, question from the other")
    (name_a, model_a), (name_b, model_b) = list(MODELS.items())
    for label, chunk_model, question_model in (
        ("same model, A + A", name_a, model_a),
        ("same model, B + B", name_b, model_b),
        ("MIXED: chunks A, question B", name_a, model_b),
        ("MIXED: chunks B, question A", name_b, model_a),
    ):
        hits, misses = hit_rate(label, question_model, chunks, vectors[chunk_model], ENGLISH)
        # Top-1 score for the first question, to see how the scores look.
        first = search(ENGLISH[0][0], chunks, vectors[chunk_model], top_k=1, model_name=question_model)[0][0]
        print(f"  {label:30} {hits} of {len(ENGLISH)} right   top score on question 1: {first:.2f}")
        for question, got, score in misses:
            print(f"      missed: {question!r} -> got {got!r} ({score})")

    # Same text, two models: are the vectors even similar?
    a = embed(["Hotel stays are capped at 180 dollars per night."], model_a)[0]
    b = embed(["Hotel stays are capped at 180 dollars per night."], model_b)[0]
    print(f"\n  SAME sentence, two models: similarity between its two vectors = {float(np.dot(a, b)):.2f} "
          f"(same model would give 1.00)")
