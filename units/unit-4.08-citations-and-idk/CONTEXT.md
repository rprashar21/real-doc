# Unit 4.08: Citations and saying "I don't know"

- Curriculum: [Module 4, Part 1, Day 36](../../docs/curriculum.md). Builds on 4.7.
- Status: built and tested in the learning copy (`units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/`: `step8_prompt.py`, `step10_verify.py`, `pipeline.py`, `app.py`). `test_steps.py` 12 of 12. Not yet in the fuller `app/rag/` package.
- Reads: retrieved passages, the model answer.
- Does: prompt rules (cite every sentence, notes on own line), weak-match skip, per-sentence verify, verdict (grounded, needs_review, not_found).
- Writes: nothing beyond the step log.
- Open: the curriculum try-it on your own documents, OpenAI mode end to end, stronger checks for meaning flips, port to `app/rag/`.
