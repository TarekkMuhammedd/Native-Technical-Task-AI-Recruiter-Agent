from pathlib import Path
from recruiter.cache import cached_json
from recruiter.models import RoleConfig, SearchProfile

SYSTEM = Path("prompts/intake_system.md").read_text(encoding="utf-8")


def _q(term: str) -> str:
    """Quote multi-word terms for boolean search."""
    term = term.strip()
    return f'"{term}"' if " " in term else term


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for x in items:
        k = x.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(x.strip())
    return out


def _fallback_profile(role: RoleConfig) -> SearchProfile:
    """Deterministic profile built from the config, no LLM call."""
    titles = _dedupe([role.title, *role.title_keywords])
    skills = _dedupe([*role.must_haves, *role.nice_to_haves])

    title_clause = "(" + " OR ".join(_q(t) for t in titles) + ")"
    not_clause = "".join(f" NOT {_q(x)}" for x in role.exclusions)

    queries = [f"{title_clause}{not_clause}"]
    if role.must_haves:
        must_clause = "(" + " OR ".join(_q(m) for m in role.must_haves) + ")"
        queries.append(f"{title_clause} AND {must_clause}{not_clause}")
    if role.degree_keyword:
        queries.append(f"{title_clause} AND {_q(role.degree_keyword)}{not_clause}")

    return SearchProfile(
        titles=titles,
        skills=skills,
        min_years=role.min_years,
        max_years=role.max_years,
        location=", ".join(role.locations),
        must_haves=list(role.must_haves),
        nice_to_haves=list(role.nice_to_haves),
        boolean_queries=queries,
    )


def build_search_profile(role: RoleConfig) -> SearchProfile:
    prompt = (
        f"JOB DESCRIPTION:\n{role.jd_text}\n\n"
        f"MUST-HAVES: {role.must_haves}\n"
        f"NICE-TO-HAVES: {role.nice_to_haves}\n"
        f"TARGET COMPANIES: {role.target_companies}\n"
        f"EXCLUDE (use NOT in queries): {role.exclusions}\n"
        f"YEARS: {role.min_years}-{role.max_years}. LOCATIONS: {role.locations}"
    )
    try:
        return cached_json(prompt, SearchProfile, SYSTEM, key=f"intake::{role.role_id}")
    except Exception:
        # LLM down / bad JSON / no API key -> still produce a usable profile
        return _fallback_profile(role)