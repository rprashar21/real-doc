"""The answer step: build the prompt and call the OpenAI model (Unit 4.7).

The model is passed in by name from settings (OPENAI_MODEL in .env). We do not
guess a default, because model names are retired over time. Use
`list_models()` to see what your account can call.

`ask_openai` uses OpenAI's Responses API (client.responses.create). A fake with the
same signature is used in the tests, so no test ever spends money.
"""

from app.core.config import settings

INSTRUCTIONS = (
    "You answer questions about company documents. Use ONLY the numbered passages "
    "provided. If the passages do not contain the answer, reply exactly: "
    "\"I could not find this in the uploaded documents.\" "
    "Cite the passages you used like [1] or [2]. Keep the answer short."
)


# Turn retrieved hits into the exact text sent to the model. `hits` is a list of
# (score, Document) from vector_store.search. Returns (instructions, user_text).
def build_prompt(question, hits):
    passages = []
    for number, (_score, doc) in enumerate(hits, start=1):
        m = doc.metadata
        where = m.get("section") or (f"page {m['page']}" if m.get("page") is not None else "")
        label = f"{m.get('doc_key', 'unknown')}" + (f", {where}" if where else "")
        passages.append(f"[{number}] ({label})\n{doc.page_content.strip()}")
    user_text = "Passages:\n\n" + "\n\n".join(passages) + f"\n\nQuestion: {question}"
    return INSTRUCTIONS, user_text


def _client():
    from openai import OpenAI  # imported here so tests and other code do not need it

    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set in .env")
    return OpenAI(api_key=settings.OPENAI_API_KEY)


# Returns (answer_text, usage) where usage = {"input_tokens": n, "output_tokens": n}.
def ask_openai(instructions, user_text, model):
    if not model:
        raise RuntimeError("No model chosen. Set OPENAI_MODEL in .env or type one in the sidebar.")
    response = _client().responses.create(model=model, instructions=instructions, input=user_text)
    usage = {
        "input_tokens": getattr(response.usage, "input_tokens", None),
        "output_tokens": getattr(response.usage, "output_tokens", None),
    }
    return response.output_text, usage


# Model ids your key can use (a plain network call, sends only the key).
def list_models():
    return sorted(m.id for m in _client().models.list())
