from pathlib import Path
from recruiter.roles import load_role
from recruiter.adapters.mock import MockLinkedIn
from recruiter.messaging import (get_templates, render_connection, render_job,
                                 render_followup, NOTE_LIMIT)
from recruiter.models import ApplyMethod

base = load_role("config/roles/senior_accountant.yaml")
sample = MockLinkedIn().profiles[0]
values = {"website": base.apply_value, "email": "careers@example.com", "linkedin_chat": ""}

out = ["# Message templates: 3 messages x 3 apply methods x EN/AR\n",
       f"Examples are rendered for a synthetic candidate: {sample.name}. "
       f"Connection notes are limited to {NOTE_LIMIT} characters.\n"]
for lang in ("en", "ar"):
    for method in ("website", "email", "linkedin_chat"):
        role = base.model_copy(update={"language": lang, "apply_method": ApplyMethod(method),
                                       "apply_value": values[method]})
        tpl = get_templates(role)
        note = render_connection(role, sample, tpl["connection"])
        out += [f"\n## {lang.upper()} / {method}\n",
                f"**Connection note** ({len(note)} chars):\n\n> {note}\n",
                f"**Job message:**\n\n> {render_job(role, sample, tpl['job'])}\n",
                f"**Follow-up:**\n\n> {render_followup(role, sample, tpl['followup'])}\n"]

Path("docs").mkdir(exist_ok=True)
Path("docs/message_templates.md").write_text("\n".join(out), encoding="utf-8")
print("Saved docs/message_templates.md")