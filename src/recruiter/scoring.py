import csv
import re
from pydantic import BaseModel
from recruiter.cache import cached_json
from recruiter.models import LinkedInProfile, RoleConfig, SearchProfile
import os

USE_LLM_REASONS = os.getenv("LLM_REASONS", "1") == "1"

CERTS = ["CPA", "CMA", "ACCA"]
ERPS = ["SAP", "Oracle", "Dynamics", "ERP"]

REASON_SYSTEM = """You write one-line recruiter notes explaining a candidate's match score.
Rules: use ONLY the facts given for each candidate. Never invent facts.
One sentence, max 22 words: name the strongest match, and the main gap if there is one."""


class ReasonItem(BaseModel):
    id: str
    reason: str


class ReasonBatch(BaseModel):
    items: list[ReasonItem]


def has_term(text: str, term: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.I))


def hard_filter(role: RoleConfig, p: LinkedInProfile) -> str | None:
    """Return a rejection reason, or None if the candidate passes all must-haves."""
    if any(has_term(p.current_company, x) for x in role.exclusions):
        return "excluded company"
    if not (role.min_years <= p.years_experience <= role.max_years):
        return f"{p.years_experience} yrs outside {role.min_years}-{role.max_years}"
    if role.locations and not any(l.lower() in p.location.lower() for l in role.locations):
        return f"location: {p.location}"
    if role.degree_keyword and role.degree_keyword.lower() not in p.education.lower():
        return f"degree: {p.education}"
    if role.title_keywords and not any(k.lower() in p.current_title.lower() for k in role.title_keywords):
        return f"title not relevant: {p.current_title}"
    return None


def rubric(role: RoleConfig, search: SearchProfile, p: LinkedInProfile) -> dict[str, int]:
    b = {"meets must-haves": 50}
    b["target employer"] = 15 if any(has_term(p.current_company, t) for t in role.target_companies) else 0
    cert = 0
    for c in p.certifications:
        if any(has_term(c, k) for k in CERTS):
            cert = max(cert, 7 if "in progress" in c.lower() else 15)
    b["CPA/CMA"] = cert
    blob = " ".join(p.skills + [p.headline])
    b["ERP"] = 10 if any(has_term(blob, e) for e in ERPS) else 0
    wanted = [s.lower() for s in search.skills]
    hits = sum(1 for s in p.skills if any(w in s.lower() or s.lower() in w for w in wanted))
    b["skills match"] = min(10, hits * 3)
    return b


def _fallback_reason(p, b):
    bits = [k for k, v in b.items() if v and k != "meets must-haves"]
    return f"{p.years_experience} yrs as {p.current_title}; strengths: {', '.join(bits) or 'meets must-haves only'}."


def _write_reasons(role, scored):
    """Fill the 'reason' field for each row; LLM is optional (LLM_REASONS=0 skips it)."""
    for i in range(0, len(scored), 10):
        batch = scored[i:i + 10]
        reasons = {}
        if USE_LLM_REASONS:
            lines = [
                f"id={r['p'].id} | {r['p'].current_title} at {r['p'].current_company} | "
                f"{r['p'].years_experience} yrs | certs={r['p'].certifications} | "
                f"skills={r['p'].skills} | score={r['score']} | points={r['breakdown']}"
                for r in batch
            ]
            prompt = (f"Role: {role.title}. Nice-to-haves: {role.nice_to_haves}.\n"
                      "Candidates:\n" + "\n".join(lines) +
                      "\nReturn one item per candidate with its id and reason.")
            print(f"[scoring] writing reasons for candidates {i + 1}-{i + len(batch)}...")
            try:
                out = cached_json(prompt, ReasonBatch, REASON_SYSTEM)
                reasons = {x.id: x.reason for x in out.items}
            except Exception as e:
                print(f"[scoring] LLM failed ({e}); using fallback reasons")
        for r in batch:
            r["reason"] = reasons.get(r["p"].id) or _fallback_reason(r["p"], r["breakdown"])


            
def rank_candidates(role, search, profiles, already_contacted=frozenset()):
    scored, rejected = [], []
    for p in profiles:
        if p.id in already_contacted:
            rejected.append({"id": p.id, "name": p.name, "why": "already contacted"})
            continue
        why = hard_filter(role, p)
        if why:
            rejected.append({"id": p.id, "name": p.name, "why": why})
            continue
        b = rubric(role, search, p)
        scored.append({"p": p, "score": sum(b.values()), "breakdown": b})
    scored.sort(key=lambda r: (-r["score"], r["p"].name))
    selected = scored[:role.target_count]
    _write_reasons(role, selected)
    return selected, rejected


def save_csv(selected, rejected, ranked_path="samples/ranked_output.csv",
             rejected_path="samples/rejected.csv"):
    with open(ranked_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["rank", "id", "name", "title", "company", "years", "score", "reason"])
        for i, r in enumerate(selected, 1):
            p = r["p"]
            w.writerow([i, p.id, p.name, p.current_title, p.current_company,
                        p.years_experience, r["score"], r["reason"]])
    with open(rejected_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "why"])
        w.writeheader()
        w.writerows(rejected)