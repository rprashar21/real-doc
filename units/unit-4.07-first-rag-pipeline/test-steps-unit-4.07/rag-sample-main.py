"""Run the RAG steps one at a time on one document. Run from IntelliJ (or Debug it).

STEP 0 upload: copy one document into the folder where the pipeline looks for files.
    SOURCE_FILE (your Downloads folder)  --copy-->  resources/   (next to this script)

STEP 1 scan: which files in resources/ are new, changed, unchanged or gone since last time?
    Code lives in step1_scan.py. Read it next to this file.

STEP 2 load: read the new and updated files into text, plus labels saying where it came from.
    Code lives in step2_load.py.

STEP 3 clean: remove small noise from the text (odd characters, extra spaces and blank lines).
    Code lives in step3_clean.py.
    The cleaned text is also written to resources/clean/, so you can open the original
    and the cleaned file side by side (IntelliJ: select both files > Compare Files).

STEP 4 chunk: cut each cleaned text into passages ("chunks") that are small enough to search.
    Code lives in step4_chunk.py. Change CHUNK_SIZE below to see the cutting.

STEP 5 embed: turn each chunk into a list of 384 numbers (a "vector") that captures its meaning.
    Code lives in step5_embed.py.

STEP 6 store: save chunks, vectors and labels in Chroma (a vector database), then save
    the manifest so the next run knows what is already stored. Code lives in step6_store.py.

STEP 7 retrieve: you type a question, and we find the stored chunks closest in meaning to it.
    Code lives in step7_retrieve.py. In IntelliJ, click in the Run console and type there.

STEP 8 prompt: decide whether to ask the model at all, and build the exact text it will read.
    Code lives in step8_prompt.py.

STEP 9 answer: send that text to an OpenAI model and print its answer. Costs a little.
    Code lives in step9_answer.py. Needs OPENAI_API_KEY in .env and a model name (see settings).

STEP 10 verify (Unit 4.8): a citation is a claim, not proof. Check every sentence of the answer
    against the passages we sent, keep "evidence" apart from the model's own "note", and say
    "not found" when the documents do not have the answer. Code lives in step10_verify.py.
    No extra cost: it is plain Python, no second model call.

In the Streamlit UI, "upload" is the same idea: the browser sends the file's bytes and
ui.py writes them into a session's uploads folder. Here we copy a file instead.

Each step lives in a file called step<N>_....py in this folder.
"""

import os
import shutil
import sys
from pathlib import Path

# Lets "from step1_scan import ..." find the step files that sit next to this script.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from step1_scan import load_manifest, make_plan, save_manifest, scan  # noqa: E402
from step2_load import load_files  # noqa: E402
import step4_chunk  # noqa: E402
from step3_clean import clean  # noqa: E402
from step4_chunk import chunk  # noqa: E402
from step5_embed import MODEL_NAME, embed  # noqa: E402
from step6_store import open_collection, store  # noqa: E402
from step7_retrieve import retrieve  # noqa: E402
from step8_prompt import NOT_FOUND, build_prompt, too_weak  # noqa: E402
from step9_answer import ask_openai, default_model  # noqa: E402
from step10_verify import verify_answer  # noqa: E402

# Change this to upload a different file. ONE file, not the whole folder.
SOURCE_FILE = Path("/Users/rohitprashar/Downloads/llms/sample-rag.md")

# Step 4 settings, in CHARACTERS (not words, not tokens). 800 and 100 are what the real
# pipeline uses. A document shorter than CHUNK_SIZE stays ONE chunk (yours is about 700).
# Try CHUNK_SIZE = 250 to watch it get cut. Keep CHUNK_OVERLAP smaller than CHUNK_SIZE.
CHUNK_SIZE = 100
CHUNK_OVERLAP = 50

# Step 6 stores the database and the manifest in this folder (data/ is ignored by git).
# RESET = True deletes THIS folder at the start of every run, so each run starts from
# nothing and step 1 always says "new". Set RESET = False and run twice to see
# "unchanged": the second run finds nothing to do.
RESET = True

# Step 7: how many chunks to bring back for a question.
TOP_K = 3

# Step 8: if even the BEST hit scores below this, we do not call the model.
SCORE_FLOOR = 0.30

# Step 9: True = really call OpenAI (a few cents at most). False = stop after step 8.
CALL_OPENAI = True
# Model name. Leave "" to use OPENAI_MODEL from the .env file. There is no built-in
# default, because model names get retired. The API key comes from .env (OPENAI_API_KEY)
# and is never printed.
OPENAI_MODEL_NAME = ""
DEMO_DATA = Path(__file__).resolve().parents[3] / "data" / "test_steps" / "rag-sample"

# Dot product of two lists of numbers: multiply them pairwise, then add everything up.
# For two vectors of length 1 (ours are), this IS the cosine similarity:
# 1.0 = same meaning, about 0 = unrelated. zip() walks both lists side by side.
def dot_product(vector_a, vector_b):
    total = 0.0
    for number_a, number_b in zip(vector_a, vector_b):
        total = total + number_a * number_b
    return total


if __name__ == "__main__":
    # Path(__file__).parent = the folder this script is in (like a Java File.getParentFile())
    resources_folder = Path(__file__).parent / "resources"
    resources_folder.mkdir(exist_ok=True)   # create it if it is missing

    if RESET and DEMO_DATA.exists():
        shutil.rmtree(DEMO_DATA)   # deletes only data/test_steps/rag-sample, nothing else
        print(f"RESET: deleted {DEMO_DATA}")

    if not SOURCE_FILE.is_file():
        raise SystemExit(f"File not found: {SOURCE_FILE}")

    destination = resources_folder / SOURCE_FILE.name
    shutil.copy2(SOURCE_FILE, destination)  # copy2 also keeps the file's dates
    print(f"copied  {SOURCE_FILE}")
    print(f"to      {destination}")

    print("files now in resources/:")
    for file in sorted(resources_folder.iterdir()):
        print(f"   {file.name}   {file.stat().st_size} bytes")

    # ------------------------------------------------------------------ STEP 1: scan
    print()
    print("STEP 1: scan")

    # scan() looks at every supported file (.md .txt .pdf .docx) in the folder and
    # returns a dict (a Java HashMap): {file name: fingerprint}.
    # The fingerprint is a SHA-256 hash of the file's bytes: same bytes give the same
    # fingerprint, change one letter and it becomes completely different.
    current_files = scan(resources_folder)
    print("files found now (name -> first 16 characters of the fingerprint):")
    for name, fingerprint in current_files.items():
        print(f"   {name} -> {fingerprint[:16]}")

    # The manifest is a small JSON file that remembers {name: fingerprint} from the
    # LAST successful run. It does not exist yet (we have not stored anything), so
    # load_manifest() returns an empty dict {}. Step 6 will save it.
    manifest_file = DEMO_DATA / "manifest.json"
    remembered_files = load_manifest(manifest_file)
    print("files remembered from last time:", remembered_files)

    # make_plan() compares the two dicts and sorts every file name into one group:
    #   new       in current, not in remembered      -> must be processed
    #   updated   in both, fingerprint differs        -> delete old chunks, process again
    #   unchanged in both, same fingerprint           -> skip, nothing to do
    #   deleted   in remembered, not in current       -> delete its old chunks
    # Nothing is changed here. It only decides.
    plan = make_plan(current_files, remembered_files)
    print("plan:", plan)

    # ------------------------------------------------------------------ STEP 2: load
    print()
    print("STEP 2: load")

    # Only files the plan says need work. "new" + "updated" joins two lists into one
    # (like Java's list1.addAll(list2)). Unchanged files are skipped: that is the point
    # of step 1. Deleted files have nothing to load.
    files_to_load = plan["new"] + plan["updated"]
    print("files to load:", files_to_load)

    # load_files() returns TWO things (Python can return several values at once):
    #   docs   a list of "docs". A doc is a dict: {"text": "...", "meta": {...}}
    # for each file we have metadata
    #   failed names of files that could not be read (one bad file does not stop the rest)
    # .md and .txt: one doc per file. .docx: one doc per file. .pdf: one doc PER PAGE,
    # and the page number goes into meta.
    docs, failed = load_files(resources_folder, files_to_load)
    print(f"loaded {len(docs)} doc(s), failed: {failed}")

    for doc in docs:
        # meta = the labels. They travel with the text through every later step, so an
        # answer can say which file (and page) it came from.
        print("meta:", doc["meta"])
        print(f"text ({len(doc['text'])} characters), exactly as read from the file:")
        print(doc["text"])

    # ------------------------------------------------------------------ STEP 3: clean
    print()
    print("STEP 3: clean")

    # Keep the raw text, so we can compare it with the cleaned text.
    raw_docs = docs

    # clean() returns a NEW list of docs with cleaned text. The meta is passed through.
    # What it does to each text (see step3_clean.py):
    #   - ligatures: one special character "ﬁ" becomes the two letters "fi"
    #   - non-breaking space becomes a normal space
    #   - runs of spaces or tabs become ONE space
    #   - 3 or more newlines in a row become one blank line
    #   - spaces and newlines at the very start and end are trimmed (.strip())
    docs = clean(raw_docs)

    for index in range(len(docs)):
        raw_text = raw_docs[index]["text"]
        clean_text = docs[index]["text"]
        print(f"{docs[index]['meta']['doc_key']}: {len(raw_text)} -> {len(clean_text)} characters")

        # Show only the lines that changed. repr() prints a string with its quotes, so
        # spaces and newlines are visible. split("\n") cuts the text into lines.
        raw_lines = raw_text.split("\n")
        clean_lines = clean_text.split("\n")
        for line_number in range(len(clean_lines)):
            if raw_lines[line_number] != clean_lines[line_number]:
                print(f"   line {line_number}: {repr(raw_lines[line_number])}")
                print(f"        ->   {repr(clean_lines[line_number])}")

        # The trailing newline is not a "line", so it is checked on its own.
        if raw_text.endswith("\n") and not clean_text.endswith("\n"):
            print("   trailing newline removed")

    # Write the cleaned text to resources/clean/<same file name>.
    # scan() (step 1) only looks at files directly inside resources/, so this subfolder
    # is never mistaken for an upload.
    clean_folder = resources_folder / "clean"
    clean_folder.mkdir(exist_ok=True)

    # A PDF gives one doc per page, so several docs can share one file name.
    # Collect the texts per file name first: {"report.pdf": [page1, page2, ...]}
    texts_by_file = {}
    for doc in docs:
        file_name = doc["meta"]["doc_key"]
        if file_name not in texts_by_file:
            texts_by_file[file_name] = []
        texts_by_file[file_name].append(doc["text"])

    for file_name, texts in texts_by_file.items():
        clean_file = clean_folder / file_name
        clean_file.write_text("\n\n".join(texts), encoding="utf-8")  # pages are joined by a blank line
        print(f"cleaned text written to {clean_file}")

    # ------------------------------------------------------------------ STEP 4: chunk
    print()
    print("STEP 4: chunk")

    # Why chunk at all? Search later finds the PASSAGES closest to a question, and only
    # those passages are sent to the model. A whole document is too big and too vague to
    # match one question. A chunk of a few sentences matches precisely.

    # step4_chunk.py keeps its settings in two module-level variables, like Java static
    # fields. chunk() reads them when it runs, so we can set them from here.
    step4_chunk.CHUNK_SIZE = CHUNK_SIZE
    step4_chunk.CHUNK_OVERLAP = CHUNK_OVERLAP
    print(f"settings: size {CHUNK_SIZE} characters, overlap {CHUNK_OVERLAP} characters")

    # chunk() takes the cleaned docs and returns a list of chunks. For each doc it does:
    #   a) Markdown only: cut BEFORE every line that starts with "#", "##" or "###", so a
    #      chunk never mixes two sections. This file has no such heading lines.
    #   b) Cut every piece longer than CHUNK_SIZE. The splitter tries to cut at a blank
    #      line first, then at a line break, then at a space, so paragraphs and sentences
    #      stay together when they can. A piece that already fits is left alone.
    #   c) Number the chunks of each file 0, 1, 2 ... (chunk_index) and add the
    #      section (the heading text, markdown only; empty when there is no heading).
    # A chunk is a dict like a doc: {"text": "...", "meta": {...}}. The meta is the doc's
    # meta (file name, type) plus chunk_index and section.
    chunks = chunk(docs)
    print(f"{len(chunks)} chunk(s) made from {len(docs)} doc(s)")

    for one_chunk in chunks:
        meta = one_chunk["meta"]
        print()
        print(f"--- chunk {meta['chunk_index']}  |  {len(one_chunk['text'])} characters")
        print("meta:", meta)
        print(one_chunk["text"])

    # The overlap: the END of one chunk is repeated at the START of the next, so a sentence
    # that was cut in half still appears whole in one of them.
    # (Only visible when there are two or more chunks.)
    for number in range(1, len(chunks)):
        previous_text = chunks[number - 1]["text"]
        this_text = chunks[number]["text"]
        print()
        print(f"overlap between chunk {number - 1} and chunk {number}:")
        print("   end of previous:", repr(previous_text[-60:]))
        print("   start of this:  ", repr(this_text[:60]))

    # Later (step 6) every chunk is stored under an id made of the file name and the
    # chunk_index, for example "sample-rag.md#0".

    # ------------------------------------------------------------------ STEP 5: embed
    print()
    print("STEP 5: embed")

    # An embedding model reads a text and returns a list of numbers (a vector) so that
    # texts with SIMILAR MEANING get SIMILAR numbers, even with different words.
    # "Members may borrow four books" and "you can take out 4 books" end up close.
    # The model is a small neural network that runs on this computer (no internet call,
    # no cost). Its name is below. The first call loads it, which takes a few seconds.
    print("model:", MODEL_NAME)

    # embed() takes a LIST of texts and returns a LIST of vectors, in the same order:
    # the vector at position 3 belongs to the chunk at position 3.
    chunk_texts = []
    for one_chunk in chunks:
        chunk_texts.append(one_chunk["text"])

    vectors = []
    if len(chunk_texts) > 0:
        vectors = embed(chunk_texts)
    # Nothing new to embed (for example every file is "unchanged")? Skip the details.
    if len(vectors) == 0:
        print("0 vectors: no new or updated chunks to embed")
    else:
        print(f"{len(vectors)} vector(s), {len(vectors[0])} numbers each")

        # Look at one vector. The numbers mean nothing one by one. Only the distance
        # between two vectors means something.
        print("first 5 numbers of vector 0:", [round(number, 4) for number in vectors[0][:5]])
        print("text of chunk 0:", repr(chunk_texts[0]))

        # "normalized": embed() scales every vector to length 1, so comparing two vectors is
        # just a dot product. Length = square root of (sum of each number squared).
        squares_total = dot_product(vectors[0], vectors[0])   # a vector times itself
        print("length of vector 0:", round(squares_total ** 0.5, 4), "(should be 1.0)")

        # Tiny experiment: does "similar meaning = similar numbers" hold? Three short sentences.
        # The first two say the same thing in different words. The third is unrelated.
        sentence_a = "Members may borrow up to four books."
        sentence_b = "You can take out 4 books at a time."
        sentence_c = "Photosynthesis happens in the leaves of a plant."
        vector_a, vector_b, vector_c = embed([sentence_a, sentence_b, sentence_c])
        print()
        print("similarity (1.0 = same meaning, about 0 = unrelated):")
        print("   A vs B (same idea, different words):", round(dot_product(vector_a, vector_b), 3))
        print("   A vs C (unrelated):                 ", round(dot_product(vector_a, vector_c), 3))

    # ------------------------------------------------------------------ STEP 6: store
    print()
    print("STEP 6: store")

    # Chroma is a database made for vectors. open_collection() opens (or creates) a folder
    # on disk with one "collection" called "chunks", like a table in a SQL database.
    # It measures closeness with cosine similarity, and it does NOT create vectors
    # itself: we give it the ones from step 5.
    collection = open_collection(DEMO_DATA / "chroma")
    print("chunks in the database before:", collection.count())

    # store() does two things, in this order:
    #   1. DELETE the old chunks of every "updated" and "deleted" file. An edited file may
    #      now produce fewer chunks. Without the delete, the old extra ones would stay
    #      behind and keep showing up in answers.
    #   2. UPSERT the new chunks. Upsert = insert, or replace if the id already exists
    #      (like SQL INSERT ... ON CONFLICT UPDATE). Each row holds:
    #        id          "<file name>#<chunk_index>", for example "sample-rag.md#0"
    #        vector      the 384 numbers from step 5
    #        document    the chunk text
    #        metadata    the labels (file, type, chunk_index, section)
    stored = store(collection, plan, chunks, vectors)
    print(f"stored {stored} chunk(s). chunks in the database after: {collection.count()}")

    # Save the manifest ONLY NOW, after the database write worked. If store() had crashed,
    # the manifest stays old, and the next run tries the same files again.
    # A file that failed to load in step 2 is not saved, so it is retried next time too.
    # If it already had an old entry (an updated file), that old entry is kept.
    new_manifest = {}
    for name in current_files:
        if name not in failed:
            new_manifest[name] = current_files[name]
    for name in failed:
        if name in remembered_files:
            new_manifest[name] = remembered_files[name]
    save_manifest(manifest_file, new_manifest)
    print("manifest saved:", manifest_file)

    # Read the rows back out of the database to see exactly what is stored.
    rows = collection.get(include=["documents", "metadatas", "embeddings"])
    for row_number in range(len(rows["ids"])):
        first_numbers = [round(float(number), 3) for number in rows["embeddings"][row_number][:3]]
        print()
        print(f"--- id {rows['ids'][row_number]}")
        print("   metadata:", rows["metadatas"][row_number])
        print("   vector (first 3 of 384):", first_numbers)
        print("   text:", repr(rows["documents"][row_number][:70]))

    # ---- The "schema" of the vector store ----
    # Unlike a SQL table, a Chroma collection has no column list you declare up front.
    # Every row has the same four parts, and the metadata may hold any keys:
    #
    #   id         text, unique       "sample-rag.md#0"         (upsert replaces on the same id)
    #   embedding  384 numbers        the vector from step 5    (what search compares)
    #   document   text               the chunk text            (what we send to the model)
    #   metadata   key -> value       doc_key, doc_type, chunk_index, section (page for a PDF)
    #                                 values must be text, numbers or true/false. No lists.
    print()
    print("schema of the vector store:")
    print("   collection name:  ", collection.name)
    print("   rows:             ", collection.count())
    print("   vector size:      ", len(rows["embeddings"][0]), "numbers per row")
    print("   distance measure: ", collection.configuration["hnsw"]["space"])
    print("   metadata keys used in these rows:")
    metadata_keys = set()
    for meta in rows["metadatas"]:
        for key in meta:
            metadata_keys.add(key)
    for key in sorted(metadata_keys):
        example = rows["metadatas"][0][key]
        print(f"      {key}   (example: {example!r}, type {type(example).__name__})")

    # What is on disk? Chroma keeps two things in the chroma/ folder:
    #   chroma.sqlite3     the ids, texts and metadata (a normal SQLite database file)
    #   <uuid>/*.bin       the vector index (HNSW), the structure that makes "find the
    #                      nearest vectors" fast without comparing against every row
    print("   files on disk:")
    for folder_path, subfolders, file_names in os.walk(DEMO_DATA / "chroma"):
        for file_name in sorted(file_names):
            full_path = Path(folder_path) / file_name
            print(f"      {full_path.relative_to(DEMO_DATA)}   {full_path.stat().st_size} bytes")

    # ------------------------------------------------------------------ STEP 7: retrieve
    print()
    print("STEP 7: retrieve")

    # input() stops the program and waits for you to type a line and press Enter.
    # If you just press Enter, we use the default question below.
    default_question = "How many books can a member borrow, and for how long?"
    try:
        typed = input(f"Type your question (Enter = '{default_question}'): ")
    except EOFError:   # nobody can type, for example when run from a script
        typed = ""
    question = typed.strip()
    if question == "":
        question = default_question
    print("question:", question)

    # retrieve() does three things (read step7_retrieve.py):
    #   1. embeds the QUESTION with the same model as the chunks (step 5). Vectors from
    #      different models cannot be compared.
    #   2. asks Chroma for the TOP_K stored vectors closest to the question vector
    #   3. turns each distance into a score: score = 1 - distance
    #      1.0 = same meaning, about 0.1 = unrelated.
    # It returns a list of hits, best first. A hit is a dict:
    #   {"score": 0.77, "text": "the chunk text", "meta": {...labels...}}
    # Search finds the NEAREST chunks even when none of them is a good answer, so always
    # look at the score. That is why step 8 has a minimum score.
    hits = retrieve(collection, question, TOP_K)

    print(f"{len(hits)} hit(s), best first:")
    for rank, hit in enumerate(hits, start=1):
        chunk_id = hit["meta"]["doc_key"] + "#" + str(hit["meta"]["chunk_index"])
        print()
        print(f"--- #{rank}  score {hit['score']}  ({chunk_id})")
        print(hit["text"])

    # ------------------------------------------------------------------ STEP 8: prompt
    print()
    print("STEP 8: prompt")

    # The model never sees vectors or scores. It reads ONE piece of text: instructions,
    # the numbered passages we retrieved, and the question. This step builds that text.

    # First a safety check. Search always returns the nearest chunks, even when none of
    # them is relevant ("capital of France" still returned 3 hits). If even the best hit
    # is weak, calling the model would make it guess from noise, so we skip it.
    if len(hits) > 0:
        best_score = hits[0]["score"]
    else:
        best_score = 0
    weak_match = too_weak(hits, SCORE_FLOOR)
    print(f"best score {best_score}, floor {SCORE_FLOOR}, weak match: {weak_match}")

    instructions = ""
    user_text = ""
    if weak_match:
        print("The model will NOT be called. The answer would be:", NOT_FOUND)
    else:
        # build_prompt() returns two texts:
        #   instructions  the rules for the model (answer only from the passages, cite them
        #                 like [1], say "not found" if the answer is missing)
        #   user_text     the numbered passages, then the question
        # Each passage is labelled with its source, for example "[1] (sample-rag.md)".
        instructions, user_text = build_prompt(question, hits)
        print()
        print("INSTRUCTIONS (the rules):")
        print(instructions)
        print()
        print("USER TEXT (passages and question, exactly as the model reads them):")
        print(user_text)
        print()
        print(f"size of the model input: {len(instructions) + len(user_text)} characters")

    # ------------------------------------------------------------------ STEP 9: answer
    print()
    print("STEP 9: answer")

    # Step 10 needs the answer text. It stays "" when the model is not called.
    answer_text = ""

    if weak_match:
        print("skipped: weak match (see step 8). No call, no cost.")
        answer_text = NOT_FOUND   # we answer "not found" ourselves, without the model
    elif not CALL_OPENAI:
        print("skipped: CALL_OPENAI is False.")
    else:
        # The model name comes from the setting above, or from OPENAI_MODEL in .env.
        model_name = OPENAI_MODEL_NAME
        if model_name == "":
            model_name = default_model()

        if model_name == "":
            print("skipped: no model name. Set OPENAI_MODEL_NAME above, or OPENAI_MODEL in .env.")
        else:
            print("calling model:", model_name)
            # ask_openai() sends instructions + user_text to OpenAI over the internet and
            # returns two things: the answer text, and the token counts. A token is about
            # 3 to 4 characters. Cost depends on tokens in and tokens out.
            answer_text, usage = ask_openai(instructions, user_text, model_name)
            print()
            print("ANSWER:", answer_text)
            print()
            print("tokens:", usage)

    # ------------------------------------------------------------------ STEP 10: verify
    print()
    print("STEP 10: verify")

    # A citation like [1] is only a claim. The model can cite the wrong passage, cite one
    # that does not exist, or state a number that no passage contains. verify_answer()
    # checks the answer against the SAME hits we put in the prompt (citation [1] = hits[0]).
    # It returns a dict:
    #   status   "not_found"     the documents do not have the answer, nothing to verify
    #            "grounded"      every evidence sentence is cited and backed by its passage
    #            "needs_review"  at least one sentence is uncited, mis-cited or unsupported
    #   claims   one entry per sentence: {"sentence", "cited", "status", "reason"}
    #   note     what the model added that is NOT from the documents (kept apart on purpose)
    #   sources  the passages that were cited, for a person to open and read
    # The check is a cheap heuristic (numbers and main words). See step10_verify.py.
    if answer_text == "":
        print("skipped: there is no answer to verify (the model was not called).")
    else:
        verdict = verify_answer(answer_text, hits)
        print("status:", verdict["status"])

        if verdict["status"] == "not_found":
            print("The assistant said it does not know. Good: no invented answer.")

        for claim in verdict["claims"]:
            print(f"   {claim['status']:<12} {claim['sentence']}")
            print(f"                {claim['reason']}")

        if verdict["note"] != "":
            print("NOT from the documents (the model's own note):", verdict["note"])

        if len(verdict["sources"]) > 0:
            print("sources to open and read:")
            for source in verdict["sources"]:
                print(f"   [{source['number']}] {source['label']}")
                print(f"       {source['text'][:100]!r}")
