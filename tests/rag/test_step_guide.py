"""Keeps app/rag/step_guide.py honest. Run: .venv/bin/python -m tests.rag"""

import importlib

from app.rag.step_guide import STEP_GUIDE

LOGGED_STEPS = ["1_scan", "2_load", "3_clean", "4_chunk", "5_embed", "6_store", "7_retrieve", "8_prompt", "9_answer"]


def test_every_logged_step_has_a_guide_entry():
    assert list(STEP_GUIDE) == LOGGED_STEPS
    for entry in STEP_GUIDE.values():
        assert set(entry) == {"what", "code", "produces", "fix"}


def test_every_code_reference_exists():
    for step, entry in STEP_GUIDE.items():
        for ref in entry["code"]:
            module_name, name = ref.split(":")
            module = importlib.import_module(module_name)
            assert hasattr(module, name), f"{step}: {ref} no longer exists, update step_guide.py"
