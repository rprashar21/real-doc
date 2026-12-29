"""Run the flow without a browser, to debug it line by line.

From the repo root (or run this file from your IDE's debugger):
    .venv/bin/python units/unit-4.07-first-rag-pipeline/test-steps-unit-4.07/run_cli.py tests/fixtures/sample_policy.md
    ... run_cli.py FILE --session mydebug          reuse a session (second run: "unchanged")
    ... run_cli.py FILE --ask "hotel limit?" --model <id>   also ask (calls OpenAI, costs a little)
    ... run_cli.py FILE --show                     print cleaned text and every chunk in full
    ... run_cli.py FILE --ask "..." --show         also the retrieved passages and the exact model input

"Upload" here is a file copy into the session's uploads/ folder. In the UI, Streamlit
hands over the file's bytes and ui.py writes them to the same folder.

Breakpoints worth setting (marked below): 1, 2, 3.
"""

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so "import pipeline" works from anywhere

from pipeline import ask, ingest, new_session_id, session_dir  # noqa: E402
from step1_scan import SUPPORTED  # noqa: E402
from step9_answer import ask_openai, default_model  # noqa: E402
from steplog import new_log  # noqa: E402


# The "upload" step: copy files (or the files of a folder) into the session's uploads/.
def upload(paths, uploads):
    copied = []
    for path_text in paths:
        path = Path(path_text)
        if path.is_dir():
            candidates = sorted(path.iterdir())
        else:
            candidates = [path]

        for file in candidates:
            is_supported_file = file.is_file() and file.suffix.lower() in SUPPORTED
            if is_supported_file:
                shutil.copy2(file, uploads / file.name)
                copied.append(file.name)
    return copied


# ---- --show: print the FULL data of each stage, so you can read what the pipeline made ----
def show_ingest(log):
    print("\n===== STEP 3: cleaned text (what the chunker receives) =====")
    for doc in log["data"].get("docs", []):
        print(f"--- {doc['meta']} ---")
        print(doc["text"])

    print("\n===== STEP 4: chunks (what gets embedded and stored) =====")
    for one_chunk in log["data"].get("chunks", []):
        meta = one_chunk["meta"]
        print(f"--- {meta['doc_key']}#{meta['chunk_index']}  section={meta.get('section', '-')}  {len(one_chunk['text'])} chars ---")
        print(one_chunk["text"])


def show_ask(result, log):
    print("\n===== STEP 7: retrieved passages (best first) =====")
    for hit in result["hits"]:
        print(f"--- score {hit['score']}  {hit['meta']['doc_key']}  section={hit['meta'].get('section', '-')} ---")
        print(hit["text"])

    prompt_record = log["records"][1]["details"]   # record 2 of ask() is "8_prompt"
    if prompt_record["sent_to_llm"]:
        print("\n===== STEP 8: the exact model input =====")
        print(prompt_record["instructions"])
        print()
        print(prompt_record["user_text"])
    else:
        print("\n===== STEP 8: model NOT called ===== " + prompt_record["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--session", default=None)
    parser.add_argument("--ask", default=None)
    parser.add_argument("--model", default=default_model())
    parser.add_argument("--show", action="store_true", help="print cleaned text, chunks, hits and the model input in full")
    args = parser.parse_args()

    session_id = args.session or new_session_id()
    folder = session_dir(session_id)
    print(f"session {session_id}  ->  {folder}")

    copied = upload(args.paths, folder / "uploads")   # <-- breakpoint 1: the upload step
    print(f"uploaded: {copied}")

    log = new_log(folder / "log.jsonl")
    collection = ingest(folder, log)                   # <-- breakpoint 2: step into this, then follow pipeline.py
    print(f"chunks in database: {collection.count()}")
    if args.show:
        show_ingest(log)

    if args.ask:
        result = ask(args.ask, collection, log, ask_openai, args.model)   # <-- breakpoint 3
        if args.show:
            show_ask(result, log)
        print(f"answer: {result['answer']}")
