"""Checks for clean_text in app/ingestion/cleaning.py. Run from the repo root:

    .venv/bin/python -m tests.ingestion.test_cleaning
"""

import sys
import warnings

warnings.filterwarnings("ignore")

from app.ingestion.cleaning import clean_text


def test_blank_lines_and_trailing_spaces():
    raw = "  # Title  \n\n\n\n- item one   \n- item two\x00\n\n\n\nEnd.  \n\n"
    assert clean_text(raw) == "# Title\n\n- item one\n- item two\n\nEnd."


def test_ligatures_become_plain_letters():
    assert clean_text("the ﬁrst oﬃce ﬂoor") == "the first office floor"
    assert "fixing" in clean_text("ﬁxing")  # a search for "fixing" now works


def test_double_spaces_between_words_collapse():
    assert clean_text("Think  about   everything.  You") == "Think about everything. You"


def test_indentation_is_kept():
    # Leading spaces before the first word of a line are structure, not noise.
    assert clean_text("list:\n    - indented item") == "list:\n    - indented item"


def test_single_newlines_are_kept():
    assert clean_text("line one\nline two") == "line one\nline two"


def test_fractions_are_not_rewritten():
    assert clean_text("add ½ cup") == "add ½ cup"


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
