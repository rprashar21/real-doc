"""Logging in 15 lines. Every step calls record() once when it finishes.

record() does three things:
  1. prints one readable line to the terminal  (watch this while debugging)
  2. appends the record to log["records"]      (the UI reads this list)
  3. appends one JSON line to log.jsonl        (a file you can open later)
"""

import json
import time

SKIP_IN_PRINT = {"user_text", "instructions", "sample", "text"}  # too long for one line


# A "log" is just a dict:
#   records: one entry per finished step (small, also written to the file)
#   file:    where to append JSON lines (None = do not write a file)
#   data:    the full objects of the last run (cleaned docs, chunks), for inspecting. Not written.
def new_log(file=None):
    return {"records": [], "file": file, "data": {}}


# `**details` collects any extra keyword arguments into a dict.
# record(log, "1_scan", started, new=["a.md"]) -> details == {"new": ["a.md"]}
def record(log, step, started, **details):
    seconds = round(time.time() - started, 3)
    rec = {"step": step, "seconds": seconds, "details": details}
    log["records"].append(rec)

    shown = {}
    for key, value in details.items():
        if key not in SKIP_IN_PRINT:
            shown[key] = value
    print(f"[{step}] {seconds}s  {str(shown)[:300]}")

    if log["file"]:
        with open(log["file"], "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
