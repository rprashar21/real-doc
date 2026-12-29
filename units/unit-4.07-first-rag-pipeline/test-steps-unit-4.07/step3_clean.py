"""STEP 3: clean. Remove small noise so search sees clean text.

Kept simple on purpose. The full version (app/ingestion/cleaning.py) also removes
headers and footers that repeat on every PDF page. This one does not.
"""

import re

# PDFs often store "fi" as one special character. Searching for "office" would miss it.
LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}


def clean_text(text):
    for ligature, plain in LIGATURES.items():
        text = text.replace(ligature, plain)
    text = text.replace(" ", " ")        # non-breaking space -> normal space
    text = re.sub(r"[ \t]+", " ", text)       # many spaces or tabs -> one space
    text = re.sub(r"\n{3,}", "\n\n", text)    # 3+ blank lines -> one blank line
    return text.strip()


def clean(docs):
    cleaned_docs = []
    for doc in docs:
        cleaned_docs.append({"text": clean_text(doc["text"]), "meta": doc["meta"]})
    return cleaned_docs
