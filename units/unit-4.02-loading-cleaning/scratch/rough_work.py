import re
from collections import Counter
from pathlib import Path
from typing import Set


# copy of clean_text from chatbot_rag.py, to experiment with here
def clean_text(text):
    text = text.replace("\x00", "")  # null characters
    text = re.sub(r"[ \t]+\n", "\n", text)  # spaces/tabs at end of a line
    text = re.sub(r"\n{3,}", "\n\n", text)  # 3+ newlines -> one blank line
    return text.strip()  # trim start and end


# step 2 sketch: remove headers/footers/page numbers.
# For now a "document" is just a list of page strings, no PDF needed.
def remove_repeated_lines(pages, threshold=0.5):
    # 1) a header/footer repeats on most pages, so we need at least 3 pages to judge
    repeated = set()
    if len(pages) >= 3:
        counts = Counter()  # like a   dict: line -> how many pages it appears on
        for page in pages:
            lines_on_page = set()  # a set keeps each line only once per page
            for line in page.split("\n"):
                lines_on_page.add(line.strip())
            counts.update(lines_on_page)  # add 1 for each distinct line

        # 2) keep lines seen on more than half the pages (and ignore blank lines)
        for line, number_of_pages in counts.items():
            if line != "" and number_of_pages > len(pages) * threshold:
                repeated.add(line)

    # 3) rebuild each page without those lines and without bare page numbers
    cleaned_pages = []
    for page in pages:
        kept_lines = []
        for line in page.split("\n"):
            stripped = line.strip()
            if stripped in repeated:
                continue  # skip this line, go to the next one
            if re.fullmatch(r"(page\s*)?\d+(\s*of\s*\d+)?", stripped, re.IGNORECASE):
                continue  # "3", "Page 3", "Page 3 of 10"
            kept_lines.append(line)
        cleaned_pages.append("\n".join(kept_lines))
    return cleaned_pages


def demo_repeated_lines():
    pages = [
        "ACME Handbook\nLeave policy\nYou get 25 days.\nConfidential\nPage 1 of 3",
        "ACME Handbook\nSick days\nCall your manager.\nConfidential\nPage 2 of 3",
        "ACME Handbook\nExpenses\nKeep receipts.\nConfidential\nPage 3 of 3",
    ]
    for before, after in zip(pages, remove_repeated_lines(pages)):
        print("before:", repr(before))
        print("after: ", repr(after), "\n")


# load a document and clean the messy stuuff
def load_document(folder_path: str):
    folder_path = Path(folder_path)

    if not folder_path.exists():
        raise ValueError(f"Folder path {folder_path} does not exist.")


def main():
    document = load_document("./documents")

    # the same messy sample I tested with; change it and re-run
    raw = "  # Title  \n\n\n\n- item one   \n- item two\x00\n\n\n\nEnd.  \n\n"
    print("before:", repr(raw))
    print("after: ", repr(clean_text(raw)))


if __name__ == "__main__":
    text = "sacbcilsudsk \n ahdasjdhs \n"
    pages = [
    "ACME Handbook\nLeave policy\nYou get 25 days.\nConfidential\nPage 1 of 3",
    "ACME Handbook\nSick days\nCall your manager.\nConfidential\nPage 2 of 3",
    "ACME Handbook\nExpenses\nKeep receipts.\nConfidential\nPage 3 of 3",
]
    for page in pages:
        set_list =set()
        for line in page.split("\n"):
            set_list.add(line.strip())


    print("Set of lines from pages:", " ".join(set_list))
    print(text)
    demo_repeated_lines()
    main()
