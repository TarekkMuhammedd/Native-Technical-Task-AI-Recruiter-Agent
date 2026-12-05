import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from recruiter.models import RoleConfig

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}$")

ROLE_TEMPLATE = '''# New role for the AI Recruiter.
# Fill every REPLACE value (or delete that line), then upload this file in the dashboard.
role_id: new-role-001            # unique: lowercase letters, digits and hyphens only
title: REPLACE job title
title_ar: ""                     # optional, needed only for Arabic outreach
client_name: REPLACE client name
client_confidential: true        # true = messages say "a Native client"
apply_method: website            # website | email | linkedin_chat
apply_value: REPLACE link or email   # leave empty for linkedin_chat
language: en                     # en | ar
sender_name: ""
target_count: 20                 # how many candidates to contact
min_years: 3
max_years: 6
locations: [Cairo, Giza]
degree_keyword: accounting       # must appear in the education field; empty = no filter
title_keywords: []               # current job title must contain one of these; empty = no filter
skills: []
must_haves:
  - REPLACE must-have 1
nice_to_haves:
  - REPLACE nice-to-have 1
target_companies: []
exclusions: []                   # the client and its sister companies
role_summary: "REPLACE one or two sentences taken from the job description"
role_summary_ar: ""
faq:                             # answer only what the job description states; delete the rest
  location: "REPLACE"
  working_hours: "REPLACE"
  role_type: "REPLACE"
faq_ar: {}
jd_text: |
  REPLACE the full job description here
'''


def load_role(path: str) -> RoleConfig:
    return RoleConfig(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def validate_role_text(raw: str, existing_ids) -> tuple[list[str], list[str], RoleConfig | None]:
    """Check an uploaded role file. Returns (errors, warnings, role). role is None if any error."""
    errors, warnings = [], []
    if "REPLACE" in raw:
        errors.append('The file still contains "REPLACE" placeholders: fill them in or delete those lines.')
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        return errors + ["The file is not valid YAML: " + str(e)[:200]], warnings, None
    if not isinstance(data, dict):
        return errors + ["The file must be a list of fields written as key: value."], warnings, None

    unknown = sorted(set(map(str, data)) - set(RoleConfig.model_fields))
    if unknown:
        warnings.append("Unknown fields will be ignored: " + ", ".join(unknown))
    try:
        role = RoleConfig(**data)
    except ValidationError as e:
        for x in e.errors():
            errors.append(f"{'.'.join(str(p) for p in x['loc'])}: {x['msg']}")
        return errors, warnings, None
    except Exception as e:
        return errors + ["Could not read the role: " + str(e)[:200]], warnings, None

    if not ID_RE.match(role.role_id):
        errors.append("role_id must be 3 to 61 characters: lowercase letters, digits and hyphens only.")
    elif role.role_id in existing_ids:
        errors.append(f'A role with role_id "{role.role_id}" already exists. Use a new role_id.')
    elif role.role_id == "new-role-001":
        errors.append("Change the role_id from the template value.")

    method, value = role.apply_method.value, role.apply_value.strip()
    if method in ("website", "email") and not value:
        errors.append("apply_value is required for the website and email methods.")
    if method == "email" and value and "@" not in value:
        errors.append("apply_value must be an email address for the email method.")
    if method == "website" and value and not value.startswith("http"):
        errors.append("apply_value must be a link starting with http for the website method.")
    if role.language not in ("en", "ar"):
        errors.append('language must be "en" or "ar".')
    summary = role.role_summary_ar if role.language == "ar" else role.role_summary
    if not summary.strip():
        errors.append("The role summary for the chosen language is required: it appears in the job message.")
    if role.language == "ar" and not role.title_ar.strip():
        errors.append("title_ar is required for Arabic outreach.")
    if role.min_years > role.max_years:
        errors.append("min_years cannot be greater than max_years.")
    if role.target_count < 1:
        errors.append("target_count must be at least 1.")

    faq = role.faq_ar if role.language == "ar" else role.faq
    if not faq:
        warnings.append("No FAQ for this language: every candidate question will go to a human.")
    if not role.title_keywords:
        warnings.append("No title_keywords: candidates are not filtered by job title.")
    if not role.exclusions:
        warnings.append("No exclusions: add the client and its sister companies so their staff are never contacted.")
    if role.target_count > 60:
        warnings.append("target_count is high compared with the invitation caps: the role will take many days.")
    return errors, warnings, (role if not errors else None)