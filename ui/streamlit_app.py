"""RAG test UI (Unit 4.7): upload documents, ask questions, see every step's log.

Run from the repo root:
    .venv/bin/streamlit run ui/streamlit_app.py

How to start and open it:
    - Default port is 8501, so open http://localhost:8501
    - If 8501 is busy, Streamlit picks the next free port (8502, ...) and prints the
      real address on the "Local URL:" line in the terminal. Trust that line.
    - Choose a port yourself:  --server.port 8600
    - Do not open a browser automatically (for a server or background run):
      --server.headless true
    - Stop it with Ctrl+C in the terminal that started it.
    - Needs OPENAI_API_KEY in .env. OPENAI_MODEL is optional (type a model in the sidebar).

Streamlit re-runs this whole file on every click. Anything that must survive a
click lives in `st.session_state` (a dict that persists for the browser tab).
Each browser session gets its own folder, collection and manifest under
data/ui_sessions/<id>/, so this never touches data/vectorstore or data/manifest.json.
"""

import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.ingestion.change_tracking import SUPPORTED_EXTENSIONS  # noqa: E402
from app.ingestion.vector_store import get_collection  # noqa: E402
from app.logging_utils import RunLog  # noqa: E402
from app.rag.generation import ask_openai, list_models  # noqa: E402
from app.rag.pipeline import answer_question, ingest_session  # noqa: E402
from app.rag.step_guide import STEP_GUIDE  # noqa: E402

SESSIONS = ROOT / "data" / "ui_sessions"
LOGS = ROOT / "data" / "logs"

st.set_page_config(page_title="RAG test bench", layout="wide")


# ---------- session state ----------
def new_session():
    st.session_state.session_id = uuid.uuid4().hex[:8]
    st.session_state.chat = []  # list of {"question", "answer", "records"}
    st.session_state.ingest_runs = []  # list of record lists, one per ingest click
    st.session_state.models = []


if "session_id" not in st.session_state:
    new_session()

session_id = st.session_state.session_id
session_dir = SESSIONS / session_id
uploads_dir = session_dir / "uploads"
uploads_dir.mkdir(parents=True, exist_ok=True)
manifest_path = session_dir / "manifest.json"
log_path = LOGS / f"{session_id}.jsonl"


def collection():
    return get_collection(path=session_dir / "vectorstore", name="session_chunks")


# ---------- how a step is drawn ----------
def show_records(records):
    for r in records:
        title = f"{r['step']}   ({r['seconds']} s)" + ("   ERROR" if "error" in r else "")
        with st.expander(title):
            # What this step does, which code ran, what it made, and where to fix it.
            # The text lives in app/rag/step_guide.py (the same flow in simpler form: units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/README.md).
            guide = STEP_GUIDE.get(r["step"])
            if guide:
                st.markdown(f"**What happens:** {guide['what']}")
                st.markdown("**Code that ran:** " + ", ".join(f"`{c}`" for c in guide["code"]))
                st.markdown(f"**What it produced:** {guide['produces']}")
                st.markdown(f"**If something looks wrong:** {guide['fix']}")
                st.divider()
            details = dict(r["details"])
            if "user_text" in details:  # show the prompt as readable text, not an escaped string
                st.caption("Exact text sent to the model (the instructions come first):")
                st.code(details.pop("instructions", "") + "\n\n" + details.pop("user_text"), language=None)
            if "error" in r:
                st.error(r["error"])
            st.json(details)


# ---------- sidebar ----------
with st.sidebar:
    st.header("1. Documents")
    st.caption(f"Session `{session_id}`. Logs: `data/logs/{session_id}.jsonl`")
    allowed = [e.lstrip(".") for e in sorted(SUPPORTED_EXTENSIONS)]
    files = st.file_uploader("Upload files", type=allowed, accept_multiple_files=True)

    if st.button("Save and ingest", type="primary", disabled=not files):
        for f in files:
            # Path(name).name drops any folder part, so a crafted name cannot escape the folder
            (uploads_dir / Path(f.name).name).write_bytes(f.getbuffer())
        log = RunLog(path=log_path, kind="ingest")
        try:
            with st.spinner("Ingesting (the first run loads the embedding model)..."):
                ingest_session(uploads_dir, collection(), manifest_path, log)
        except Exception as error:
            st.error(f"Ingest failed: {error!r}")
        st.session_state.ingest_runs.append(log.records)

    stored_files = sorted(p.name for p in uploads_dir.iterdir() if p.is_file())
    if stored_files:
        st.write("In this session:", ", ".join(stored_files))
        to_remove = st.multiselect("Remove files (then click Re-sync)", stored_files)
        if st.button("Re-sync with folder"):
            for name in to_remove:
                (uploads_dir / name).unlink(missing_ok=True)
            log = RunLog(path=log_path, kind="ingest")
            try:
                ingest_session(uploads_dir, collection(), manifest_path, log)
            except Exception as error:
                st.error(f"Ingest failed: {error!r}")
            st.session_state.ingest_runs.append(log.records)
            st.rerun()

    st.header("2. Answering")
    model = st.text_input("OpenAI model", value=settings.OPENAI_MODEL,
                          help="Set OPENAI_MODEL in .env or type a model id your account can use.")
    if st.button("List models my key can use"):
        try:
            st.session_state.models = list_models()
        except Exception as error:
            st.error(f"Could not list models: {error!r}")
    if st.session_state.models:
        st.caption(", ".join(st.session_state.models))
    top_k = st.slider("Passages to retrieve (top_k)", 1, 10, 3)
    score_floor = st.slider("Score floor (below it, no LLM call)", 0.0, 1.0, 0.30, 0.05,
                            help="Untuned. In our tests relevant chunks scored about 0.5 to 0.6 and unrelated ones 0.25 or less.")
    doc_type = st.selectbox("Only search file type", ["(all)"] + allowed)

    if st.button("New session (empty database)"):
        new_session()
        st.rerun()

# ---------- main area ----------
st.title("RAG test bench")
st.caption("Use case 1: company policy Q&A. Every step below can be opened and checked.")

tab_chat, tab_ingest, tab_store = st.tabs(["Ask", "Ingest log", "What is stored"])

with tab_ingest:
    if not st.session_state.ingest_runs:
        st.info("Nothing ingested yet. Upload files in the sidebar.")
    for number, records in enumerate(reversed(st.session_state.ingest_runs), start=1):
        st.subheader(f"Ingest run {len(st.session_state.ingest_runs) - number + 1}")
        show_records(records)

with tab_store:
    col = collection()
    st.write(f"Chunks in database: **{col.count()}**")
    if col.count():
        metas = col.get(include=["metadatas"])["metadatas"]
        per_file = {}
        for m in metas:
            per_file[m["doc_key"]] = per_file.get(m["doc_key"], 0) + 1
        st.table({"file": list(per_file), "chunks": list(per_file.values())})
        st.write("Embedding model on the collection:", (col.metadata or {}).get("embedding_model"))

        # Chunk viewer: the actual text and metadata stored for one file (the output of
        # steps 4 to 6). The vector itself is 384 numbers and is not shown here.
        st.subheader("Chunks of one file")
        chosen = st.selectbox("File", list(per_file))
        rows = col.get(where={"doc_key": chosen}, include=["documents", "metadatas"])
        order = sorted(range(len(rows["ids"])), key=lambda i: rows["metadatas"][i].get("chunk_index", 0))
        for i in order:
            meta = rows["metadatas"][i]
            label = f"{rows['ids'][i]}  |  {len(rows['documents'][i])} chars  |  {meta.get('section') or 'page ' + str(meta.get('page', '-'))}"
            with st.expander(label):
                st.code(rows["documents"][i], language=None)
                st.json(meta)

with tab_chat:
    for turn in st.session_state.chat:
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            st.write(turn["answer"])
            with st.expander("Steps for this question"):
                show_records(turn["records"])

    question = st.chat_input("Ask about your documents")
    if question:
        if collection().count() == 0:
            st.warning("Upload and ingest documents first.")
        else:
            log = RunLog(path=log_path, kind="question")
            answer, error = "", None
            try:
                with st.spinner("Searching and asking the model..."):
                    result = answer_question(
                        question, collection(), log, ask_openai, model,
                        top_k=top_k, score_floor=score_floor,
                        doc_type=None if doc_type == "(all)" else doc_type,
                    )
                answer = result["answer"]
            except Exception as exc:  # shown to the user, and already in the step log
                error = repr(exc)
                answer = f"Error: {error}"
            st.session_state.chat.append({"question": question, "answer": answer, "records": log.records})
            st.rerun()
