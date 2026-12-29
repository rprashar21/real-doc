"""Simple Streamlit UI for the learning copy: upload, ask, and see every step.

Run from the repo root:
    .venv/bin/streamlit run units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/ui.py

    - Default address: http://localhost:8501  (if busy, Streamlit prints the real one)
    - Another port:    add  --server.port 8600
    - Debugging:       add  --server.headless true --server.fileWatcherType none
                       and start it from the IDE debugger (see README.md).
    - Stop:            Ctrl+C in the terminal that started it.

How Streamlit works: it re-runs this WHOLE file from top to bottom on every click.
Anything that must survive a click is kept in st.session_state (a dict per browser tab).
The "Save and ingest" button below does exactly what run_cli.py does:
    write the uploaded files -> new_log -> ingest(...) -> show the log.
The terminal that runs Streamlit also prints one line per step.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

from pipeline import ask, ingest, new_session_id, session_dir  # noqa: E402
from step1_scan import SUPPORTED  # noqa: E402
from step6_store import open_collection  # noqa: E402
from step9_answer import ask_openai, default_model  # noqa: E402
from steplog import new_log  # noqa: E402

# One sentence per step, shown inside each log panel. Long version: README.md.
STEP_INFO = {
    "1_scan": ("step1_scan.py", "Fingerprints each file and compares with manifest.json: new, updated, unchanged, deleted.", "File not listed: its extension is not in SUPPORTED. 'unchanged' when you expected work: the manifest already has it."),
    "2_load": ("step2_load.py", "Reads new and updated files into text plus labels. A PDF gives one doc per page.", "Empty text: a scanned PDF has no text layer. A file in 'failed': read the error in the terminal."),
    "3_clean": ("step3_clean.py", "Fixes ligatures and extra spaces.", "Text missing later: check this step did not remove it."),
    "4_chunk": ("step4_chunk.py", "Cuts text into about 800-character passages with 100 overlap.", "An answer cut in half: change CHUNK_SIZE or CHUNK_OVERLAP. Read the chunks in 'What is stored'."),
    "5_embed": ("step5_embed.py", "Turns each chunk into 384 numbers.", "Wrong matches for non-English questions: this model is English-only."),
    "6_store": ("step6_store.py", "Deletes old chunks of changed files, then upserts the new ones into Chroma. Saves the manifest last.", "Stale text after an edit: the file was not re-ingested or the delete did not run."),
    "7_retrieve": ("step7_retrieve.py", "Embeds the question and returns the nearest chunks with scores.", "Right chunk missing: the fault is in steps 2 to 5, not the model."),
    "8_prompt": ("step8_prompt.py", "Skips the model if the best score is under the floor. Otherwise builds the exact prompt.", "Good answers refused: lower the floor. Noise in the prompt: lower top_k."),
    "9_answer": ("step9_answer.py", "Sends the prompt to OpenAI and returns the answer and token counts.", "Error: check OPENAI_API_KEY in .env and the model name."),
}

st.set_page_config(page_title="RAG steps (learning copy)", layout="wide")

# File types for the uploader and the filter: ".md" -> "md"
FILE_TYPES = []
for extension in sorted(SUPPORTED):
    FILE_TYPES.append(extension.lstrip("."))

# ---------- one session per browser tab ----------
if "session_id" not in st.session_state:
    st.session_state.session_id = new_session_id()
    st.session_state.chat = []      # list of {"question", "answer", "records"}
    st.session_state.ingests = []   # one list of records per "Save and ingest" click

folder = session_dir(st.session_state.session_id)
uploads = folder / "uploads"
collection = open_collection(folder / "chroma")


def show_records(records):
    for r in records:
        info = STEP_INFO.get(r["step"])
        with st.expander(f"{r['step']}   ({r['seconds']} s)"):
            if info:
                st.markdown(f"**Code:** `{info[0]}`  \n**What happens:** {info[1]}  \n**If wrong:** {info[2]}")
                st.divider()
            details = dict(r["details"])
            if "user_text" in details:  # step 8: show the exact model input as readable text
                st.code(details.pop("instructions", "") + "\n\n" + details.pop("user_text"), language=None)
            if r["step"] == "7_retrieve":  # show each retrieved passage in full, best first
                for hit in details.pop("hits"):
                    st.markdown(f"**score {hit['score']}**  `{hit['doc_key']}`  {hit.get('section') or ''}")
                    st.code(hit["text"], language=None)
            st.json(details)


# ---------- sidebar ----------
with st.sidebar:
    st.caption(f"Session `{st.session_state.session_id}`")
    st.caption(f"Folder: `{folder}`")
    files = st.file_uploader("Upload files", type=FILE_TYPES, accept_multiple_files=True)
    if st.button("Save and ingest", type="primary", disabled=not files):
        for f in files:
            (uploads / Path(f.name).name).write_bytes(f.getbuffer())  # .name drops any folder part
        log = new_log(folder / "log.jsonl")
        ingest(folder, log)
        st.session_state.ingests.append(log["records"])
        st.rerun()

    st.divider()
    model = st.text_input("OpenAI model", value=default_model())
    top_k = st.slider("top_k", 1, 10, 3)
    floor = st.slider("Score floor", 0.0, 1.0, 0.30, 0.05)
    doc_type = st.selectbox("Only file type", ["(all)"] + FILE_TYPES)
    if st.button("New session"):
        for key in ("session_id", "chat", "ingests"):
            del st.session_state[key]
        st.rerun()

# ---------- main ----------
st.title("RAG steps (learning copy)")
tab_ask, tab_ingest, tab_store = st.tabs(["Ask", "Ingest log", "What is stored"])

with tab_ingest:
    for number, records in reversed(list(enumerate(st.session_state.ingests, start=1))):
        st.subheader(f"Ingest run {number}")
        show_records(records)
    if not st.session_state.ingests:
        st.info("Nothing ingested yet.")

with tab_store:
    st.write(f"Chunks in database: **{collection.count()}**")
    rows = collection.get(include=["documents", "metadatas"])
    names = set()
    for meta in rows["metadatas"]:
        names.add(meta["doc_key"])
    names = sorted(names)

    if names:
        chosen = st.selectbox("File", names)

        # Collect (chunk_index, row number) of this file's chunks, then sort by chunk_index.
        chosen_rows = []
        for row_number, meta in enumerate(rows["metadatas"]):
            if meta["doc_key"] == chosen:
                chosen_rows.append((meta["chunk_index"], row_number))
        chosen_rows.sort()

        for chunk_index, row_number in chosen_rows:
            chunk_id = rows["ids"][row_number]
            chunk_text = rows["documents"][row_number]
            chunk_meta = rows["metadatas"][row_number]
            with st.expander(f"{chunk_id}  |  {len(chunk_text)} chars  |  {chunk_meta.get('section', '')}"):
                st.code(chunk_text, language=None)
                st.json(chunk_meta)

with tab_ask:
    for turn in st.session_state.chat:
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            st.write(turn["answer"])
            with st.expander("Steps for this question"):
                show_records(turn["records"])

    question = st.chat_input("Ask about your documents")
    if question:
        if collection.count() == 0:
            st.warning("Upload and ingest documents first.")
        else:
            log = new_log(folder / "log.jsonl")
            type_filter = doc_type
            if doc_type == "(all)":
                type_filter = None
            try:
                result = ask(question, collection, log, ask_openai, model, top_k, floor, type_filter)
                answer = result["answer"]
            except Exception as error:  # e.g. no model chosen, bad key
                answer = f"Error: {error!r}"
            st.session_state.chat.append({"question": question, "answer": answer, "records": log["records"]})
            st.rerun()
