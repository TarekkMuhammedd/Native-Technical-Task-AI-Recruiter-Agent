from pathlib import Path
from recruiter.cache import cached_json
from recruiter.models import RoleConfig, SearchProfile

SYSTEM = Path("prompts/intake_system.md").read_text(encoding="utf-8")


def _fallback_profile(role: RoleConfig) -> SearchProfile:
    """Deterministic profile built from the config, no LLM call."""
    return SearchProfile(
        # required_skills=role.must_haves,
        # preferred_skills=role.nice_to_haves,
        # target_companies=role.target_companies,
        # exclusions=role.exclusions,
        # locations=role.locations,
        # min_years=role.min_years, max_years=role.max_years,
        # queries=[" ".join(role.must_haves[:3])],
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
    return cached_json(prompt, SearchProfile, SYSTEM, key=f"intake::{role.role_id}")