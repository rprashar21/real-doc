# Unit 4.8: Citations and saying "I don't know"

Curriculum: Module 4, Part 1, Day 36.
Code (learning copy, `units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/`): `step8_prompt.py` (the rules sent to the model), `step10_verify.py` (the check), `pipeline.py` (calls both), `app.py` (shows the result).
Tests: `test_steps.py`, 12 of 12 pass.

Labels: **Ran** = we executed it and pasted the output. **Illustrative** = realistic example, not run here. **Not run** = still to do.

---

## What is RAG?

**RAG = Retrieval-Augmented Generation.**

**Simple definition:** RAG lets an AI answer questions from your own documents. It first looks up the relevant pages, then writes the answer using only those pages.

| Word | Meaning | What happens |
|---|---|---|
| **Retrieval** | Fetching | Search your documents for the passages most relevant to the question |
| **Augmented** | Added to | Paste those passages into the prompt next to the question |
| **Generation** | Writing | The model writes the answer, using those passages |

```
  Question --> RETRIEVE passages --> AUGMENT the prompt --> GENERATE answer + sources
```

**This unit:** makes the answer checkable, and makes the assistant say "not found" when the documents don't have it.

---

## In one sentence

**A grounded answer** is one where every sentence points to the passage it came from, a check confirms that passage really says it, and the assistant admits when nothing in the documents answers the question.

## 1. The problem

After Unit 4.7 the bot answers. Nobody can tell whether the answer is right.

- It may state a number that is not in the documents.
- It may attach `[1]` to a sentence that passage never says. A citation by itself is not proof.
- It may answer a question the documents never cover, from memory.
- It may mix document facts and its own knowledge in one sentence.

**By the end you will** have an answer where each sentence is cited, each citation is checked, unknown questions get "not found", and the model's own additions sit on a labelled line.

## 2. ELI5

A student writes an essay and must put a footnote on every sentence.

- Footnote 1: "page 12 of the handbook".
- The teacher then **opens page 12** and checks the sentence is really there. A footnote that points to the wrong page, or a number that doesn't match, gets flagged.
- If the handbook doesn't cover the question, the student writes "the handbook doesn't say", not a guess.
- Anything the student adds from their own head goes in a separate box marked "my own note".

That teacher is `step10_verify.py`.

## 3. The five ideas (from the curriculum)

| Idea | In our code |
|---|---|
| Answer from the evidence | Prompt says "Use ONLY the numbered passages" (`step8_prompt.py`) |
| Cite your sources | Prompt says end every sentence with `[1]`, `[2]`. The passage label shows file and section or page |
| A citation isn't proof | `step10_verify.py` checks numbers and main words against the cited passage |
| Say when it isn't there | Weak match skips the model. Model can also reply the exact `NOT_FOUND` text |
| Keep evidence and note apart | Model's own additions go on a last line starting `Note (not from the documents):` |

## 4. How it works

```
  question
     |
     v
  retrieve top passages  --best score below floor?--> "I could not find this ..."  (no model call)
     |
     v
  prompt: numbered passages + rules (cite every sentence, notes on own line)
     |
     v
  model answer:  "Hotels are capped at 180 dollars [1]."
     |
     v
  VERIFY each sentence, checks in this order      status if it fails
     1. has a [n] citation?                       uncited
     2. that passage was really sent?             bad_citation
     3. every number is in that passage?          unsupported
     4. at least half the main words are there?   unsupported
     all pass                                     supported
     |
     v
  verdict: grounded | needs_review | not_found
```

`SUPPORT_SHARE = 0.5`: at least half of a sentence's main words must appear in the cited passage.

> **Python note:** `verify_answer(answer, passages)` returns a plain dict: `{status, claims, note, sources}`. You can print it and read it.

> **Java parallel:** `claims` is a `List<Map<String,Object>>`. Each claim is one checked sentence.

## 5. Inspect it (Ran)

Output of `.venv/bin/python step10_verify.py` (from the learning-copy folder). Two passages were sent: [1] the hotel rule (180 dollars) and [2] a 30-day reporting rule.

```
good, cited and correct: grounded
   supported    Hotels are reimbursed up to 180 dollars per night [1].
   supported    Reports are due within 30 days [2].
wrong number: needs_review
   unsupported  Hotels are reimbursed up to 250 dollars per night [1].   (the number 250 is not in the cited passage(s))
cites a passage that does not exist: needs_review
   bad_citation Hotels are reimbursed up to 180 dollars per night [5].   ([5] is not one of the 2 passages we sent)
evidence plus a note: grounded
   supported    Hotels are reimbursed up to 180 dollars per night [1].
   note (not from the documents): Many companies cap this by city.
model says not found: not_found
```

Read the cases like this:
- A wrong number is caught.
- A citation to a passage we never sent is caught.
- A note does not count against the answer. It is shown separately.
- "Not found" is its own verdict, not a failure.

## 6. In the app (Ran)

`app.py`, Ask tab. Each answer shows a banner (Verified, Needs review, Not found), a per-sentence status, the note kept apart, and the source passages.

- **Trap question** "What is the parental leave policy?" on the sample files returned **Not found** (headless app test).
- **Answerable question** "What is the hotel limit in London?" returned **Verified**, quoting both the 180 and 260 dollar sentences.
- In **Retrieval only** mode no model runs. The app quotes the best sentences, so verification always passes. To see verify catch a mistake, use the OpenAI mode.

## 7. How production RAG apps use this (Illustrative)

| Use case | Why citations and "not found" matter |
|---|---|
| HR or policy bot | An employee acts on the answer. A wrong cap costs money |
| Legal or contract search | The reader needs the clause to read, not a summary |
| Support bot | A wrong fix is worse than "I'll hand this to a person" |
| Finance Q&A | Numbers must match the report |

Pattern: show the source next to every claim, let the user click through, and route "not found" to a human or a search page.

## 8. Limits of the check

- It is a **heuristic**. It checks numbers and words, not meaning. "Allowed" and "not allowed" share the same words, so a flipped meaning can pass.
- A sentence can be supported by the passage and still be the wrong answer to the question.
- A bad retrieval (the right chunk was never found) cannot be fixed here. Verify only checks what was retrieved.
- Stronger checks exist (a second model judging each claim, or a trained entailment model). They cost more and add failure modes. Unit 4.20 measures answer quality.

## 9. To production

- **Log the verdict** for every answer. A rising `needs_review` rate means retrieval or prompts got worse.
- **Tune the floor** (`score floor`, default 0.30 in the app) on your own questions. Too high: "not found" on answerable questions. Too low: the model answers from noise.
- **Decide what `needs_review` does**: show a warning, hide the answer, or send to a human.
- **Cap cost**: the app limits 25 questions per session.
- **Measure**: Unit 4.18 to 4.21 turn "looks right" into numbers.

## 10. Try it (curriculum)

> Ask three questions your documents can't answer. Then check five cited answers by opening the cited section and confirming it supports the claim.

Status: **Not run as written.** We ran one unanswerable question (parental leave) and the verify demo. The three-question and five-answer check on your own documents is still yours to do. Do it in the app: ask the trap question, then open the "Sources" expanders on answerable ones.

## 11. Explain it to someone new (60 seconds)

"A chatbot that answers from your documents can still be wrong, and it sounds sure either way. So we make it show its work. Every sentence ends with a number pointing to the passage it came from. A second step opens that passage and checks the numbers and key words are really there. If the documents don't cover the question, it says so and never calls the model. Anything the model adds from its own head goes on a separate labelled line. The check is simple, so it can miss a flipped meaning, which is why we also measure answers later."

## 12. Check yourself

1. Why isn't a citation like `[1]` proof by itself?
2. A sentence says "up to 250 dollars [1]" and passage 1 says 180. Which status, and why?
3. Why does "not found" skip the model call?
4. Why can "allowed" versus "not allowed" slip past this check?

**Coding task:** in `step10_verify.py`, change `SUPPORT_SHARE` from 0.5 to 0.9 and rerun the demo. Which cases change?

## 13. Interview Q&A

**How do you stop a RAG bot from making things up?** Restrict it to retrieved passages in the prompt, require a citation on every sentence, skip the model when retrieval is weak, and verify each citation.

**Is a citation enough?** No. The model can cite a passage that doesn't say the claim. Check that the cited text supports it.

**How do you verify a claim?** Cheap: numbers and key words appear in the cited passage. Stronger: a second model or an entailment model judges each claim. Stronger costs more and has its own errors.

**What should the bot do when nothing matches?** Say so plainly. A wrong answer is worse than no answer. Route to a person or a search page.

**Why separate the model's own notes?** So the reader can tell evidence from commentary.

**What are the limits of your check?** It can't catch a flipped meaning, and it can't fix retrieval that missed the right chunk.

**30-second answer:** Ground the answer in retrieved passages, cite every sentence, check each citation against its passage, return "not found" when the evidence is weak, and keep the model's own additions on a labelled line.

## Not tested

- The curriculum try-it on your own documents.
- OpenAI mode end to end (needs your key). Verify catching a real model mistake is shown only by the demo script.
- Subtle meaning flips (known gap).
- Streamlit app in the browser for a `needs_review` answer.
