import sys
from recruiter.roles import load_role
from recruiter.adapters.mock import MockLinkedIn
from recruiter.messaging import (get_templates, render_connection, render_job,
                                 render_followup, NOTE_LIMIT)
from recruiter.approval import approve, is_approved

role = load_role(sys.argv[1] if len(sys.argv) > 1 else "config/roles/senior_accountant.yaml")
profiles = MockLinkedIn().profiles
tpl = get_templates(role)
sample = profiles[0]

print(f"Role: {role.title} | method: {role.apply_method.value} | language: {role.language}")
print(f"Client confidential: {role.client_confidential}\n")

note = render_connection(role, sample, tpl["connection"])
print(f"--- CONNECTION NOTE ({len(note)}/{NOTE_LIMIT} chars) ---\n{note}\n")
print(f"--- JOB MESSAGE ---\n{render_job(role, sample, tpl['job'])}\n")
print(f"--- FOLLOW-UP ---\n{render_followup(role, sample, tpl['followup'])}\n")

notes = [render_connection(role, p, tpl["connection"]) for p in profiles]
cut = sum(n.endswith("…") for n in notes)
print(f"Checked {len(notes)} candidates: longest note {max(map(len, notes))} chars, truncated: {cut}")

if is_approved(role):
    print("Already approved (templates unchanged since approval).")
elif input("\nApprove these messages for this role? (y/n): ").strip().lower() == "y":
    approve(role)
    print("Approved. The agent can now run for this role.")
else:
    print("Not approved. Edit config/templates.yaml or the role file and run this again.")