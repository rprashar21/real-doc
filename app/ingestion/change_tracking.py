"""Work out what changed in a folder since the last ingest.

Why: re-reading and re-embedding every file on every run wastes time and money,
and leaves stale answers behind when a file is edited or deleted.

How: we remember a fingerprint (hash) of every file we ingested, in a small JSON
file called the manifest. Next run we compare the folder with the manifest.

    manifest (from last run)         folder now              result
    ------------------------         ----------              ------
    a.pdf  hash 111                  a.pdf  hash 111          unchanged
    b.pdf  hash 222                  b.pdf  hash 999          updated
    c.pdf  hash 333                  (gone)                   deleted
    (none)                           d.pdf  hash 444          new
    (none)                           e.pdf  hash 111          duplicate of a.pdf
    f.pdf  hash 555                  g.pdf  hash 555          renamed f.pdf -> g.pdf

This file has no LangChain code. It only does hashing, JSON and comparison, so
it is easy to test.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path

# Keep in sync with the file types load_documents can read.
SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}


def file_hash(path, block_size=1024 * 1024):
    # A hash is a fingerprint: the same bytes always give the same text, and any
    # change to the file gives a different one. SHA-256 is the standard choice.
    sha = hashlib.sha256()
    with open(path, "rb") as file:  # "rb" = read raw bytes. "with" closes the file for us.
        # Read 1 MB at a time so a huge file never has to fit in memory.
        # := assigns and tests in one go; the loop ends when read() returns b"" (end of file).
        while block := file.read(block_size):
            sha.update(block)
    return sha.hexdigest()

#
# while block := file.read(block_size):
#     sha.update(block)
#
#
# this code is similar to
# block = file.read(block_size) # this bascially mean read only these many bytes so that not everything i sread at once
# while block:
#    sha.update(block)
#    block = file.read(block_size)


def scan_folder(folder):
    # Returns {"sub/dir/file.pdf": {"hash": "...", "size": 1234}, ...}.
    # The key is the path RELATIVE to the folder, so moving the whole folder
    # somewhere else does not make every file look new.
    # the Path will convert the file location to path object
    folder = Path(folder)
    # this is the dictionary or map in java
    current = {}
    # iterate thru every file_path insde the folder it will search for every file inside the folder
    for file_path in sorted(folder.rglob("*")):
        if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:

            # this create a relative folder path from the folder to the file_path and convert it to posix format
            #converts that path into a string using / separators, including on Windows: files become /users/rp/desktop/ relative to foler and then it becomes string
            key = file_path.relative_to(folder).as_posix()  # as_posix: always "/" separators
            current[key] = {"hash": file_hash(file_path), "size": file_path.stat().st_size}
    return current


def load_manifest(manifest_path):
    manifest_path = Path(manifest_path)
    if not manifest_path.exists():  # first run: nothing remembered yet
        return {}
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def save_manifest(manifest_path, manifest):
    manifest_path = Path(manifest_path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)  # create data/ if missing
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )


def plan_ingest(current, manifest):
    """Compare the folder (current) with the manifest. Changes nothing, only decides.

    Returns a dict of lists:
      new        in the folder, never seen before
      updated    same path, different content
      unchanged  same path, same content
      deleted    in the manifest, gone from the folder
      duplicates (path, original_path) pairs: same content as a file we already have
      renamed    (old_path, new_path) pairs: same content, new name
      to_process what must go through load and clean (new + updated)
      to_remove  what must be dropped from the index (deleted + the old copy of updated)
    """
    plan = {
        "new": [],
        "updated": [],
        "unchanged": [],
        "deleted": [],
        "duplicates": [],
        "renamed": [],
    }

    # hash -> path, for everything we ingested last time
    manifest_hash_to_path = {info["hash"]: path for path, info in manifest.items()}
    # hash -> path, for files we have already classified in THIS run
    seen = {}

    for path in sorted(current):
        content_hash = current[path]["hash"]

        if path in manifest:
            if manifest[path]["hash"] == content_hash:
                plan["unchanged"].append(path)
            else:
                plan["updated"].append(path)
            seen.setdefault(content_hash, path)
        elif content_hash in seen:
            # Another file in this folder has the same content and came first.
            plan["duplicates"].append((path, seen[content_hash]))
        elif content_hash in manifest_hash_to_path:
            old_path = manifest_hash_to_path[content_hash]
            if old_path in current:
                # The original is still there, so this is a copy.
                plan["duplicates"].append((path, old_path))
            else:
                # The original is gone and the same content appeared under a new
                # name. No need to re-embed anything.
                plan["renamed"].append((old_path, path))
                seen.setdefault(content_hash, path)
        else:
            plan["new"].append(path)
            seen.setdefault(content_hash, path)

    renamed_old_paths = {old for old, _ in plan["renamed"]}
    plan["deleted"] = sorted(
        path for path in manifest if path not in current and path not in renamed_old_paths
    )

    plan["to_process"] = plan["new"] + plan["updated"]
    plan["to_remove"] = plan["deleted"] + plan["updated"]
    return plan


def update_manifest(manifest, plan, current, failed=()):
    """Return the manifest as it should look after this run. Does not save it.

    `failed` are files that could not be loaded. They are NOT recorded, so the
    next run tries them again instead of silently skipping them forever.
    """
    updated_manifest = dict(manifest)  # a copy, so the caller's manifest is untouched
    now = datetime.now().isoformat(timespec="seconds")

    for path in plan["deleted"]:
        updated_manifest.pop(path, None)

    for old_path, new_path in plan["renamed"]:
        entry = updated_manifest.pop(old_path)  # keep the original ingest time
        entry.update(current[new_path])
        updated_manifest[new_path] = entry

    for path in plan["to_process"]:
        if path in failed:
            continue
        updated_manifest[path] = {**current[path], "ingested_at": now}

    return updated_manifest
