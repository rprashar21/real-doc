# Script: a RAG pipeline in nine steps, where it breaks, and how to fix it

Length: about 30 minutes. Audience: developers new to RAG. Voice: first person, plain, spoken.
Status: **draft for your review.** Read it aloud once, cut anything you would not say, and re-run every number on your own machine before you record. Nothing here has been checked by anyone but the author.

Cues: `[ON SCREEN]` is what the viewer sees. `[DEMO]` is something you run live. `[OPTIONAL]` is a line you can drop.

---

## Before you record

- **Keep `.env` off screen.** It holds API keys. If you must show it, show only the variable names.
- **Keep `ron.pdf` and `data/ui_sessions/` off screen.** The PDF is a resume and the sessions hold real uploads.
- **Use only the fictional documents:** `sample-rag.md` (the library guide) and `tests/fixtures/sample_policy.md` (the travel policy).
- **Set up the demo file** `units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/rag-sample-main.py`. Check `RESET = True`, `CHUNK_SIZE = 800`, `CHUNK_OVERLAP = 100`, and that `OPENAI_MODEL` is in `.env`. Run it once before the take, so the model is cached.
- **Do not quote a price.** None was verified.
- **Check the numbers.** The table below is from earlier test runs on one laptop. Your screen may show slightly different values.

| Number | Value |
|---|---|
| Embedding 10 chunks (model loaded) | 0.014 s |
| Storing 10 chunks | 0.009 s |
| One answer call to OpenAI | 2.9 s and 3.6 s (two runs) |
| Tokens per question | about 150 to 400 in, under 20 out |
| Same-meaning sentence pair | similarity 0.716. Unrelated pair 0.036 |
| `sample-rag.md` at chunk size 800, 250, 100 | 1, 4 and 12 chunks |
| Borrow question, best score | about 0.80 to 0.84 |
| "Capital of France", best score | about 0.17 |
| Sunday question, wrong chunk | 0.82. Hindi chunk ranked 10 of 12 at 0.064 |
| 87-page PDF | 277 chunks |

---

## Chapters

| Time | Chapter |
|---|---|
| 0:00 | The question that breaks the demo |
| 1:00 | What RAG is |
| 4:00 | The map: nine steps |
| 7:00 | The code, step by step |
| 17:00 | Where it is slow, costly or wrong |
| 22:00 | Business scenarios and how to zoom in |
| 28:00 | How you know a change helped |
| 29:30 | Recap |

---

## 0:00 The question that breaks the demo

[ON SCREEN: the terminal, the question "Is the library open on Sunday?", the answer "I could not find this in the uploaded documents."]

You ask your RAG app a question and it nails it. You ask a second question, and it says it cannot find the answer. The answer is sitting in the document. I can see it. Here it is, in a Hindi sentence on line six.

[ON SCREEN: the Hindi line highlighted in `sample-rag.md`]

I want to show you why that happens. Not with theory. With a small RAG pipeline I built in nine steps, running on my laptop, and a real document where it fails.

By the end you will know what each step does and what it hands to the next one. When an answer is wrong, you will know how to find the step that caused it. I will also go through the kinds of documents people build these for: policies, code docs, textbooks, financial tables, mixed-language files. For each one I will tell you what usually goes wrong and where to look.

Everything you see comes from my own test runs. Where I have not measured something, I will say so.

---

## 1:00 What RAG is

[ON SCREEN: a chat box with the question "What is our hotel limit?" and a question mark where the answer should be]

A language model knows what it was trained on, plus whatever you put in the prompt. It has never seen your company's travel policy or your library's opening hours.

So you have two options. One: paste the whole document into every prompt. That works for one short file. It gets slow and expensive as the file grows, and past a certain size it does not fit at all. Two: find the few paragraphs that matter for this one question, and send only those.

The second option is RAG. Retrieval augmented generation. You retrieve the relevant passages, you add them to the prompt, and the model answers from them.

Think of an open-book exam. You do not memorise the textbook. You learn how to find the right page fast, then you read it and answer. The model is the student. Retrieval is the index at the back of the book.

[ON SCREEN: two boxes. "Ingest: once per document" and "Ask: every question"]

There are two phases. Ingest happens once per document. Read it, cut it into pieces, turn each piece into numbers, store them. Ask happens on every question. Turn the question into numbers, find the closest pieces, send them to the model.

Those numbers are called embeddings. Hold on to that word. An embedding is a set of coordinates for meaning. Two sentences that mean the same thing land close together, even when they use different words. In a few minutes I will show you a real pair.

[OPTIONAL: If you come from Java, think of the stored pieces as rows in a table, and the search as a query that sorts by "closeness in meaning" instead of by a column value.]

---

## 4:00 The map: nine steps

[ON SCREEN: the flow diagram from the README]

```
ingest:  1 scan -> 2 load -> 3 clean -> 4 chunk -> 5 embed -> 6 store
ask:     7 retrieve -> 8 prompt -> 9 answer
```

Ingest has six steps. One, scan: which files are new or changed. Two, load: read them into text. Three, clean: remove noise. Four, chunk: cut the text into passages. Five, embed: turn each passage into numbers. Six, store: save them in a vector database.

Asking has three. Seven, retrieve: find the closest passages. Eight, prompt: decide whether to ask the model, and build the exact text it will read. Nine, answer.

Look at where the model appears. Step nine. Eight of the nine steps happen before the model sees a single word.

That is the main point of this video. When a RAG app gives a bad answer, the model is rarely the cause. Usually the right passage never reached the prompt.

So when I debug, I work backwards. Look at the answer. Then the prompt. Then the passages that were retrieved. Then the stored chunks. Then the original text. The first place where the right information is missing is the step to fix. I will use this method three times today.

---

## 7:00 The code, step by step

[ON SCREEN: `rag-sample-main.py` open in IntelliJ, split with `sample-rag.md`]

This is one Python file that runs the steps one at a time. The document is a fictional library guide I wrote. It has English, one line of Hindi, one line of Spanish, and a Python function. I mixed the content on purpose, because mixed content is where pipelines break.

I run it from IntelliJ. Each step prints what goes in and what comes out.

### Step 0: upload

[DEMO: run the file with only upload active, or point to the first block]

Upload is a file copy into a folder called `resources`. In a web app this is the upload button. The file lands in a folder, and everything after that works from the folder.

### Step 1: scan

[DEMO: show the printed plan]

Scan fingerprints every file with SHA-256. Same bytes give the same fingerprint, and one changed letter gives a completely different one. It compares the fingerprints with a small JSON file called the manifest. The manifest remembers what we stored last time.

Each file lands in one of four groups: new, updated, unchanged or deleted. The plan here says `new`, because we have stored nothing yet.

Why bother? Because re-reading and re-embedding a 500-page document when someone fixed a typo in a different file is wasted work.

One detail I care about. The manifest is saved only after the database write works. If the write crashes, the manifest stays old, and the next run tries again.

### Step 2: load

[DEMO: show the printed text and the `meta` line]

Load reads the file into text. It also attaches labels: the file name, the type, and the page number for a PDF. Those labels travel with the text through every later step. That is how an answer can say where it came from.

A PDF gives one piece of text per page. A Markdown file gives one.

### Step 3: clean

[DEMO: IntelliJ, compare `resources/sample-rag.md` with `resources/clean/sample-rag.md`]

Clean fixes small things. Special characters like the "fi" ligature, odd spaces, extra blank lines.

And this step has a bug. Look at the Python function. In the original, the lines are indented with four spaces. In the cleaned file, one space. A rule that says "many spaces become one space" flattened my code.

In Python, indentation is meaning. If a chunk of this code goes to the model, the model sees broken code.

My tests did not catch it, because my test files were prose and tables. The lesson: a cleaning rule needs test data that looks like your real documents. The fix is small. Leave the spaces at the start of a line alone.

### Step 4: chunk

[DEMO: run with chunk size 800, then 250, then 100 and overlap 50]

Why cut the text at all? Search returns pieces. A whole document is too vague to match one question. A few sentences match precisely.

The pipeline cuts in two passes. For Markdown, it first cuts at headings, so one chunk never mixes two sections. Then it cuts anything longer than the chunk size, and it prefers to cut at a blank line, then a line break, then a space.

At 800 characters, my document stays as one chunk. At 250, it becomes four. At 100, twelve.

[ON SCREEN: the overlap printout, end of one chunk beside the start of the next]

See the overlap? The end of one chunk is repeated at the start of the next. If a sentence gets cut in half, it still appears whole in one of the two.

There is a trade-off. Small chunks match precisely and lose context. Large chunks keep context and blur the match. Nobody can tell you the right size without testing. I will show how to test in a few minutes.

### Step 5: embed

[DEMO: show the similarity printout]

Embedding turns each chunk into 384 numbers. The model is small, it runs on my laptop, and there is no API call.

Here is the experiment I promised. "Members may borrow up to four books." Against "You can take out 4 books at a time." Almost no shared words. The similarity is 0.716. Now the first sentence against "Photosynthesis happens in the leaves of a plant." 0.036.

Same meaning, different words, high score. That is why this beats keyword search for many questions.

One rule. The same model must embed the chunks and the questions. Numbers from two different models cannot be compared.

### Step 6: store

[DEMO: show the schema printout and the files on disk]

Storing uses Chroma, a vector database. Each row has four parts: an id, the vector, the text, and the metadata labels. There is no fixed schema. The metadata can hold whatever keys you give it.

On disk there are two things. A SQLite file with the ids, texts and labels. And an index file that makes "find the nearest vectors" fast without comparing against every row.

One rule matters here. Delete before you add. When a file is edited, the old chunks must go. If the edited file now has fewer chunks and you only add, the old extra ones stay behind and keep showing up in answers.

### Step 7: retrieve

[DEMO: type "How many books can a member borrow?" in the console]

Now the question. I type it. The pipeline embeds it with the same model, asks the database for the three nearest chunks, and gives each a score. Score is one minus the distance. One means identical. Around 0.1 means unrelated.

The borrow question gets 0.80 on the right chunk.

Now I type "capital of France". Best score, about 0.17. And look: it still returns three results.

[ON SCREEN: highlight "3 hit(s)"]

Search always returns the nearest things, even when nothing is relevant. The score is your only warning.

### Step 8: prompt

[DEMO: show the printed instructions and passages]

Step eight makes two decisions. First: is the best score above a floor? Mine is 0.30. If not, we do not call the model at all. The answer is "I could not find this in the uploaded documents," and it costs nothing. I want to be clear that 0.30 is a guess. I have not tuned it.

Second: build the prompt. Rules for the model, then the numbered passages with their sources, then the question. The rules say: use only these passages, cite them like [1], and say "not found" if the answer is missing.

This is the most useful thing to look at when you debug. Read the prompt as if you were the model. Does it contain what you need to answer?

### Step 9: answer

[DEMO: run to the end]

One call to OpenAI, with the model name in a config file. "Members may borrow up to four books for 14 days. [1]" That [1] points back to passage one.

In my two timed runs this call took about three seconds. The prompts were around 150 to 400 tokens, and the answers under 20.

I ask for the late fee on a book ten days overdue. It says £2.50, cited to passage two. Ten days at 25 pence.

---

## 17:00 Where it is slow, costly or wrong

[ON SCREEN: two columns, "Slow or expensive" and "Wrong"]

There are two kinds of bottleneck. Slow and costly. And wrong. Let me take slow first.

### Slow and costly

I need to be careful here, because I have not run a performance test. What I have: in my small runs, embedding ten chunks took 0.014 seconds and storing them took 0.009. The OpenAI call took about three seconds, in the two runs I timed. So on small data, the model call is the biggest slice I have seen. I did not time retrieval per question, and I did not time anything on a large corpus. Treat this as a hint, not a finding.

Here is where I would expect trouble as it grows. This is reasoning from the code, not measurement.

- **Embedding at ingest.** It runs on the local machine and grows with the number of chunks. An 87-page PDF gave 277 chunks in my test. I did not time it. A big corpus will make this the long step.
- **Whole-file re-embed.** If someone edits one line in a 500-page book, every chunk of that book is embedded again. Hash each chunk and embed only the changed ones.
- **Prompt size.** More chunks and bigger chunks mean more tokens on every question. In one of my runs, passage two was filler, and I paid for it.
- **Local database.** One process, files on disk. Fine at this size. I have not tested thousands of chunks or several users.
- **My own UI.** A tab that shows stored chunks fetches every row on every click. That slows down as the collection grows.

What I would try, in order: stream the answer so the user sees text sooner, send fewer and smaller chunks, move embedding to a background job, and move to a database server when more than one person uses it.

### Wrong

Now the more important column. Here is what I actually saw fail.

**One: the language gap.** Back to the Sunday question. The only chunk that says the library is closed on Sunday is in Hindi. The English question ranked it 10th out of 12 chunks, with a score of 0.064. That is no better than "capital of France". Meanwhile the top hit scored 0.82, on a sentence that says the library opens Tuesday to Saturday. Related, but not the fact.

The model got that prompt and answered "I could not find this in the uploaded documents." That is the safe failure. It did not invent an answer. It is still a miss.

Raising the number of results does not help, because you would need ten of twelve. The fix has to change the retrieval: a multilingual embedding model, translating at ingest, or asking in several languages. And I will be honest. Earlier in this project I tried a multilingual model on romanised Hindi, and it did not fix it. So test it on your own data. Do not assume.

**Two: the clean step.** The one that flattened the code. Silent, and certain to hurt any document with code in it.

**Three: chunking that ignores structure.** A cut by size does not know what a function, a table or a rule is. In my policy file, two chunks were nothing but a 20-character heading. And any rule can end up in one chunk with its exception in the next.

**Four: noise.** Three results is not always three useful results.

**Five: the floor.** 0.30 worked on seven questions from one document. That is not evidence.

**Six, and the biggest: nothing measures quality.** I changed things and judged them by eye. I will come back to that.

---

## 22:00 Business scenarios and how to zoom in

[ON SCREEN: the work-backwards flowchart from the README]

First the method, because it works for every scenario. Pick one question that fails. Then walk backwards:

```
Wrong or missing answer
  9 answer    Did the prompt contain the right passage?
     yes -> the rules or the model are the problem
     no  -> 8 prompt: was it skipped by the floor?
            passage not there -> 7
  7 retrieve  Is the right chunk in the hits?
     low rank  -> top_k, or the embedding model fits badly
     absent    -> look for the text in ANY stored chunk
  stored chunks
     text cut or mixed -> step 4
     text missing      -> steps 2 and 3
     file missing      -> step 1
```

Fix one thing. Run the same questions again. Now the scenarios. For each: what the documents look like, what usually breaks, where to look.

[ON SCREEN: a table that fills in as you talk]

### Company policies and handbooks

Headings, numbered sections, rules with exceptions. This is the easiest case, and it is what my travel policy file is.

What breaks: a rule and its exception land in different chunks. Old versions of a policy keep answering after the new one is uploaded.

Zoom in: step 4 for the first, step 6 for the second. Cut at section boundaries, keep the section title with each chunk, and make sure edited files delete their old chunks. Always show the source in the answer, so a person can check the policy.

### Code and technical docs

Code blocks inside prose, with explanations just before them.

What breaks: a function cut in half. The sentence that explains the code ends up in a different chunk. And cleaning can wreck indentation, as you saw.

Zoom in: steps 3 and 4. Keep code blocks whole. Attach the lead-in sentence. For a real code repository, parse the code and make one chunk per function, with the file and function name as labels. I have not built that here. One more thing: the embedding model I use was trained on prose. Code search often uses a code-aware model. I have not tested that.

### Textbooks: maths and physics

Long chapters, definitions, worked examples and formulas.

What breaks: formulas. PDFs often turn equations into broken symbols when you extract the text. A definition gets separated from its worked example. I have not tested a textbook in this project, so this is what I would check first, not what I have seen.

Zoom in: step 2 first. Look at the extracted text of a page with an equation before you look at anything else. If the text is broken, no chunking fix will help. Then chunk by section, so a definition stays with its example, and keep the page number in the labels so answers can point at a page.

### Financial reports and tables

Numbers in tables, with the meaning in the header row.

What breaks: a row separated from its column names. The model then reads "4.2" and has no idea what it measures. The model can also do the arithmetic wrong.

Zoom in: step 4. Keep a table whole, or repeat the header on every group of rows. The full version of my pipeline has a table-aware chunker for this, and the simple copy does not. Check numbers against the source, and show the passage next to the answer.

### Mixed languages

This is the Sunday case.

What breaks: the question and the fact are in different languages, and the English model cannot connect them.

Zoom in: step 5. Options: a multilingual embedding model, translating at ingest, or asking in several languages. One more observation. A Hindi question against the Hindi sentence scored 0.87. That is probably shared words, and I have not tested why. Do not read it as the model understanding Hindi.

### Scanned and messy PDFs

Pages that are pictures. Repeating headers and footers.

What breaks: a scanned page has no text layer, so step two returns nothing. Headers and footers repeat in every chunk and pollute the search.

Zoom in: step 2. Look at the text before anything else. A scanned PDF needs OCR, and I have not built that here. The full version removes repeating headers and footers. The simple copy does not.

### Documents that change often

FAQs, support articles, price lists.

What breaks: old text keeps answering. Two copies of the same article both match.

Zoom in: step 1 and step 6. That is what the fingerprints and the manifest are for. Test it: edit a file, run again, and check that the old text no longer answers.

---

## 28:00 How you know a change helped

You cannot read every document. You also cannot judge a chunk size by looking at one answer. So here is what I do.

**Read a sample.** Ten random chunks from each type of document. For each one, ask: does this make sense on its own?

**Check the numbers.** The pipeline already logs the smallest, average and largest chunk. Many chunks under about 50 characters is a warning. So is a largest chunk far above your size.

**Build a question set.** Twenty to fifty real questions per document type, each with the passage that holds the answer. Include a few questions that have no answer in the documents. The Sunday question goes in as a permanent test.

**Measure one thing.** For each question, check whether the right chunk is in the top three. That is the hit rate. Change one setting, run the same questions, and compare.

**Know the limit.** With twenty questions, one question is five percent. A small gap between two settings can be noise.

This is also how you tune the 0.30 floor. Look at the best score for the answerable questions and for the unanswerable ones, and choose a number between them.

I have not built this question set yet. It is what I do next.

---

## 29:30 Recap

Four things to remember.

One. The model is the last step. Most failures happen before it.

Two. Work backwards from the wrong answer. The first step where the right information is missing is the one to fix.

Three. Change one thing, and run the same questions again.

Four. My defaults are guesses: 800 characters, a floor of 0.30, three results. They stay guesses until a question set says otherwise.

[ON SCREEN: the list of document types]

I picked a library guide and a travel policy because they are small enough to follow. If you have a document type you want me to put through this, a textbook, a table-heavy report, a code repository, tell me in the comments. I will build a question set for it and show you what breaks.

The code is linked below. [LINK]

---

## After you record: claims to double-check

- That the model call is the slowest step. It is true for my two timed runs on small data. It is not tested at scale.
- That the clean step flattens indentation in the full version of the pipeline. I only checked the simple copy.
- That a multilingual model would or would not fix the Hindi case. Not tested on this document.
- Any statement about textbooks, scanned PDFs or code repositories. These come from general knowledge, not from runs in this project.
- Prices. None are stated, and none should be unless you check them.

This script is a draft. A person should review it before it is published.
