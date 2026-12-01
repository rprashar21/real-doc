from typing import List,Dict,Any



def summarize_book(all_pages:List[str])->Dict[str, any]:
    """
    this will summarize a book -- light summary for a book

    :param all_pages:
    :return:
    """
    # 1. Chunk the book
    chunks = chunk_pages(all_pages,max_chars=8000)
    summary = {}
    for page in all_pages:
        if not page.strip():
            continue

