"""STEP 10: verify (Unit 4.8). Check the answer against the passages we sent.

A citation like [1] is a CLAIM, not proof. The model can cite the wrong passage, cite a
passage that does not exist, or state a number that no passage contains. This step checks:

  1. NOT FOUND     the model said the answer is not in the documents -> nothing to verify
  2. EVIDENCE      sentences that should come from the documents, each with a [n]
  3. NOTE          anything the model added on its own (kept apart from the evidence)
  4. PER SENTENCE  is every cited number a real passage, and does that passage back the claim?

The support check is a cheap HEURISTIC: every number in the sentence must appear in a cited
passage, and at least half of its main words must too. It catches wrong numbers and wrong
citations. It does not catch a subtle change of meaning ("allowed" vs "not allowed").
A production app adds a second model call or a human spot-check for that.
"""

import re

from step8_prompt import NOT_FOUND, NOTE_MARKER, passage_label

CITATION = re.compile(r"\[(\d+)\]")  # matches [1], [2] ...
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
SUPPORT_SHARE = 0.5  # at least this share of the sentence's main words must appear in a cited passage

# Small words carry no evidence. Kept short on purpose, so it is easy to read.
STOP_WORDS = {
    "the", "and", "for", "are", "was", "were", "that", "this", "with", "from", "have", "has",
    "can", "may", "must", "will", "per", "not", "you", "your", "all", "any", "one", "who",
    "what", "when", "which", "their", "they", "them", "into", "than", "then", "also", "only",
}


# Split the model's reply into (evidence, note). The note starts at NOTE_MARKER.
def split_answer(answer):
    if NOTE_MARKER in answer:
        evidence, note = answer.split(NOTE_MARKER, 1)
        return evidence.strip(), note.strip()
    return answer.strip(), ""


# Cut text into sentences. First move a citation that follows the full stop back inside
# the sentence: "night. [1] Next" becomes "night [1]. Next".
def split_sentences(text):
    text = re.sub(r"([.!?])\s+(\[\d+\](?:\s*\[\d+\])*)", r" \2\1", text)
    sentences = []
    for piece in re.split(r"(?<=[.!?])\s+|\n+", text):
        piece = piece.strip()
        if piece != "":
            sentences.append(piece)
    return sentences


# The main words of a text, cut to 5 letters so "reimbursed" matches "reimburse".
def main_words(text):
    found = set()
    for word in re.findall(r"[a-z]+", text.lower()):
        if len(word) > 3 and word not in STOP_WORDS:
            found.add(word[:5])
    return found


# Numbers as plain strings, so "1,000" and "1000" count as the same number.
def numbers_in(text):
    found = set()
    for number in NUMBER.findall(text):
        found.add(number.replace(",", ""))
    return found


# Check ONE sentence against the passages. `hits` is the list sent to the model, in order,
# so citation [1] means hits[0].
def check_sentence(sentence, hits):
    cited = []
    for number in CITATION.findall(sentence):
        cited.append(int(number))
    claim = CITATION.sub("", sentence)

    result = {"sentence": sentence, "cited": cited, "status": "", "reason": ""}

    if len(cited) == 0:
        result["status"] = "uncited"
        result["reason"] = "no [n] citation on this sentence"
        return result

    cited_text = ""
    for number in cited:
        if number < 1 or number > len(hits):
            result["status"] = "bad_citation"
            result["reason"] = f"[{number}] is not one of the {len(hits)} passages we sent"
            return result
        cited_text = cited_text + " " + hits[number - 1]["text"]

    # 1. every number in the sentence must appear in a cited passage
    passage_numbers = numbers_in(cited_text)
    for number in sorted(numbers_in(claim)):
        if number not in passage_numbers:
            result["status"] = "unsupported"
            result["reason"] = f"the number {number} is not in the cited passage(s)"
            return result

    # 2. most of the sentence's main words must appear in a cited passage
    claim_words = main_words(claim)
    passage_words = main_words(cited_text)
    if len(claim_words) > 0:
        shared = len(claim_words & passage_words)
        share = shared / len(claim_words)
        if share < SUPPORT_SHARE:
            result["status"] = "unsupported"
            result["reason"] = f"only {shared} of {len(claim_words)} main words appear in the cited passage(s)"
            return result

    result["status"] = "supported"
    result["reason"] = "numbers and main words found in the cited passage(s)"
    return result


# The whole check. Returns a dict the UI or the script can print.
#   status   "not_found" | "grounded" | "needs_review"
#   claims   one entry per evidence sentence (see check_sentence)
#   note     what the model added that is NOT from the documents ("" if nothing)
#   sources  the passages actually cited, so a person can open and read them
def verify_answer(answer, hits):
    if answer.strip().startswith(NOT_FOUND):
        return {"status": "not_found", "claims": [], "note": "", "sources": []}

    evidence, note = split_answer(answer)

    claims = []
    cited_numbers = []
    all_supported = True
    for sentence in split_sentences(evidence):
        checked = check_sentence(sentence, hits)
        claims.append(checked)
        if checked["status"] != "supported":
            all_supported = False
        for number in checked["cited"]:
            if 1 <= number <= len(hits) and number not in cited_numbers:
                cited_numbers.append(number)

    sources = []
    for number in sorted(cited_numbers):
        hit = hits[number - 1]
        sources.append({"number": number, "label": passage_label(hit["meta"]), "text": hit["text"]})

    status = "grounded"
    if not all_supported or len(claims) == 0:
        status = "needs_review"
    return {"status": status, "claims": claims, "note": note, "sources": sources}


# Run this file to see the check on four canned answers. No model, no cost.
if __name__ == "__main__":
    demo_hits = [
        {"score": 0.8, "text": "Hotel stays are reimbursed up to 180 dollars per night.", "meta": {"doc_key": "policy.md", "section": "Hotels"}},
        {"score": 0.5, "text": "Submit expense reports within 30 days of the trip.", "meta": {"doc_key": "policy.md", "section": "Deadline"}},
    ]
    demo_answers = [
        ("good, cited and correct", "Hotels are reimbursed up to 180 dollars per night [1]. Reports are due within 30 days [2]."),
        ("wrong number", "Hotels are reimbursed up to 250 dollars per night [1]."),
        ("cites a passage that does not exist", "Hotels are reimbursed up to 180 dollars per night [5]."),
        ("evidence plus a note", "Hotels are reimbursed up to 180 dollars per night [1].\n" + NOTE_MARKER + " Many companies cap this by city."),
        ("model says not found", NOT_FOUND),
    ]
    for title, answer in demo_answers:
        result = verify_answer(answer, demo_hits)
        print(f"{title}: {result['status']}")
        for claim in result["claims"]:
            print(f"   {claim['status']:<12} {claim['sentence']}   ({claim['reason']})")
        if result["note"] != "":
            print("   note (not from the documents):", result["note"])
