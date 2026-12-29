"""STEP 1: scan. Which files are new, changed, unchanged or gone since last time?

Idea: fingerprint each file (a hash of its bytes). The manifest is a small JSON file
that remembers {file name: fingerprint} from the last run. Compare the two.
"""

import hashlib
import json
from pathlib import Path

SUPPORTED = {".md", ".txt", ".pdf", ".docx"}


# SHA-256 turns the file's bytes into a 64-character fingerprint.
# Same bytes -> same fingerprint. Change one letter -> a completely different one.
def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Fingerprint every supported file in the folder. Returns {"policy.md": "ab12...", ...}
# A dict is a Java HashMap<String, String>.
def scan(folder):
    fingerprints = {}
    for path in sorted(Path(folder).iterdir()):
        is_supported_file = path.is_file() and path.suffix.lower() in SUPPORTED
        if is_supported_file:
            fingerprints[path.name] = file_hash(path)
    return fingerprints


def load_manifest(path):
    path = Path(path)
    if not path.exists():
        return {}  # first run: we remember nothing yet
    return json.loads(path.read_text())


def save_manifest(path, manifest):
    Path(path).write_text(json.dumps(manifest, indent=2))


# Compare "now" with "last time". Nothing is changed here, it only decides.
# Example: current={"a.md": "h1", "b.md": "h9"}, manifest={"b.md": "h2", "c.md": "h3"}
#   -> new=["a.md"], updated=["b.md"] (hash changed), unchanged=[], deleted=["c.md"]
def make_plan(current, manifest):
    plan = {"new": [], "updated": [], "unchanged": [], "deleted": []}

    for name in current:
        if name not in manifest:
            plan["new"].append(name)
        elif current[name] != manifest[name]:
            plan["updated"].append(name)
        else:
            plan["unchanged"].append(name)

    for name in manifest:
        if name not in current:
            plan["deleted"].append(name)  # remembered last time, gone now

    return plan
