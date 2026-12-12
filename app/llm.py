import os
import time
import uuid

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, BadRequestError

load_dotenv()

MODEL = os.environ.get("LLM_MODEL", "gemini-2.0-flash")
MIN_GAP = float(os.environ.get("LLM_MIN_GAP", "0"))   # seconds between calls
_client = OpenAI(
    base_url=os.environ.get("LLM_BASE_URL"),
    api_key=os.environ.get("LLM_API_KEY"),
)
_last_call = 0.0


def chat(messages: list, tools: list | None = None, max_tokens: int = 800):
    """The ONLY function in the project that talks to a model provider."""
    global _last_call
    kwargs = dict(model=MODEL, messages=messages, max_tokens=max_tokens, temperature=0)
    if tools:
        kwargs["tools"] = tools

    start = time.perf_counter()
    resp = None
    for attempt in range(4):                      # bounded retries
        wait = MIN_GAP - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        try:
            _last_call = time.monotonic()
            resp = _client.chat.completions.create(**kwargs)
            break
        except RateLimitError:
            time.sleep(10 * (attempt + 1))
        except BadRequestError:
            if attempt == 3:
               raise
            time.sleep(1)    
  

    msg = resp.choices[0].message
    usage = resp.usage
    return {
        "text": msg.content or "",
        "tool_calls": [
            {"id": tc.id or "call_" + uuid.uuid4().hex[:8],
             "name": tc.function.name, "arguments": tc.function.arguments}
            for tc in (msg.tool_calls or [])
        ],
        "latency": time.perf_counter() - start,
        "input_tokens": getattr(usage, "prompt_tokens", 0) or 0,
        "output_tokens": getattr(usage, "completion_tokens", 0) or 0,
    }