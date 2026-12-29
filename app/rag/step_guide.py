"""What each pipeline step does, which code runs, what it produces, and where to fix it.

The UI shows these texts inside every log step, and units/unit-4.07-first-rag-pipeline/
test-steps-unit-4.07/README.md has the simpler walk-through. `code` entries are "module:function" so a test
(tests/rag/test_step_guide.py) can check they still exist. If you rename a function,
that test tells you to update this file.
"""

STEP_GUIDE = {
    "1_scan": {
        "what": "Fingerprints every file in the session folder (SHA-256) and compares with the manifest from the last run."
                " Decides: new, updated, unchanged, deleted, duplicate, renamed.",
        "code": ["app.ingestion.change_tracking:scan_folder", "app.ingestion.change_tracking:plan_ingest"],
        "produces": "A plan. Nothing is written yet. Only 'new' and 'updated' files continue to step 2.",
        "fix": "File missing from the list: its extension is not in SUPPORTED_EXTENSIONS (change_tracking.py)."
               " File 'unchanged' when you expected work: the manifest says it is already stored (data/ui_sessions/<id>/manifest.json). Same content under two names: reported as duplicate or renamed, not re-processed.",
    },
    "2_load": {
        "what": "Reads each file into LangChain Documents: one per PDF page, one per md/txt/docx file. Adds metadata (doc_key, title, doc_type, date).",
        "code": ["app.ingestion.pipeline:load_planned_files", "app.ingestion.loaders:load_file", "app.ingestion.pdf_extract:PdfLoader"],
        "produces": "Documents in memory (text plus metadata). Files that raised an error are listed under 'failed' and are retried next run.",
        "fix": "Fewer documents than expected, or empty text: a scanned PDF has no text layer (needs OCR, deferred in Unit 4.3). Garbled text: try another extractor in pdf_extract.py. A file in 'failed': read the error in the log.",
    },
    "3_clean": {
        "what": "Fixes ligatures and odd characters, and removes lines that repeat at the top or bottom of many pages (headers, footers, page numbers).",
        "code": ["app.ingestion.cleaning:clean_documents", "app.ingestion.cleaning:remove_headers_and_footers"],
        "produces": "The same Documents with less noise. The log shows characters before and after.",
        "fix": "Real content missing from answers: a line was removed as a 'repeated header', check EDGE_LINES and the repeat rule in cleaning.py. Footer text still present: add a rule there.",
    },
    "4_chunk": {
        "what": "Splits Documents into passages. Markdown is split by headings with tables kept whole. Everything else is split by size (800 characters, 100 overlap).",
        "code": ["app.ingestion.pipeline:chunk_documents", "app.ingestion.chunking:chunk_with_tables", "app.ingestion.chunking:chunk_by_size"],
        "produces": "Chunks in memory: text plus metadata (section, page, chunk_index, content_type). Sizes are in the log.",
        "fix": "An answer is cut in half or a rule is split from its exception: change CHUNK_SIZE or CHUNK_OVERLAP in chunking.py. Many tiny chunks (lone headings): merge them. Table rows without a header: use Markdown tables, PDF tables are flattened. Chunks never cross page boundaries.",
    },
    "5_embed": {
        "what": "Turns each chunk's text into 384 numbers with a local sentence-transformers model, so similar meaning means similar numbers.",
        "code": ["app.ingestion.embeddings:embed"],
        "produces": "One vector per chunk, in memory. Not stored until step 6.",
        "fix": "Wrong chunks found for non-English questions: MODEL_NAME in embeddings.py is English-only (a multilingual model needs shorter chunks). Chunk longer than the model limit (about 256 word pieces): the tail is ignored, so shrink chunks.",
    },
    "6_store": {
        "what": "Deletes old chunks of updated or deleted files, then upserts the new chunks (id = '<file>#<n>') with vectors and metadata into Chroma, and only then saves the manifest.",
        "code": ["app.ingestion.vector_store:apply_plan", "app.ingestion.vector_store:add_chunks", "app.ingestion.vector_store:clean_metadata"],
        "produces": "Files on disk: data/ui_sessions/<id>/vectorstore (Chroma) and manifest.json. Look at the 'What is stored' tab.",
        "fix": "Stale text still showing after an edit: check 'removed_files' in this log. Total in database not what you expect: compare with step 4's counts. A filter finds nothing: check the metadata (doc_type, date_num) in 'What is stored'.",
    },
    "7_retrieve": {
        "what": "Embeds the question with the same model and asks Chroma for the top_k closest chunks, optionally inside a file-type filter. Score = 1 minus distance.",
        "code": ["app.rag.pipeline:answer_question", "app.ingestion.vector_store:search"],
        "produces": "A ranked list of chunks with scores. This is all the model can ever see.",
        "fix": "Right chunk missing from the hits: the fault is upstream (chunking in step 4 or the embedding model in step 5), not the LLM. Raise top_k to test. All scores low: the answer may not be in the documents.",
    },
    "8_prompt": {
        "what": "If the best score is below the floor, stops here (no LLM call). Otherwise builds the exact text sent to the model: instructions plus numbered passages plus the question.",
        "code": ["app.rag.generation:build_prompt", "app.rag.pipeline:answer_question"],
        "produces": "The prompt text, shown in full in this step's log.",
        "fix": "Good answers refused: lower the score floor (sidebar). Model ignores sources or invents: edit INSTRUCTIONS in generation.py. Irrelevant passages sent: lower top_k or raise the floor.",
    },
    "9_answer": {
        "what": "Sends the prompt to the OpenAI model and returns its text and token counts. Skipped when step 8 decided there was no good match.",
        "code": ["app.rag.generation:ask_openai"],
        "produces": "The answer, tokens in and out, and seconds. Written to data/logs/<session>.jsonl.",
        "fix": "Error about the model or key: OPENAI_API_KEY and OPENAI_MODEL in .env, or the sidebar model box. Answer wrong but the prompt contained the right passage: a model or prompt problem. Prompt lacked the passage: go back to step 7.",
    },
}
