"""STEP 8: prompt. Decide whether to ask the model at all, and build the exact text we send.

The model never sees vectors or scores. It sees only this text: instructions, the
numbered passages, and the question.
"""

NOT_FOUND = "I could not find this in the uploaded documents."

# Unit 4.8: the answer must say where each claim came from, and keep anything the model
# adds on its own on a separate, labelled line. Step 10 checks both.
NOTE_MARKER = "Note (not from the documents):"

INSTRUCTIONS = (
    "You answer questions about company documents. Use ONLY the numbered passages "
    "provided. If the passages do not contain the answer, reply exactly: "
    f'"{NOT_FOUND}" '
    "Otherwise answer in short sentences and end EVERY sentence with the number of the "
    "passage it comes from, like [1] or [2]. Never cite a passage that does not say it. "
    f'If you add anything that is not in the passages, put it on its own last line starting with "{NOTE_MARKER}". '
    "Otherwise write no note."
)


# Where did this passage come from? A markdown section, a PDF page, or just the file.
def passage_label(meta):
    place = meta.get("section", "")
    if place == "" and "page" in meta:
        place = "page " + str(meta["page"])

    label = meta["doc_key"]
    if place != "":
        label = label + ", " + place
    return label


# If even the best passage is a weak match, skip the model: it would guess from noise.
def too_weak(hits, floor):
    return not hits or hits[0]["score"] < floor


# Returns (instructions, user_text). Both go to the model exactly as built here.
def build_prompt(question, hits):
    passages = []
    for number, hit in enumerate(hits, start=1):
        label = passage_label(hit["meta"])
        passages.append("[" + str(number) + "] (" + label + ")\n" + hit["text"].strip())

    user_text = "Passages:\n\n" + "\n\n".join(passages) + "\n\nQuestion: " + question
    return INSTRUCTIONS, user_text
