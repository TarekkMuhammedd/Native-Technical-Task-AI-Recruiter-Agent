import datetime
import hashlib
import json
from pathlib import Path
from recruiter.messaging import get_templates
from recruiter.models import RoleConfig

APPROVAL_DIR = Path("data/approvals")


def _fingerprint(role: RoleConfig) -> str:
    payload = {
        "templates": get_templates(role), "title": role.title, "client": role.client_name,
        "confidential": role.client_confidential, "method": role.apply_method.value,
        "apply_value": role.apply_value, "language": role.language,
        "summary": role.role_summary, "sender": role.sender_name,
        "faq": role.faq, "faq_ar": role.faq_ar,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def approve(role: RoleConfig) -> None:
    APPROVAL_DIR.mkdir(parents=True, exist_ok=True)
    (APPROVAL_DIR / f"{role.role_id}.json").write_text(json.dumps({
        "role_id": role.role_id, "fingerprint": _fingerprint(role),
        "approved_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }, indent=2), encoding="utf-8")


def is_approved(role: RoleConfig) -> bool:
    f = APPROVAL_DIR / f"{role.role_id}.json"
    if not f.exists():
        return False
    return json.loads(f.read_text(encoding="utf-8")).get("fingerprint") == _fingerprint(role)