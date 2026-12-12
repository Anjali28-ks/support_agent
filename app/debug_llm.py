import os
from dotenv import load_dotenv
from openai import OpenAI, BadRequestError

load_dotenv()
print("URL  :", os.environ.get("LLM_BASE_URL"))
print("MODEL:", repr(os.environ.get("LLM_MODEL")))

client = OpenAI(base_url=os.environ.get("LLM_BASE_URL"),
                api_key=os.environ.get("LLM_API_KEY"))
try:
    r = client.chat.completions.create(
        model=os.environ.get("LLM_MODEL"),
        messages=[{"role": "user", "content": "Say hello."}],
        max_tokens=50,
    )
    print("OK:", r.choices[0].message.content)
except BadRequestError as e:
    print("400 BODY:", e.response.text)