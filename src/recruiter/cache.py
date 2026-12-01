import hashlib
import json
from pathlib import Path
from recruiter.llm import ask_json

CACHE_FILE = Path("data/cache.json")


def _load() -> dict:
    return json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}


def cache_get(key, schema):
    """Return a cached result, or None if there isn't one. Never calls the LLM."""
    cache = _load()
    return schema.model_validate(cache[key]) if key in cache else None


def cached_json(prompt, schema, system=None, key=None):
    key = key or hashlib.sha256(f"{schema.__name__}|{system}|{prompt}".encode()).hexdigest()
    cache = _load()
    if key in cache:
        return schema.model_validate(cache[key])
    result = ask_json(prompt, schema, system)
    cache[key] = result.model_dump()
    CACHE_FILE.parent.mkdir(exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return result