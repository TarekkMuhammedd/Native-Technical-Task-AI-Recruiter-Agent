import os
import re
from pathlib import Path
import yaml
from recruiter.models import LinkedInProfile, RoleConfig

TEMPLATES_FILE = Path("config/templates.yaml")
NOTE_LIMIT = int(os.getenv("NOTE_LIMIT", "200"))  # 200 free accounts, 300 Premium
CITY_AR = {"Cairo": "القاهرة", "Giza": "الجيزة", "Alexandria": "الإسكندرية"}
KINDS = ("connection", "job", "followup")


def get_templates(role: RoleConfig) -> dict[str, str]:
    data = yaml.safe_load(TEMPLATES_FILE.read_text(encoding="utf-8"))
    return {k: data[k][role.language][role.apply_method.value] for k in KINDS}


def _company(role: RoleConfig) -> str:
    if not role.client_confidential:
        return role.client_name
    return "أحد عملاء Native" if role.language == "ar" else "a Native client"


def _city(role: RoleConfig) -> str:
    city = role.locations[0] if role.locations else ""
    return CITY_AR.get(city, city) if role.language == "ar" else city


def _cert(p: LinkedInProfile) -> str | None:
    for c in p.certifications:
        if "in progress" not in c.lower():
            return c
    return None


def _hook_options(p: LinkedInProfile, lang: str) -> list[str]:
    """Most specific first; render_connection picks the first one that fits the limit."""
    cert = _cert(p)
    detail = getattr(p, "detail_hook", "") if lang != "ar" else ""   # detail hooks: English only
    if lang == "ar":
        base = f"عملك كـ {p.current_title} في {p.current_company}"
        opts = [base + (f" وشهادة {cert}" if cert else ""), base, f"عملك في {p.current_company}"]
    else:
        base = f"your work as {p.current_title} at {p.current_company}"
        opts = [base + (f" and your {cert}" if cert else ""), base, f"your work at {p.current_company}"]
    if detail:
        opts.insert(0, detail)
    return list(dict.fromkeys(opts))


def _fill(template: str, role: RoleConfig, p: LinkedInProfile, hook: str = "") -> str:
    ar = role.language == "ar"
    text = template.format(
        first_name=p.name.split()[0],
        hook=hook,
        title=(role.title_ar or role.title) if ar else role.title,
        city=_city(role),
        company=_company(role),
        sender=role.sender_name or ("مسؤول توظيف" if ar else "a recruiter"),
        summary=role.role_summary_ar if ar else role.role_summary,
        apply_value=role.apply_value,
    )
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def render_connection(role, p, template, limit: int = NOTE_LIMIT) -> str:
    """Longest personalized hook that fits; shorter hook if needed; truncate as a last resort."""
    options = _hook_options(p, role.language)
    for hook in options:
        text = _fill(template, role, p, hook)
        if len(text) <= limit:
            return text
    text = _fill(template, role, p, options[-1])
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def render_job(role, p, template) -> str:
    return _fill(template, role, p)


def render_followup(role, p, template) -> str:
    return _fill(template, role, p)