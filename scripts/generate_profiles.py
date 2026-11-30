import json
from pathlib import Path
from pydantic import BaseModel
from recruiter.llm import ask_json
from recruiter.models import LinkedInProfile


class Batch(BaseModel):
    profiles: list[LinkedInProfile]


PROMPT = """Generate {n} FAKE but realistic LinkedIn profiles of accountants based in Egypt
(mostly Cairo, a few in Alexandria or Giza). These are synthetic test data.
Mix of quality: ~8 strong matches for a Senior Accountant (4-6 years, accounting degree,
Big 4 / FMCG / bank background, CPA or CMA, ERP like SAP/Oracle), ~4 medium, ~3 weak
(too junior, wrong field, or wrong city). Include 1-2 who currently work at "Delta Foods"
(the client). Egyptian names. 'notable_detail' must be one specific, believable detail
(e.g., a recent audit project, certification, volunteer work). Use ids like p{start}...
"""

all_profiles = []
for i in range(2):
    batch = ask_json(PROMPT.format(n=15, start=i * 15 + 1), Batch)
    all_profiles += batch.profiles

for idx, p in enumerate(all_profiles, 1):
    p.id = f"p{idx:03d}"

Path("samples").mkdir(exist_ok=True)
Path("samples/profiles.json").write_text(
    json.dumps([p.model_dump() for p in all_profiles], indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print(f"Saved {len(all_profiles)} profiles")