# Unit 4.7: Your first RAG pipeline

Curriculum: Module 4, Part 1, Days 34-35. Uses Units 4.2 to 4.6.
Code: `app/rag/pipeline.py`, `app/rag/generation.py`, `app/logging_utils.py`, `ui/streamlit_app.py`.
To trace the flow line by line, start with `test-steps-unit-4.07/README.md` (small learning copy with its own UI and CLI).

Labels: **Ran** = we executed it. **Illustrative** = realistic example, not run here. Check the library docs before using it.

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

**This unit:** all three words working together in one pipeline, with a log per step.

---

## 1. The problem

Units 4.2 to 4.6 were tested one at a time. Nothing yet proves they work together on a document you upload. When the bot gives a bad answer, was it the loader, the chunk, the search, the prompt or the model? Without a record per step, you guess.

**By the end you will:** run the whole path (question, passages, prompt, answer), tell the model to answer only from the passages, handle weak search results without letting the model guess, and choose how many passages to send and in what order.

## 2. Intuition

An open-book exam with a strict invigilator. The student (model) may use only the pages you hand over. If the pages do not contain the answer, the student must say "not found". If the search brought back the wrong pages, you do not even wake the student.

```
  INGEST (once per file)
  upload -> 1 scan -> 2 load -> 3 clean -> 4 chunk -> 5 embed -> 6 store
            changed?  text     tidy      passages    vectors    database

  ASK (every question)
  question -> 7 retrieve -> 8 prompt -> 9 answer
               top_k hits    exact text    model, tokens,
               + scores      sent to LLM   seconds
                  |
                  +-- best score below the floor? skip 8 and 9, answer "not found"
```

Each step runs inside `with log.step("name") as details:`. It records the seconds plus whatever the step puts in `details`, shows it in the UI, and appends one JSON line to `data/logs/<session>.jsonl`.

> **Python note:** `with ... as` runs setup, your block, then cleanup even if the block fails. Java parallel: try-with-resources. Here the cleanup writes the log record.

## 3. Put the pieces together

The curriculum describes one chain: **question, passages, prompt, answer**. Ours is that chain written as plain functions, with a log around each step, so you can see inside it.

```python
# app/rag/pipeline.py, simplified. Steps 7 to 9.
hits = search(collection, question, top_k=3)                 # 7 retrieve: [(score, chunk), ...]
instructions, user_text = build_prompt(question, hits)       # 8 prompt: the exact text sent
answer, usage = llm(instructions, user_text, model)          # 9 answer
```

Design choices, with the reason:
- **Reuse, do not rewrite.** The steps call the tested `app/ingestion/*` functions.
- **The model is passed in as a function** (`llm`). Tests pass a fake, so no test costs money.
- **No default model name.** Names get retired. Set `OPENAI_MODEL` in `.env` or type one in the sidebar.
- **One session folder per test run** (`data/ui_sessions/<id>/`). Your real database is never touched, and "New session" gives an empty one.

**The same chain in LangChain (Illustrative).** The curriculum uses LangChain. This is the shape, not our code.

```python
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

prompt = ChatPromptTemplate.from_messages([
    ("system", "Answer using ONLY the numbered passages. If they do not contain the answer, say so."),
    ("human", "Passages:\n{passages}\n\nQuestion: {question}"),
])
chain = prompt | ChatOpenAI(model="your-model") | StrOutputParser()   # prompt -> model -> text
answer = chain.invoke({"passages": passages_text, "question": question})
```

We wrote plain functions first because each step needs its own timing and counts in the log. A chain hides those.

## 4. Prompt for grounded answers

"Grounded" means every claim comes from the passages, not from what the model remembers. The prompt does four jobs:

1. **Number the passages** and label each with its file and section, so the answer can cite `[1]`.
2. **Say "use ONLY these"**, so the model does not add outside facts.
3. **Give an exact fallback sentence** for when the answer is missing, so the app can recognise it.
4. **Ask for citations** like `[1]`, so a person can check.

**Ran** (the real `build_prompt`, with two hand-written passages standing in for search hits):

```
You answer questions about company documents. Use ONLY the numbered passages provided.
If the passages do not contain the answer, reply exactly: "I could not find this in the
uploaded documents." Cite the passages you used like [1] or [2]. Keep the answer short.

Passages:

[1] (sample_policy.md, 1.2 Hotels)
Hotels: up to $260 per night in list C-9 cities, including London.

[2] (sample_policy.md, 2.1 Meals)
Meals: $75 per day.

Question: How much can I spend on a hotel per night in London?
```

Unit 4.8 builds on this: checking that a cited passage really supports the claim, and keeping evidence apart from the model's own wording.

## 5. When search comes back weak

If the best passage is unrelated, a model will often still produce a confident answer. So we stop before calling it.

```python
# app/rag/pipeline.py, simplified
best = hits[0][0] if hits else 0.0
skip = best < score_floor            # default floor 0.30, untuned
if skip:
    answer = "I could not find this in the uploaded documents."   # no model call, no cost
else:
    answer, usage = llm(instructions, user_text, model)
```

Why a floor in code and not only "say you do not know" in the prompt: the code check is free and certain. The prompt rule costs tokens and still depends on the model obeying.

**Our data (Ran):** relevant chunks scored 0.5 to 0.7. An unrelated question scored 0.09. The floor of 0.30 sits between them. It is a guess that fits two small fixtures, not a tuned value.

## 6. How many passages, in what order

- **Best first.** `search` returns hits sorted by score, and `build_prompt` numbers them in that order, so `[1]` is the strongest match. Models tend to use the start of the context more reliably than the middle (general knowledge).
- **More is not better.** Extra passages add noise, tokens and cost. In Question 1 below, ranks 2 and 3 scored 0.39 and 0.17 and still went to the model.
- **Watch the total length.** Our log records the prompt size in characters (step 8) and tokens in and out (step 9).
- **`top_k`** is the knob. The UI slider goes from 1 to 10, default 3.

**A length budget (Illustrative).** Stop adding passages once the prompt would get too long. Best passages come first, so the weakest are dropped.

```python
def pick_passages(hits, max_chars=3000):
    chosen = []
    total = 0
    for score, doc in hits:                      # already sorted best first
        size = len(doc.page_content)
        if chosen and total + size > max_chars:  # always keep at least one passage
            break
        chosen.append((score, doc))
        total += size
    return chosen
```

## 7. Inspect it (Ran)

Two fixture files (made-up policy and annual report), model `gpt-5.4-mini`, run headless with the same functions the UI calls.

**Ingest**
```
1_scan   new: sample_financial.md, sample_policy.md
2_load   2 documents
3_clean  4,927 -> 4,925 chars (2 removed)
4_chunk  19 chunks, 63 / 283 / 721 chars (min / avg / max), 3 table chunks
5_embed  19 vectors x 384, 0.99 s
6_store  19 stored, 19 in database, 0.01 s
```

**Question 1:** "How much can I spend on a hotel per night in London?"
```
7 retrieve  0.73 Hotels | 0.39 Meals | 0.17 Flights
8 prompt    sent, 1,677 characters
9 answer    "$260 per night in London [1]"   404 tokens in, 13 out, 3.6 s
```
The fixture says 260 for list C-9 cities including London. The right chunk won by a wide margin. Ranks 2 and 3 are noise that still went to the model.

**Question 2:** "What was total revenue in the annual report?" Top hits 0.59, 0.57, 0.55, all financial sections with no clear winner. Answer: "Total revenue was USD 412,300 thousand in 2025. [3]". Correct per the fixture. It cited [3], so check the citation against the log.

**Question 3:** "What is the capital of France?" Best score 0.09, below the floor. **No LLM call.** Answer: "I could not find this in the uploaded documents."

```
  Best score per question (floor = 0.30)
  Q1 hotel London     0.73  ##############################
  Q2 total revenue    0.59  ########################
  floor               0.30  ############
  Q3 capital          0.09  ###          <- skipped, no LLM call
```

**Tests (Ran):** `.venv/bin/python -m tests.rag` gives 10 of 10, using a fake LLM and temporary folders. They cover: every step logged in order, a failing step logged with its error, a weak match skips the LLM, only retrieved text reaches the model, a second ingest stores nothing, a removed file leaves no chunks.

## 8. How production RAG apps use this

The pipeline is the same everywhere. What changes is the floor, `top_k`, the filter and the prompt wording.

| Business | Question | What they tune |
|---|---|---|
| HR and policy bot | "How many leave days do I get?" | Low `top_k` (2 to 3), a floor, "not found" fallback, cite the policy section |
| Customer support | "How do I reset the device?" | Filter to the current manual, a higher `top_k` for multi-step answers |
| Legal and compliance | "Which clause covers termination?" | Prompt says "quote the clause exactly", a strict floor, show the source page |
| Sales and proposals | "What did we quote client X?" | Filter by client or date, because stale numbers are worse than no answer |
| Finance assistant | "What was Q3 revenue?" | Table chunks with headers (Unit 4.3), check numbers against the source |

**Filter by document type (Ran feature, Illustrative call).** `answer_question` accepts `doc_type`, which becomes a metadata filter in the search.

```python
result = answer_question(
    "How do I reset the device?", collection, log, ask_openai, model,
    top_k=5,            # step-by-step answers may span several chunks
    score_floor=0.40,   # stricter: support wants "not found" over a wrong fix
    doc_type="pdf",     # manuals only, ignore notes and emails
)
print(result["answer"], result["sent_to_llm"])
```

**A stricter prompt for legal (Illustrative).** Change the instructions, keep the pipeline.

```python
LEGAL_INSTRUCTIONS = (
    "Answer using ONLY the numbered passages. Quote the exact sentence that supports the answer "
    "in double quotes, then cite it like [1]. If no passage supports an answer, reply exactly: "
    "\"I could not find this in the uploaded documents.\" Do not summarise or interpret."
)
```

**What production adds on top (Illustrative checklist):** a logged run id per question so a support engineer can replay it, token and dollar cost per answer, an evaluation set (Unit 4.9), access-rights filters, and a log policy for document text.

## 9. Experiments to try in the UI (predict first)

The curriculum try-it: ask five questions with 3 passages and with 10, and compare answers, tokens and cost. **Not run yet.** Also try:

1. Ingest the same file twice. Prediction: step 1 says unchanged, step 6 stores 0.
2. Edit one line, re-upload, ingest. Which step shows the change? Are old chunks left over?
3. Raise the floor to 0.8 and re-ask Question 1. What does that say about picking a threshold?
4. Set `top_k` to 1, then 10. Compare the answer, tokens and the step 8 length.
5. Ask in Hindi against English files. Which step shows the failure?

## 10. Production gaps

- **No answer-quality evaluation yet** (Unit 4.9). We judged the three answers by eye against the fixtures.
- **Floor and `top_k` are guesses.** Tune them on a question set.
- **Logs contain document text** (the prompt step stores it). `data/` is gitignored. Treat log files as sensitive copies of the documents.
- **No login, one process.** Anyone who can open the page can upload.
- **Cost:** tokens are logged, dollars are not. We have not checked OpenAI prices.
- **PDF tables are flattened and chunks never cross page boundaries** (Unit 4.3 lab deferred).

## 11. Not tested

- The browser UI itself. We ran it only through Streamlit's `AppTest` (it loads, and a question on an empty database warns). **Uploading through the widget is unverified.**
- PDF and DOCX uploads through the UI. The headless run used two Markdown files.
- Multi-user use, large files, OpenAI prices, any model other than `gpt-5.4-mini`.
- The `top_k` 3 versus 10 comparison from the curriculum.
- The LangChain chain and `pick_passages` above are Illustrative.

## 12. Run it yourself

From the repo root:

```
.venv/bin/streamlit run ui/streamlit_app.py            # the test bench UI
.venv/bin/python -m tests.rag                          # 10 checks, fake LLM, costs nothing
```

Asking a question calls OpenAI and costs a little. Put `OPENAI_API_KEY` in `.env`. After each run, open the step logs in the UI or `data/logs/<session>.jsonl`.

## 13. Check yourself

**Design questions**
1. An answer is wrong. Which log step do you open first, and what in it tells you the cause is retrieval and not the model?
2. Why skip the LLM below the floor instead of letting the prompt say "say you do not know"?
3. Why does each session get its own manifest and collection?

**Coding task:** add a step `10_cite_check` that confirms every `[n]` in the answer is a valid passage number. Log the result. Write a test with the fake LLM returning `[7]`.

**30-second answer:** "I built the pipeline as small steps that each log inputs, counts and timing to the screen and a JSON-lines file, so a bad answer can be traced to a step. The prompt numbers the passages, says to use only them, and gives an exact fallback sentence. Retrieval below a score floor skips the model entirely. The model is injected, so tests use a fake. I have no quality metric yet, so I would build an evaluation set before tuning the floor or `top_k`."

## 14. Interview questions and answers

**Walk me through a RAG request.**
Embed the question, retrieve the nearest chunks with scores, build a prompt with numbered passages and "use only these", call the model, return the answer with citations.

**What do you do when retrieval is weak?**
Check the best score against a floor. Below it, skip the model and say "not found". A model handed irrelevant passages will often answer anyway.

**Why not rely on the prompt alone to say "I don't know"?**
The code check is free and certain. The prompt rule costs tokens and depends on the model obeying it.

**How many passages should you send, and in what order?**
Enough to cover the answer, no more. Best first, and watch the total length. More passages add noise and cost. Our default is 3. We have not yet measured 3 against 10.

**How do you find out where a bad answer came from?**
Open the log per step. Is the right chunk in the retrieved hits? If not, it is search (chunking or embedding). If yes, check the prompt text, then the model.

**Why inject the model as a function?**
Tests pass a fake with the same signature, so no test costs money, and the real model can be swapped without touching the pipeline.

**Why does each session get its own folder and collection?**
Testing never touches the real database, and "New session" gives a clean start. A real multi-user app would replace the session id with a login identity and filter every search by access rights.

**What are the risks of this setup?**
No quality metric yet, a guessed floor and `top_k`, logs that contain document text, and no login.

**How would you improve it next?**
Build an evaluation set (Unit 4.9), tune the floor and `top_k` against it, add citation checks (Unit 4.8), and log cost per answer.
