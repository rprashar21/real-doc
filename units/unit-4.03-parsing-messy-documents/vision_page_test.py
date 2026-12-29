import base64, anthropic
from dotenv import load_dotenv
load_dotenv()

client = anthropic.Anthropic()
image = base64.standard_b64encode(open("sample.png", "rb").read()).decode()

reply = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=2000,
    messages=[{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image}},
        {"type": "text", "text": "Transcribe this page as Markdown. Keep tables as Markdown tables. "
                                 "Do not add any text that is not on the page."},
    ]}],
)
text = reply.content[0].text
print(text)