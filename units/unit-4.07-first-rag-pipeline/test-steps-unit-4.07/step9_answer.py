"""STEP 9: answer. Send the prompt to an OpenAI model and get text back.

The API key is read from .env (OPENAI_API_KEY). It is never printed or logged.
The model name comes from the UI box or OPENAI_MODEL in .env. There is no default,
because model names get retired.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]  # repo root: this file is 3 folders deep
load_dotenv(ROOT / ".env")                  # copies .env lines into os.environ


def default_model():
    return os.environ.get("OPENAI_MODEL", "")


# Returns (answer_text, {"input_tokens": n, "output_tokens": n}).
def ask_openai(instructions, user_text, model):
    from openai import OpenAI

    if not model:
        raise RuntimeError("No model chosen: type one in the UI or set OPENAI_MODEL in .env")
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.responses.create(model=model, instructions=instructions, input=user_text)
    usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
    return response.output_text, usage
