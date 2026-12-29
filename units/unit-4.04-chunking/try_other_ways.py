"""Try it (Unit 4.4): two more ways to split, written by hand so you can see the rule.

From the repo root:
    .venv/bin/python units/unit-4.04-chunking/try_other_ways.py

1. chunk_by_sentences: group whole sentences up to a size (good for FAQs, chats).
2. chunk_by_clauses:   cut at numbered clauses like "1.1 " (good for contracts).
"""

import re


# Input: text and a size limit. Output: a list of chunks that never cut a sentence in half.
def chunk_by_sentences(text, max_chars=200):
    # Split after . ! or ? when followed by whitespace. (?<=...) means "look behind".
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())

    chunks = []
    current = ""
    for sentence in sentences:
        if current and len(current) + 1 + len(sentence) > max_chars:
            chunks.append(current)  # the next sentence does not fit, so close this chunk
            current = sentence
        elif current:
            current += " " + sentence
        else:
            current = sentence
    if current:
        chunks.append(current)
    return chunks


# Input: contract text with clauses numbered like "1.1 ...". Output: one chunk per clause.
def chunk_by_clauses(text):
    # Cut at a newline that is followed by a number like "2.1 ". (?=...) means "look ahead".
    return re.split(r"\n(?=\d+\.\d+ )", text.strip())


if __name__ == "__main__":
    faq = ("How do I reset my password? Click Forgot password on the login page. "
           "We email a link. The link expires in 1 hour. "
           "How do I change my email? Open Settings, then Profile.")
    print("=== by sentences (max 80 characters) ===")
    for chunk in chunk_by_sentences(faq, 80):
        print(" ", repr(chunk))

    contract = ("1.1 The supplier delivers within 30 days.\n"
                "1.2 Late delivery costs 2 percent per week.\n"
                "2.1 Either party may end this contract with 60 days notice.")
    print("\n=== by clauses ===")
    for chunk in chunk_by_clauses(contract):
        print(" ", repr(chunk))
