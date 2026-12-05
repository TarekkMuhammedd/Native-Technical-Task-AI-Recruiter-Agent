from pathlib import Path

import yaml

from recruiter.roles import ROLE_TEMPLATE, validate_role_text

GOOD = Path("config/roles/financial_analyst.yaml").read_text(encoding="utf-8")
DATA = yaml.safe_load(GOOD)


def dump(**changes):
    d = dict(DATA)
    d.update(changes)
    return yaml.safe_dump(d, allow_unicode=True)


def test_template_is_rejected_until_filled():
    errors, _, role = validate_role_text(ROLE_TEMPLATE, set())
    assert errors and role is None


def test_existing_role_file_is_valid_with_a_new_id():
    errors, _, role = validate_role_text(GOOD, set())
    assert errors == [] and role.role_id == "financial-analyst-001"


def test_duplicate_id_is_rejected():
    errors, _, _ = validate_role_text(GOOD, {"financial-analyst-001"})
    assert any("already exists" in e for e in errors)


def test_bad_id_and_missing_apply_value_are_rejected():
    assert validate_role_text(dump(role_id="Bad ID!"), set())[0]
    errors, _, _ = validate_role_text(dump(apply_value=""), set())
    assert any("apply_value" in e for e in errors)


def test_broken_yaml_is_rejected():
    assert validate_role_text("a: [unclosed", set())[0]