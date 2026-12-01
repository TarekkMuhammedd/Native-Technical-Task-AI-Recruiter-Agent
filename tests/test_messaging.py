from recruiter.messaging import NOTE_LIMIT, get_templates, render_connection
from recruiter.models import LinkedInProfile
from recruiter.roles import load_role


def test_note_uses_specific_detail_when_it_fits():
    role = load_role("config/roles/senior_accountant.yaml")
    p = LinkedInProfile(id="x", name="Sara Ali", headline="h", current_title="Senior Accountant",
                        current_company="Acme", years_experience=5, location="Cairo",
                        education="B.Com in Accounting", skills=[], certifications=[],
                        notable_detail="d", detail_hook="your VAT compliance review")
    note = render_connection(role, p, get_templates(role)["connection"])
    assert "your VAT compliance review" in note and len(note) <= NOTE_LIMIT