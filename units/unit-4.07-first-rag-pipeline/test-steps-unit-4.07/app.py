"""Ask with proof: a RAG app that shows every layer, from the raw file to a verified answer.

Run from the repo root:
    .venv/bin/streamlit run units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/app.py

How Streamlit works: it re-runs this WHOLE file from top to bottom on every click.
Anything that must survive a click is kept in st.session_state (a dict per browser tab).

Layout:
    sidebar   documents (upload or sample), chunk settings, answer mode
    tabs      Start here | Layers | Ask | Map of meaning | To production
Every layer reads its data from the real pipeline (pipeline.py) or the real database.
Nothing on screen is mocked.
"""

import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import step4_chunk  # noqa: E402
from pipeline import ask, ingest, new_session_id, session_dir  # noqa: E402
from step1_scan import SUPPORTED  # noqa: E402
from step2_load import load_file  # noqa: E402
from step3_clean import LIGATURES, clean  # noqa: E402
from step5_embed import MODEL_NAME, embed  # noqa: E402
from step6_store import open_collection  # noqa: E402
from step9_answer import ask_openai, default_model  # noqa: E402
from step10_verify import main_words, split_sentences  # noqa: E402
from steplog import new_log  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SAMPLE_FILES = [
    ROOT / "tests" / "fixtures" / "sample_policy.md",
    ROOT / "tests" / "fixtures" / "sample_financial.md",
    ROOT / "tests" / "fixtures" / "sample_messy.md",  # has ligatures, odd spaces and blank-line runs on purpose
]
MAX_QUESTIONS = 25  # a per-session cap, so a public demo cannot create a surprise bill

EXAMPLE_QUESTIONS = [
    ("Answerable", "What is the hotel limit in London?"),
    ("Answerable", "Does business class need approval?"),
    ("Answerable (needs the finance sample)", "How much did revenue grow in 2025?"),
    ("Answerable (needs the messy sample)", "How much is the home office stipend?"),
    ("Trap: not in the documents", "What is the parental leave policy?"),
]

STEP_INFO = {
    "Load": ("step2_load.py", "Reads each file into text plus labels (file, type, page). A PDF gives one document per page.", "Empty text usually means a scanned PDF with no text layer."),
    "Clean": ("step3_clean.py", "Fixes ligatures, odd spaces and runs of blank lines. It never touches headings or single line breaks.", "If text is missing later, check this step did not remove it."),
    "Chunk": ("step4_chunk.py", "Cuts at Markdown headings first, then into pieces of about the chunk size, with overlap.", "An answer cut in half means the chunk is too small or the overlap too low."),
    "Embed": ("step5_embed.py", "Turns each chunk into 384 numbers. Similar meaning gives similar numbers.", "Wrong matches for non-English text: this model is English-only."),
    "Store": ("step6_store.py", "Saves chunk, vector and labels in Chroma. Deletes old chunks of changed files first. Saves the manifest last.", "Stale text after an edit means the old chunks were not deleted."),
}

# Which loader reads which file type (mirrors step2_load.py).
LOADER_INFO = {
    "md": ("Plain text reader (Path.read_text)", "One document per file. Headings stay as Markdown, which the chunker uses later."),
    "txt": ("Plain text reader (Path.read_text)", "One document per file."),
    "pdf": ("pypdf PdfReader", "One document per page, labelled with the page number. A scanned page gives empty text (no OCR here)."),
    "docx": ("docx2txt", "One document per file. Tables and images are flattened or dropped."),
}


# Make invisible characters visible, so a viewer can see what cleaning fixes.
def show_hidden(text):
    text = text.replace("\u00a0", "[nbsp]")
    text = text.replace("\t", "[tab]")
    for ligature in LIGATURES:
        text = text.replace(ligature, "[" + ligature + "]")
    text = re.sub(r" {2,}", lambda match: "[" + str(len(match.group(0))) + " spaces]", text)
    lines = text.split("\n")
    return "\n".join(line + "¶" for line in lines)  # ¶ marks each line end, so blank-line runs show up


# One row per cleaning rule: how many times it fired in this text.
def cleaning_counts(raw_text):
    ligatures = 0
    for ligature in LIGATURES:
        ligatures = ligatures + raw_text.count(ligature)
    no_nbsp = raw_text.replace("\u00a0", " ")
    return [
        {"rule": "Ligature (fi, fl, ...) -> plain letters", "times": ligatures},
        {"rule": "Non-breaking space -> normal space", "times": raw_text.count("\u00a0")},
        {"rule": "Runs of spaces or tabs -> one space", "times": len(re.findall(r"[ \t]{2,}|\t", no_nbsp))},
        {"rule": "3+ blank lines -> one blank line", "times": len(re.findall(r"\n{3,}", raw_text))},
    ]


def flow(input_text, output_text):
    st.markdown(f"**In:** {input_text}  \n**Out:** {output_text}")


PIPELINE_DOT = """
digraph G {
  rankdir=LR; nodesep=0.25; ranksep=0.35;
  node [shape=box, style="rounded,filled", fillcolor="#eef2ff", color="#6366f1", fontname="Helvetica", fontsize=11];
  edge [color="#6b7280"];
  Upload -> Scan -> Load -> Clean -> Chunk -> Embed -> Store;
  Question [fillcolor="#ecfdf5", color="#10b981"];
  Retrieve [fillcolor="#ecfdf5", color="#10b981"];
  Prompt [fillcolor="#ecfdf5", color="#10b981"];
  Answer [fillcolor="#ecfdf5", color="#10b981"];
  Verify [fillcolor="#fef3c7", color="#f59e0b"];
  Question -> Retrieve -> Prompt -> Answer -> Verify;
  Store -> Retrieve [style=dashed, label=" nearest chunks", fontsize=9];
}
"""

st.set_page_config(page_title="Ask with proof", layout="wide")

# ---------- one session per browser tab ----------
if "session_id" not in st.session_state:
    st.session_state.session_id = new_session_id()
    st.session_state.chat = []          # one dict per question and answer
    st.session_state.ingests = []       # records of every ingest run
    st.session_state.last_question = None
    st.session_state.pending = None     # a question chosen with an example button

FILE_TYPES = []
for extension in sorted(SUPPORTED):
    FILE_TYPES.append(extension.lstrip("."))


def open_session(session_id):
    folder = session_dir(session_id)
    return folder, folder / "uploads", open_collection(folder / "chroma")


folder, uploads, collection = open_session(st.session_state.session_id)


# ---------- helpers ----------
def run_ingest(target_folder, chunk_size, overlap):
    # step4_chunk keeps its settings in module-level variables, like Java static fields.
    step4_chunk.CHUNK_SIZE = chunk_size
    step4_chunk.CHUNK_OVERLAP = overlap
    log = new_log(target_folder / "log.jsonl")
    ingest(target_folder, log)
    st.session_state.ingests.append({"records": log["records"], "chunk_size": chunk_size, "overlap": overlap})


# Retrieval-only mode: no model is called. From the best passage we quote the two sentences
# that share the most main words with the question, and cite them. Because it quotes, the
# verify step will always pass. Use a real model to see verify catch mistakes.
def quote_best_passage(instructions, user_text, model):
    start = user_text.index("[1] (")
    body_start = user_text.index("\n", start) + 1
    end = user_text.find("\n\n[2]", body_start)
    if end == -1:
        end = user_text.index("\n\nQuestion:", body_start)
    passage = user_text[body_start:end]
    question = user_text[user_text.index("Question:") + len("Question:"):]

    # Drop heading lines ("### 1.2 Hotels") and table rows, then cut into sentences.
    body_lines = []
    for line in passage.split("\n"):
        if not line.strip().startswith("#") and not line.strip().startswith("|"):
            body_lines.append(line)
    sentences = split_sentences("\n".join(body_lines))

    question_words = main_words(question)
    scored = []
    for position, sentence in enumerate(sentences):
        overlap = len(main_words(sentence) & question_words)
        scored.append((overlap, position, sentence))
    scored.sort(key=lambda item: (-item[0], item[1]))  # most overlap first, then document order

    best = sorted(scored[:2], key=lambda item: item[1])  # show the chosen ones in document order
    quoted = []
    for overlap, position, sentence in best:
        quoted.append(sentence.rstrip(".") + " [1].")
    if len(quoted) == 0:
        return passage.strip()[:200] + " [1].", {"input_tokens": 0, "output_tokens": 0}
    return " ".join(quoted), {"input_tokens": 0, "output_tokens": 0}


def stored_rows():
    return collection.get(include=["documents", "metadatas", "embeddings"])


def file_names(rows):
    names = set()
    for meta in rows["metadatas"]:
        names.add(meta["doc_key"])
    return sorted(names)


def key_is_set():
    return os.environ.get("OPENAI_API_KEY", "") != ""


# ---------- sidebar ----------
with st.sidebar:
    st.title("Ask with proof")
    st.caption(f"Session `{st.session_state.session_id}`")

    st.subheader("1. Documents")
    files = st.file_uploader("Upload", type=FILE_TYPES, accept_multiple_files=True)
    chunk_size = st.slider("Chunk size (characters)", 200, 1500, 800, 50)
    overlap = st.slider("Chunk overlap (characters)", 0, 300, 100, 25)
    settings_ok = overlap < chunk_size

    if st.button("Save and ingest", type="primary", disabled=not files or not settings_ok):
        for f in files:
            (uploads / Path(f.name).name).write_bytes(f.getbuffer())  # .name drops any folder part
        run_ingest(folder, chunk_size, overlap)
        st.rerun()

    if st.button("Load sample documents"):
        for sample in SAMPLE_FILES:
            shutil.copy2(sample, uploads / sample.name)
        run_ingest(folder, chunk_size, overlap)
        st.rerun()

    # A rebuild starts a NEW session with the same files, because chunk settings only apply
    # to files that are processed. An unchanged file is skipped by step 1.
    if st.button("Rebuild with these settings", disabled=collection.count() == 0 or not settings_ok):
        new_id = new_session_id()
        new_folder = session_dir(new_id)
        for old_file in uploads.iterdir():
            if old_file.is_file():
                shutil.copy2(old_file, new_folder / "uploads" / old_file.name)
        run_ingest(new_folder, chunk_size, overlap)
        st.session_state.session_id = new_id
        st.session_state.chat = []
        st.session_state.last_question = None
        st.rerun()

    st.subheader("2. Answering")
    mode = st.radio("Answer mode", ["Retrieval only (free)", "OpenAI model"])
    model = default_model()
    if mode == "OpenAI model":
        model = st.text_input("Model name", value=default_model())
        if key_is_set():
            st.caption("OPENAI_API_KEY found in .env (never shown).")
        else:
            st.warning("OPENAI_API_KEY not found in .env.")
    top_k = st.slider("Passages to retrieve (top_k)", 1, 10, 3)
    floor = st.slider("Score floor", 0.0, 1.0, 0.30, 0.05)

    if st.button("New session"):
        st.session_state.session_id = new_session_id()
        st.session_state.chat = []
        st.session_state.ingests = []
        st.session_state.last_question = None
        st.rerun()

    st.caption(f"Questions used: {len(st.session_state.chat)} of {MAX_QUESTIONS}")

tab_start, tab_layers, tab_ask, tab_map, tab_prod = st.tabs(
    ["Start here", "Layers", "Ask", "Map of meaning", "To production"]
)

# =====================================================================================
# START HERE
# =====================================================================================
with tab_start:
    st.header("Ask your documents. See the proof.")
    left, right = st.columns([3, 2])
    with left:
        st.markdown(
            """
**The problem.** Policies, contracts and reports are long. People skip them, guess, or ask a
colleague. A normal chatbot answers confidently from memory, and nobody can tell when it is
wrong.

**What this app does.** You give it your own documents. You ask a question. It finds the
passages that matter, answers **only** from them, and shows **where every sentence came from**.
When the documents do not contain the answer, it says so.

**Why it is different.** Most demos show a chat box. This one shows every layer behind it:
what was read, what was cleaned, how it was cut, how the meaning was stored, what was found,
what the model was actually sent, and whether each cited sentence really matches its source.
            """
        )
    with right:
        st.subheader("Try it in 30 seconds")
        st.markdown(
            """
1. In the sidebar, click **Load sample documents**.
2. Open the **Layers** tab and walk through Load, Clean, Chunk, Embed, Store.
3. Open **Ask** and click the trap question. It should say it cannot find the answer.
4. Open **Map of meaning** to see your question land next to the passages it matched.
            """
        )

    st.graphviz_chart(PIPELINE_DOT, width="stretch")
    st.caption("Blue: ingest (once per file). Green: ask (every question). Amber: Unit 4.8, proof.")

    st.subheader("The steps")
    st.table(pd.DataFrame([
        {"#": 1, "Step": "Scan", "What happens": "Fingerprint each file, compare with last run: new, updated, unchanged, deleted"},
        {"#": 2, "Step": "Load", "What happens": "Read text and labels (file, type, page or section)"},
        {"#": 3, "Step": "Clean", "What happens": "Fix ligatures, odd spaces and blank lines, keep structure"},
        {"#": 4, "Step": "Chunk", "What happens": "Cut at headings, then into passages with overlap"},
        {"#": 5, "Step": "Embed", "What happens": "Each passage becomes 384 numbers that capture meaning"},
        {"#": 6, "Step": "Store", "What happens": "Chroma keeps text, numbers and labels. Old chunks of changed files are deleted first"},
        {"#": 7, "Step": "Retrieve", "What happens": "Embed the question, find the nearest passages, score each"},
        {"#": 8, "Step": "Prompt", "What happens": "Below the score floor: stop. Otherwise send the model only those passages"},
        {"#": 9, "Step": "Answer", "What happens": "The model answers with a [n] after every sentence"},
        {"#": 10, "Step": "Verify", "What happens": "Check each sentence against the passage it cites. Keep the model's own notes apart"},
    ]).set_index("#"))

# =====================================================================================
# LAYERS
# =====================================================================================
with tab_layers:
    rows = stored_rows()
    names = file_names(rows)

    if len(names) == 0:
        st.info("Nothing ingested yet. Load the sample documents or upload a file in the sidebar.")
    else:
        # Summary of the last ingest, straight from the pipeline's log.
        last = st.session_state.ingests[-1] if st.session_state.ingests else None
        if last:
            scan = last["records"][0]["details"]
            st.caption(
                f"Last ingest. Step 1 scan: new {scan['new']}, updated {scan['updated']}, "
                f"unchanged {scan['unchanged']}, deleted {scan['deleted']}. "
                f"Settings: chunk size {last['chunk_size']}, overlap {last['overlap']}."
            )

        chosen = st.selectbox("File", names)
        sub_load, sub_clean, sub_chunk, sub_embed, sub_store = st.tabs(
            ["2 Load", "3 Clean", "4 Chunk", "5 Embed", "6 Store"]
        )

        def explain(layer):
            code, what, wrong = STEP_INFO[layer]
            st.markdown(f"**Code:** `{code}`  \n**What happens:** {what}  \n**If it goes wrong:** {wrong}")
            st.divider()

        raw_docs = load_file(uploads / chosen)
        clean_docs = clean(raw_docs)

        with sub_load:
            explain("Load")
            loader_name, loader_note = LOADER_INFO.get(raw_docs[0]["meta"]["doc_type"], ("unknown", ""))
            total_chars = 0
            for doc in raw_docs:
                total_chars = total_chars + len(doc["text"])
            flow(f"the file `{chosen}`", f"{len(raw_docs)} document(s), {total_chars} characters, each with labels")
            st.info(f"**Loader used:** {loader_name}. {loader_note}")
            if len(raw_docs) > 1:
                load_pick = st.selectbox("Document (page)", range(len(raw_docs)), format_func=lambda i: f"{i + 1} of {len(raw_docs)}", key="load_pick")
            else:
                load_pick = 0
            st.write("**Labels (metadata)** travel with the text all the way to the answer:")
            st.json(raw_docs[load_pick]["meta"])
            st.write("**Full text as loaded** (nothing cleaned yet):")
            st.text_area("Loaded text", raw_docs[load_pick]["text"], height=320, disabled=True, label_visibility="collapsed", key=f"load_text_{chosen}_{load_pick}")

        with sub_clean:
            explain("Clean")
            before = 0
            after = 0
            for index in range(len(raw_docs)):
                before = before + len(raw_docs[index]["text"])
                after = after + len(clean_docs[index]["text"])
            flow(f"{len(raw_docs)} loaded document(s), {before} characters", f"the same documents, {after} characters")
            c1, c2, c3 = st.columns(3)
            c1.metric("Characters before", before)
            c2.metric("Characters after", after)
            c3.metric("Removed", before - after)

            if len(raw_docs) > 1:
                clean_pick = st.selectbox("Document (page)", range(len(raw_docs)), format_func=lambda i: f"{i + 1} of {len(raw_docs)}", key="clean_pick")
            else:
                clean_pick = 0
            raw_text = raw_docs[clean_pick]["text"]
            clean_text_value = clean_docs[clean_pick]["text"]

            st.write("**What the rules did on this document:**")
            st.dataframe(pd.DataFrame(cleaning_counts(raw_text)), hide_index=True, width="stretch")

            reveal = st.toggle("Show hidden characters", value=True, key="reveal_hidden")
            if reveal:
                left_text = show_hidden(raw_text)
                right_text = show_hidden(clean_text_value)
                st.caption("[nbsp], [tab], [ﬁ] and [3 spaces] are the hidden characters. ¶ marks the end of a line.")
            else:
                left_text = raw_text
                right_text = clean_text_value
            left_col, right_col = st.columns(2)
            left_col.write("**Before (as loaded)**")
            left_col.text_area("Before", left_text, height=360, disabled=True, label_visibility="collapsed", key=f"before_{chosen}_{clean_pick}_{reveal}")
            right_col.write("**After (cleaned)**")
            right_col.text_area("After", right_text, height=360, disabled=True, label_visibility="collapsed", key=f"after_{chosen}_{clean_pick}_{reveal}")
            if raw_text == clean_text_value:
                st.success("This document was already clean. Cleaning removes noise only. Load the messy sample to see it work.")

            changed = []
            raw_lines = raw_text.split("\n")
            clean_lines = clean_text_value.split("\n")
            for number in range(min(len(raw_lines), len(clean_lines))):
                if raw_lines[number] != clean_lines[number]:
                    changed.append({"line": number, "before": repr(raw_lines[number]), "after": repr(clean_lines[number])})
            if changed:
                with st.expander(f"Line-by-line changes ({len(changed)})"):
                    st.dataframe(pd.DataFrame(changed[:30]), hide_index=True, width="stretch")

        file_rows = []
        for number, meta in enumerate(rows["metadatas"]):
            if meta["doc_key"] == chosen:
                file_rows.append((meta["chunk_index"], number))
        file_rows.sort()

        with sub_chunk:
            explain("Chunk")
            flow(f"the cleaned text of `{chosen}` ({after} characters)", f"{len(file_rows)} chunks, each with its section label")
            sizes = []
            table = []
            for chunk_index, number in file_rows:
                text = rows["documents"][number]
                sizes.append(len(text))
                table.append({
                    "chunk": rows["ids"][number],
                    "section": rows["metadatas"][number].get("section", ""),
                    "characters": len(text),
                    "starts with": text[:70].replace("\n", " "),
                })
            c1, c2, c3 = st.columns(3)
            c1.metric("Chunks", len(sizes))
            c2.metric("Shortest / longest", f"{min(sizes)} / {max(sizes)}")
            c3.metric("Average", sum(sizes) // len(sizes))
            st.bar_chart(pd.DataFrame({"characters": sizes}))
            st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")

            st.write("**Read one chunk in full** (this exact text is what gets embedded and later sent to the model):")
            chunk_ids = []
            for chunk_index, number in file_rows:
                chunk_ids.append(rows["ids"][number])
            chunk_choice = st.selectbox("Chunk", range(len(chunk_ids)), format_func=lambda i: chunk_ids[i], key=f"chunk_pick_{chosen}")
            st.text_area("Chunk text", rows["documents"][file_rows[chunk_choice][1]], height=180, disabled=True, label_visibility="collapsed", key=f"chunk_text_{chosen}_{chunk_choice}")
            st.json(rows["metadatas"][file_rows[chunk_choice][1]])

            if len(file_rows) > 1:
                st.write("**Overlap.** The end of one chunk is repeated at the start of the next, so a sentence cut in half still appears whole somewhere.")
                pick = st.number_input("Show the join between chunk N-1 and chunk N", 1, len(file_rows) - 1, 1)
                previous_text = rows["documents"][file_rows[pick - 1][1]]
                this_text = rows["documents"][file_rows[pick][1]]
                st.code("end of previous:  " + repr(previous_text[-90:]) + "\nstart of this:    " + repr(this_text[:90]), language=None)

        with sub_embed:
            explain("Embed")
            flow(f"{len(file_rows)} chunks of text from `{chosen}`", f"{len(file_rows)} vectors of {len(rows['embeddings'][file_rows[0][1]])} numbers each")
            first_vector = rows["embeddings"][file_rows[0][1]]
            c1, c2 = st.columns(2)
            c1.metric("Model", MODEL_NAME.split("/")[-1])
            c2.metric("Numbers per chunk", len(first_vector))
            st.write("First 8 of the 384 numbers for the first chunk. One number means nothing. Only the distance between two vectors means something:")
            st.code(str([round(float(x), 3) for x in first_vector[:8]]), language=None)

            st.write("**Try it.** Two sentences with the same meaning should score high, even with different words.")
            sentence_a = st.text_input("Sentence A", "Hotel stays are capped at 180 dollars per night.")
            sentence_b = st.text_input("Sentence B", "How much can I spend on accommodation?")
            sentence_c = st.text_input("Sentence C", "Photosynthesis happens in the leaves of a plant.")
            vector_a, vector_b, vector_c = embed([sentence_a, sentence_b, sentence_c])
            d1, d2 = st.columns(2)
            d1.metric("A vs B", round(float(np.dot(vector_a, vector_b)), 3))
            d2.metric("A vs C", round(float(np.dot(vector_a, vector_c)), 3))
            st.caption("1.0 is identical meaning, about 0 is unrelated.")

        with sub_store:
            explain("Store")
            flow("vectors, chunk text and labels", f"{collection.count()} rows saved in Chroma on disk, plus a manifest of file hashes")
            counts = {}
            for meta in rows["metadatas"]:
                counts[meta["doc_key"]] = counts.get(meta["doc_key"], 0) + 1
            c1, c2, c3 = st.columns(3)
            c1.metric("Chunks in database", collection.count())
            c2.metric("Files", len(counts))
            c3.metric("Distance", collection.configuration["hnsw"]["space"])
            st.write("**One stored row.** A row is four things: id, vector, text and labels. Search compares the vector. The model is sent the text.")
            number = file_rows[0][1]
            st.json({
                "id": rows["ids"][number],
                "vector": f"{len(rows['embeddings'][number])} numbers, starting {[round(float(x), 3) for x in rows['embeddings'][number][:3]]}",
                "document": rows["documents"][number][:120] + " ...",
                "metadata": rows["metadatas"][number],
            })
            st.write("Chunks per file:")
            st.bar_chart(pd.DataFrame({"chunks": counts}))

# =====================================================================================
# ASK
# =====================================================================================
STATUS_TEXT = {
    "supported": ":green[supported]",
    "unsupported": ":orange[not backed by its source]",
    "bad_citation": ":red[cites a passage that does not exist]",
    "uncited": ":gray[no citation]",
}


def show_turn(turn):
    verdict = turn["verdict"]
    st.write(turn["answer"])

    if verdict["status"] == "not_found":
        st.info("Not found in your documents. The app did not guess.")
    elif verdict["status"] == "grounded":
        st.success("Verified: every sentence is cited and matches the passage it cites.")
    else:
        st.warning("Needs review: at least one sentence is not backed by the passage it cites.")

    if verdict["claims"]:
        st.markdown("**Sentence by sentence**")
        for claim in verdict["claims"]:
            st.markdown(f"- {claim['sentence']}  \n  {STATUS_TEXT[claim['status']]}. {claim['reason']}")
    if verdict["note"] != "":
        st.info("Not from your documents (the model's own note): " + verdict["note"])

    for source in verdict["sources"]:
        with st.expander(f"Source [{source['number']}]  {source['label']}"):
            st.code(source["text"], language=None)

    with st.expander("Under the hood for this question"):
        table = []
        for rank, hit in enumerate(turn["hits"], start=1):
            table.append({
                "rank": rank,
                "score": hit["score"],
                "file": hit["meta"]["doc_key"],
                "section": hit["meta"].get("section", ""),
                "passage": hit["text"][:110].replace("\n", " "),
            })
        st.write("**Step 7. Retrieved passages**, best first. A score under the floor stops the model call.")
        if table:
            st.dataframe(
                pd.DataFrame(table), hide_index=True, width="stretch",
                column_config={"score": st.column_config.ProgressColumn("score", min_value=0.0, max_value=1.0, format="%.2f")},
            )

        prompt = turn["records"][1]["details"]
        if prompt["sent_to_llm"]:
            st.write("**Step 8. The exact text the model was sent.** It never sees vectors or scores.")
            st.code(prompt["instructions"] + "\n\n" + prompt["user_text"], language=None)
        else:
            st.write("**Step 8.** The model was not called: " + prompt["reason"])

        timings = []
        for record in turn["records"]:
            timings.append({"step": record["step"], "seconds": record["seconds"]})
        st.write("**Time per step (seconds)**")
        st.bar_chart(pd.DataFrame(timings).set_index("step"))
        answer_record = turn["records"][2]["details"]
        if "input_tokens" in answer_record:
            st.caption(f"Tokens: {answer_record['input_tokens']} in, {answer_record['output_tokens']} out. Mode: {turn['mode']}.")


with tab_ask:
    if collection.count() == 0:
        st.info("Nothing ingested yet. Load the sample documents or upload a file in the sidebar.")

    st.write("**Try one:**")
    columns = st.columns(len(EXAMPLE_QUESTIONS))
    for column, (label, example) in zip(columns, EXAMPLE_QUESTIONS):
        if column.button(example, help=label, width="stretch"):
            st.session_state.pending = example

    for turn in st.session_state.chat:
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            show_turn(turn)

    typed = st.chat_input("Ask about your documents")
    question = typed or st.session_state.pending
    st.session_state.pending = None

    if question:
        if collection.count() == 0:
            st.warning("Ingest documents first.")
        elif len(st.session_state.chat) >= MAX_QUESTIONS:
            st.error(f"Question limit reached ({MAX_QUESTIONS}). Start a new session.")
        elif mode == "OpenAI model" and (not key_is_set() or model == ""):
            st.error("OpenAI mode needs OPENAI_API_KEY in .env and a model name.")
        else:
            log = new_log(folder / "log.jsonl")
            llm = quote_best_passage
            if mode == "OpenAI model":
                llm = ask_openai
            try:
                result = ask(question, collection, log, llm, model, top_k, floor)
                st.session_state.chat.append({
                    "question": question, "answer": result["answer"], "verdict": result["verdict"],
                    "hits": result["hits"], "records": log["records"], "mode": mode,
                })
                st.session_state.last_question = {"text": question, "vector": embed([question])[0]}
            except Exception as error:  # for example a bad key or a retired model name
                st.error(f"Error: {error!r}")
            st.rerun()

# =====================================================================================
# MAP OF MEANING
# =====================================================================================
with tab_map:
    rows = stored_rows()
    if collection.count() < 3:
        st.info("Ingest documents first. The map needs at least three chunks.")
    else:
        st.write(
            "Every chunk is 384 numbers. This squeezes them into 2 so you can see them. "
            "Chunks about the same thing sit close together. Ask a question and it lands on the map too. "
            "The nearest chunks are the ones retrieval returns."
        )
        vectors = np.array(rows["embeddings"], dtype=float)
        centre = vectors.mean(axis=0)
        # PCA with plain numpy: the two directions along which the chunks vary most.
        _, _, directions = np.linalg.svd(vectors - centre, full_matrices=False)
        points = (vectors - centre) @ directions[:2].T

        data = []
        for number in range(len(points)):
            data.append({"x": points[number][0], "y": points[number][1], "group": rows["metadatas"][number]["doc_key"], "size": 60})
        if st.session_state.last_question:
            question_vector = np.array(st.session_state.last_question["vector"], dtype=float)
            question_point = (question_vector - centre) @ directions[:2].T
            data.append({"x": question_point[0], "y": question_point[1], "group": "YOUR QUESTION", "size": 400})  # big, so it stands out
            st.caption("Your last question: " + st.session_state.last_question["text"])
        st.scatter_chart(pd.DataFrame(data), x="x", y="y", color="group", size="size")
        st.caption("A 2D picture of 384 dimensions, so distances are only roughly kept.")

# =====================================================================================
# TO PRODUCTION
# =====================================================================================
with tab_prod:
    st.header("From this to production")
    st.write("What is built here, what is partly there, and what a real deployment still needs. The full list of ways a RAG app breaks is in `docs/rag-failure-modes.md`.")
    st.table(pd.DataFrame([
        {"Layer": "Change tracking", "Here": "Built", "What it does or still needs": "Hashes files, skips unchanged, replaces edited ones. Needs a database table instead of a JSON file for many users."},
        {"Layer": "Parsing", "Here": "Partial", "What it does or still needs": "Text, Markdown, Word, PDF text. Needs layout-aware parsing for tables and OCR for scans (Unit 4.3)."},
        {"Layer": "Chunking", "Here": "Built", "What it does or still needs": "Heading-aware with overlap, settings you can change. Needs table-aware chunks for reports."},
        {"Layer": "Search", "Here": "Built", "What it does or still needs": "Vector search with a score floor. Add hybrid search and a reranker for exact codes and harder questions."},
        {"Layer": "Grounded answers", "Here": "Built", "What it does or still needs": "Answer only from passages, [n] on every sentence, not-found path."},
        {"Layer": "Proof (Unit 4.8)", "Here": "Partial", "What it does or still needs": "Checks numbers and key words against the cited passage. Needs a model-based or human check for subtle meaning changes."},
        {"Layer": "Logging", "Here": "Built", "What it does or still needs": "One record per step, written to log.jsonl. Needs a log service and alerts."},
        {"Layer": "Cost control", "Here": "Partial", "What it does or still needs": "Per-session question cap and token counts. Needs per-user budgets and rate limits."},
        {"Layer": "Evaluation", "Here": "Not built", "What it does or still needs": "A test set of questions with expected answers, recall and answer scores, run before every change (Units 4.19 to 4.21)."},
        {"Layer": "Access control", "Here": "Not built", "What it does or still needs": "Login, and a tenant filter applied in code before search (Unit 4.24)."},
        {"Layer": "Storage and deployment", "Here": "Not built", "What it does or still needs": "Local Chroma folder per session. Needs a server database, backups, a container and a hosting plan."},
    ]).set_index("Layer"))
    st.subheader("Run it yourself")
    st.code(".venv/bin/streamlit run units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/app.py", language="bash")
