import json
from pathlib import Path
from recruiter.models import SearchProfile

path = Path("data/cache.json")
cache = json.loads(path.read_text(encoding="utf-8"))
print(len(cache), "entries in cache")

found = next((v for v in cache.values() if isinstance(v, dict) and "boolean_queries" in v), None)
if not found:
    print("No search profile in the cache. The code-built fallback will be used instead.")
else:
    SearchProfile.model_validate(found)
    cache["intake::senior-accountant-001"] = found
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Recovered the search profile and saved it under the role key.")