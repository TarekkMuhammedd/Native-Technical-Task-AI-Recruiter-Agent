import hashlib
import json
from datetime import datetime
from pathlib import Path

from recruiter.adapters.base import LinkedInAdapter
from recruiter.models import LinkedInProfile

ACCEPT_RATE = 0.5
# Cumulative bands over a per-candidate hash in [0, 1). Above the last band: no reply (40%),
# so the follow-up path is exercised.
REPLY_BANDS = [
    (0.20, "Yes, I'm interested, thanks for reaching out!"),
    (0.35, "Thanks, but I'm not looking right now."),
    (0.50, "Is this role onsite or hybrid? What are the working hours?"),
    (0.60, "What salary range are you offering?"),
]


class MockLinkedIn(LinkedInAdapter):
    """Simulated LinkedIn. Stateless: decisions come from a hash of the candidate id,
    so results are identical across separate runs. Optional outbox file for demos."""

    def __init__(self, path: str = "samples/profiles.json", seed: int = 42, outbox_path=None):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.profiles = [LinkedInProfile(**p) for p in data]
        self.seed = seed
        self.outbox = Path(outbox_path) if outbox_path else None

    def _u(self, pid: str, salt: str) -> float:
        h = hashlib.sha256(f"{self.seed}|{pid}|{salt}".encode()).hexdigest()
        return int(h[:8], 16) / 0x100000000

    def _log(self, pid: str, kind: str, text: str) -> None:
        if not self.outbox:
            return
        self.outbox.parent.mkdir(parents=True, exist_ok=True)
        with open(self.outbox, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                                "profile_id": pid, "kind": kind, "text": text},
                               ensure_ascii=False) + "\n")

    def search(self, query: str, limit: int) -> list[LinkedInProfile]:
        return self.profiles[:limit]

    def send_invite(self, profile_id: str, note: str) -> bool:
        self._log(profile_id, "invite", note)
        return True

    def check_accepted(self, profile_id: str) -> bool:
        return self._u(profile_id, "accept") < ACCEPT_RATE

    def send_message(self, profile_id: str, text: str) -> bool:
        self._log(profile_id, "message", text)
        return True

    def get_reply(self, profile_id: str) -> str | None:
        u = self._u(profile_id, "reply")
        for limit, text in REPLY_BANDS:
            if u < limit:
                return text
        return None