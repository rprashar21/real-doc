"""Run every test file in this folder:

    .venv/bin/python -m tests.ingestion

Each test file has plain functions named test_*. `assert` fails with an error.
(pytest would find the same functions, if it is installed later.)
"""

import importlib
import pkgutil
import sys
from pathlib import Path
import warnings

warnings.filterwarnings("ignore")

failed = 0
total = 0
for module_info in sorted(pkgutil.iter_modules([str(Path(__file__).parent)]), key=lambda m: m.name):
    if not module_info.name.startswith("test_"):
        continue
    module = importlib.import_module(f"tests.ingestion.{module_info.name}")
    print(f"\n{module_info.name}")
    for name, test in sorted(vars(module).items()):
        if name.startswith("test_") and callable(test):
            total += 1
            try:
                test()
                print(f"  ok    {name}")
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}: {error!r}")

print(f"\n{total - failed} of {total} passed")
sys.exit(1 if failed else 0)
