"""Step logging for the RAG pipeline (Unit 4.7).

Every pipeline step runs inside `with log.step("name") as details:`. The step
records how long it took plus whatever the step puts into `details` (counts, samples,
scores). Each record is kept in memory (the UI shows them) and appended as one JSON
line to a file (so runs can be compared later).

    log = RunLog(path="data/logs/abc.jsonl", kind="ingest")
    with log.step("chunk") as details:
        chunks = chunk_documents(docs)
        details["chunks"] = len(chunks)      # shows up in the log record
"""

import json
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


class RunLog:
    # kind: "ingest" or "question". run_id groups the steps of one run.
    def __init__(self, path=None, kind="run"):
        self.path = Path(path) if path else None
        self.kind = kind
        self.run_id = uuid.uuid4().hex[:8]
        self.records = []

    # A context manager (the Python version of try/finally around a block).
    # `yield details` hands the caller a dict to fill in. The code after `yield`
    # runs when the block ends, even if it raised an error.
    @contextmanager
    def step(self, name):
        details = {}
        start = time.perf_counter()
        error = None
        try:
            yield details
        except Exception as exc:
            error = repr(exc)
            raise
        finally:
            record = {
                "time": datetime.now().isoformat(timespec="seconds"),
                "run_id": self.run_id,
                "kind": self.kind,
                "step": name,
                "seconds": round(time.perf_counter() - start, 3),
                "details": details,
            }
            if error:
                record["error"] = error
            self.records.append(record)
            self._write(record)

    def _write(self, record):
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as file:
            # default=str: anything JSON cannot store (a Path, a date) is written as text
            file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
