"""Checks for app/ingestion/change_tracking.py. Run from the repo root:

    .venv/bin/python -m tests.ingestion.test_change_tracking

Each test builds a tiny temporary folder, so it never touches your real documents.
"""

import sys
import tempfile
from pathlib import Path

from app.ingestion import change_tracking as ct


def write(folder, name, text):
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def ingest(folder, manifest):
    # What one run does, minus the loading: scan, plan, update the manifest.
    current = ct.scan_folder(folder)
    plan = ct.plan_ingest(current, manifest)
    return plan, ct.update_manifest(manifest, plan, current), current


def test_first_run_everything_is_new():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "one")
        write(folder, "sub/b.md", "two")
        plan, _, _ = ingest(folder, {})
        assert plan["new"] == ["a.txt", "sub/b.md"], plan
        assert plan["to_process"] == ["a.txt", "sub/b.md"]


def test_second_run_nothing_changed():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "one")
        _, manifest, _ = ingest(folder, {})
        plan, _, _ = ingest(folder, manifest)
        assert plan["unchanged"] == ["a.txt"]
        assert plan["to_process"] == [] and plan["to_remove"] == []


def test_edited_file_is_updated():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "one")
        _, manifest, _ = ingest(folder, {})
        write(folder, "a.txt", "one, edited")
        plan, _, _ = ingest(folder, manifest)
        assert plan["updated"] == ["a.txt"]
        assert plan["to_process"] == ["a.txt"]
        assert plan["to_remove"] == ["a.txt"]  # the old version must leave the index


def test_removed_file_is_deleted():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "one")
        write(folder, "b.txt", "two")
        _, manifest, _ = ingest(folder, {})
        (Path(folder) / "b.txt").unlink()
        plan, new_manifest, _ = ingest(folder, manifest)
        assert plan["deleted"] == ["b.txt"]
        assert "b.txt" not in new_manifest


def test_copy_is_a_duplicate_and_not_processed():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "same words")
        _, manifest, _ = ingest(folder, {})
        write(folder, "copy of a.txt", "same words")
        write(folder, "copy.md", "same words")
        plan, new_manifest, _ = ingest(folder, manifest)
        assert ("copy.md", "a.txt") in plan["duplicates"], plan
        assert plan["to_process"] == [], plan
        assert "copy.md" not in new_manifest  # duplicates are not recorded


def test_two_new_files_with_same_content_only_first_is_new():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "x.txt", "twin")
        write(folder, "y.txt", "twin")
        plan, _, _ = ingest(folder, {})
        assert plan["new"] == ["x.txt"]
        assert plan["duplicates"] == [("y.txt", "x.txt")]


def test_rename_is_not_reprocessed():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "old-name.txt", "content")
        _, manifest, _ = ingest(folder, {})
        original_time = manifest["old-name.txt"]["ingested_at"]
        (Path(folder) / "old-name.txt").rename(Path(folder) / "new-name.txt")
        plan, new_manifest, _ = ingest(folder, manifest)
        assert plan["renamed"] == [("old-name.txt", "new-name.txt")]
        assert plan["to_process"] == [] and plan["deleted"] == []
        assert "old-name.txt" not in new_manifest
        assert new_manifest["new-name.txt"]["ingested_at"] == original_time


def test_failed_file_is_retried_next_run():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "bad.txt", "pretend this fails to load")
        current = ct.scan_folder(folder)
        plan = ct.plan_ingest(current, {})
        manifest = ct.update_manifest({}, plan, current, failed=["bad.txt"])
        assert manifest == {}, "a failed file must not be recorded"
        assert ct.plan_ingest(current, manifest)["new"] == ["bad.txt"]


def test_unsupported_files_are_ignored():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "ok")
        write(folder, "photo.jpg", "not a document type we load")
        assert list(ct.scan_folder(folder)) == ["a.txt"]


def test_manifest_round_trip():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "data" / "manifest.json"  # data/ does not exist yet
        assert ct.load_manifest(path) == {}  # missing file means empty manifest
        data = {"a.txt": {"hash": "abc", "size": 3, "ingested_at": "2026-12-17T10:00:00"}}
        ct.save_manifest(path, data)
        assert ct.load_manifest(path) == data


def test_hash_changes_with_content():
    with tempfile.TemporaryDirectory() as folder:
        write(folder, "a.txt", "one")
        write(folder, "b.txt", "one")
        write(folder, "c.txt", "two")
        hashes = {n: ct.file_hash(Path(folder) / n) for n in ("a.txt", "b.txt", "c.txt")}
        assert hashes["a.txt"] == hashes["b.txt"] != hashes["c.txt"]


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"ok    {test.__name__}")
        except Exception as error:
            failed += 1
            print(f"FAIL  {test.__name__}: {error!r}")
    sys.exit(1 if failed else 0)
