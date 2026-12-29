# Unit 4.1: When to use RAG

Curriculum: Module 4, Part 1, Day 25. No code in this unit. It is the "should we build this at all" decision, and it frames every later unit.

Status key: **Measured** = we ran it. **General knowledge** = standard practice, not tested by us.

---

## What is RAG?

**RAG = Retrieval-Augmented Generation.**

**Simple definition:** RAG lets an AI answer questions from your own documents. 
It first looks up the relevant pages, then writes the answer using only those pages.

| Word | Meaning | What happens |
|---|---|---|
| **Retrieval** | Fetching | Search your documents for the passages most relevant to the question |
| **Augmented** | Added to | Paste those passages into the prompt next to the question |
| **Generation** | Writing | The model writes the answer, using those passages |

In plain terms: a language model only knows what it saw in training. RAG is a pattern, not a model. 
Your code searches your own documents at question time, puts the best passages into the prompt, 
and asks the model to answer from them. The model is unchanged. Only its input is better.

```
  Question --> RETRIEVE passages --> AUGMENT the prompt --> GENERATE answer + sources
```

### Terms you will meet later

- **Hybrid search.** Run two searches and merge the results. Keyword search finds exact words (a clause number, a product code). Vector search finds similar meaning ("leave" matches "time off"). Each misses what the other catches.
- **Routing.** Decide per question what to do before searching. Skip retrieval if the model already knows, or pick which document collection to search. (Unit 4.13.)
- **Agentic RAG.** The model controls retrieval in a loop. It chooses what to search, reads the results, and searches again with a better query if they look weak. Plain RAG searches once, in a fixed order. Agentic RAG is more flexible, but slower, costlier and harder to debug.

---

## 1. The idea in one minute (ELI5)

An open-book exam. The model is a student who studied widely but has never seen your company's files. RAG hands the student the right pages from your books at the moment of the question, and says "answer from these pages".

```
  Question
     |
     v
  [1 SEARCH]   find the few passages most relevant to the question
     |
     v
  [2 PROMPT]   paste those passages next to the question
     |
     v
  [3 MODEL]    answer using only the passages
     |
     v
  Answer + sources
```

## 2. What RAG solves

- **Private documents.** The model never saw them in training.
- **Information that changes.** Update the documents, not the model.
- **Collections too big to send whole.** Send only the relevant passages.
- **Answers that need sources.** Each answer can point to the passage it used.

## 3. When NOT to use RAG

```
  Does the model already know enough?
     |-- yes --> just ask the model
     |
     no
     |
  Is the task only rewriting or transforming text you provide?
     |-- yes --> just send the text in the prompt
     |
     no
     |
  Does all the information fit comfortably in one prompt?
     |-- yes --> put it all in the prompt (simpler, nothing to maintain)
     |
     no
     |
  Use RAG
```

Why the last check matters: RAG adds moving parts (parsing, chunking, embeddings, a database, search tuning). Each one can fail. If a plain prompt works, those parts are pure cost.

## 4. Two kinds of failure

```
   Wrong answer
       |
       +-- Search found the WRONG passages   -> fix search (chunks, hybrid, rerank)
       |
       +-- Search found the RIGHT passages,
           but the model misused them        -> fix prompt / model / citations
```

Test them separately. If search misses the passage, no prompt can fix the answer. (Measured later in Units 4.19 and 4.20.)

## 5. Business use cases

| Business | Question | Why RAG fits | Why plain prompt would not |
|---|---|---|---|
| HR assistant | "How many leave days do I get?" | Policy lives in private PDFs | Model has never seen them |
| Support bot | "How do I reset the device?" | Manuals change every release | Model's knowledge is out of date |
| Legal team | "Which clause covers termination?" | Needs the clause quoted with a source | Needs citations a person can verify |
| Sales | "What did we quote client X?" | Thousands of documents | Too large to paste in one prompt |

Counter-example: "Rewrite this paragraph more politely." No documents are needed, so RAG adds nothing.

## 6. The try-it from the curriculum

Send a long document whole to the model with a question, and note the tokens, cost and time. That gives the baseline RAG has to beat.

**Status: not run.** We have an 87-page test PDF that would work, but we have no token, cost or time numbers yet.
We should not claim RAG is cheaper until we measure it. 
Whole-document prompts can also hit the model's size limit, which is the other half of the argument.

## 7. Interview questions and answers

**What problem does RAG solve?**
It gives a model access to information it was not trained on (private or recent) at question time, and lets answers cite their sources.

**RAG or fine-tuning?**
RAG for facts that change or need sources, because you update documents instead of retraining. 
Fine-tuning changes behaviour or style, and is a poor way to teach facts. (General knowledge.)

**When would you not use RAG?**
When the model already knows the answer, when the task only transforms text you supply, or when everything fits comfortably in one prompt.

**Why not paste the whole document into the prompt?**
It costs more per question, is slower, can exceed the size limit, and long prompts can bury the relevant part. We have not measured our own numbers yet.

**Where can a RAG system fail?**
Two places: search returns the wrong passages, or the model misuses the right ones. They need different fixes, so you measure them separately.

**What is the first thing you would check on a bad answer?**
What passages were retrieved. If they are wrong, it is a search problem. If they are right, it is a prompt or model problem.

## 8. How this connects to later units

| Idea here | Where it is built |
|---|---|
| Search step | Units 4.5 and 4.6 (embeddings, vector database) |
| Prompt and answer step | Units 4.7 and 4.8 (pipeline, citations, "I don't know") |
| Two failure kinds | Units 4.19 and 4.20 (measuring retrieval, then answers) |
| "Not every question needs retrieval" | Unit 4.13 (routing) |
