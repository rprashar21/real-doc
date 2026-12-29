from pydantic import BaseModel

""" the pages of the documnet or book will be categorize in chunks 
that is we wil chunk the document so say 1 page has 4 chunks of text can be 
"""
class TextChunk(BaseModel):
    index:int
    text: str
    start_char: int
    end_char: int
