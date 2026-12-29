# Parked: book pipeline (Azure Blob)

Parked on 2026-12-16. Not wired into the app. Does not run as is. This folder mirrors the app layout, so each file can go back to the same path.

## What it did
1. The Streamlit UI (`ui/app.py`) calls `POST /api/v1/uploads/init` for an Azure upload link, uploads the PDF to the raw container, then calls `POST /api/v1/uploads/complete`.
2. The UI calls `POST /api/v1/process/book`. `app/ingestion/pipeline.py` downloads the PDF, extracts text per page with pypdf, wraps it in a `BookText` model (each page is a placeholder chapter) and saves it as JSON in the processed container.
3. `summarize_book` is called but unfinished. Its result is not used.

The original idea and next steps (study notes, concept extraction) are in `how_we_build.md`.

## Known problems (found by reading, not by running)
- `app/ingestion/chunking.py`: `chunks = List[str] = []` raises a `TypeError` when called.
- `app/ingestion/summary.py`: calls `chunk_pages` without importing it, and has no `return`. `process_book` fails on this.

## To restore
1. Move the files back to the same paths under `app/` and `ui/`.
2. Add to `app/api/v1/api.py`:
   ```python
   from app.api.v1.endpoints import upload, process
   api_router.include_router(upload.router, prefix="/uploads", tags=["uploads"])
   api_router.include_router(process.router, prefix="/process", tags=["processing"])
   ```
3. Add to `Settings` in `app/core/config.py`:
   ```python
   AZURE_STORAGE_CONNECTION_STRING: str = ""
   AZURE_STORAGE_CONTAINER_NAME: str = "raw-books"
   AZURE_PROCESSED_BOOK_CONTAINER: str = "processed_books"
   ```
4. Fix the two problems above.

`azure-storage-blob` is still listed in `pyproject.toml`, and `.env` still holds the three `AZURE_` keys.
