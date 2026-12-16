import re
import sys
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader


def add_func(x:int,y:int)->int:
    return x+y

print("Hello, World!")
print(add_func(2,3))


# Step 1: read the raw text of every page
def read_pages(path: str) -> list[str]:
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")  # None means no text found on the page
    return pages


# Step 2: clean the text of one page
def clean_text(text: str) -> str:
    lines = [line.strip() for line in text.split("\n")]  # remove spaces at line ends
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)  # keep at most one blank line in a row
    return text.strip()


# Step 3: attach details to each page
def load_pdf(path: str) -> list[dict]:
    reader = PdfReader(path)
    title = (reader.metadata.title if reader.metadata else None) or Path(path).stem
    date = datetime.fromtimestamp(Path(path).stat().st_mtime).date().isoformat()

    pages = []
    for number, raw_text in enumerate(read_pages(path), start=1):
        pages.append({
            "text": clean_text(raw_text),
            "title": title,
            "source": path,
            "date": date,
            "page": number,
        })
    return pages


if __name__ == "__main__":
    # Usage (from the repo root): python3 units/unit-4.02-loading-cleaning/scratch/main_rag.py <file.pdf>
    for page in load_pdf(sys.argv[1]):
        print(f"--- page {page['page']} | {page['title']} | {page['date']}")
        print(page["text"][:300])
        print()
