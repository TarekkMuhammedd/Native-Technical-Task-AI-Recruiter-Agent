import json
import os
import re
import time
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
_client = None


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _call(**kwargs):
    """Call the API with retries (free tier is rate-limited)."""
    for attempt in range(4):
        try:
            return _get_client().interactions.create(model=MODEL, **kwargs)
        except Exception as e:
            if attempt == 3:
                raise
            wait = 10 * (attempt + 1)
            print(f"[llm] error: {e}\n[llm] retrying in {wait}s...")
            time.sleep(wait)


def _with_system(prompt: str, system: str | None) -> str:
    # System text is placed at the top of the input to keep this code simple.
    return f"{system}\n\n---\n\n{prompt}" if system else prompt


def ask_text(prompt: str, system: str | None = None) -> str:
    return _call(input=_with_system(prompt, system)).output_text.strip()


def ask_json(prompt: str, schema: type[BaseModel], system: str | None = None):
    schema_str = json.dumps(schema.model_json_schema())
    full = (
        _with_system(prompt, system)
        + "\n\nReturn ONLY a valid JSON object matching this JSON schema. "
        + "No markdown, no explanation.\n"
        + schema_str
    )
    text = _call(input=full).output_text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    return schema.model_validate(json.loads(text))