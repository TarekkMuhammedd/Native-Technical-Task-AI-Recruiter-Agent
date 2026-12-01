import json
import random
from pathlib import Path
from recruiter.adapters.base import LinkedInAdapter
from recruiter.models import LinkedInProfile


class MockLinkedIn(LinkedInAdapter):
    """Simulated LinkedIn for safe, repeatable demos. No real accounts touched."""

    REPLIES = [
        "Yes, I'm interested, thanks for reaching out!",
        "Thanks, but I'm not looking right now.",
        "Is this role onsite or hybrid? What are the working hours?",
        "What salary range are you offering?",
        None,
        None,
    ]

    def __init__(self, path: str = "samples/profiles.json", seed: int = 42):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.profiles = [LinkedInProfile(**p) for p in data]
        self.rng = random.Random(seed)
        self.invited: dict[str, str] = {}
        self.accepted: dict[str, bool] = {}
        self.replies: dict[str, str | None] = {}
        self.sent_log: list[tuple[str, str]] = []

    def search(self, query: str, limit: int) -> list[LinkedInProfile]:
        return self.profiles[:limit]

    def send_invite(self, profile_id: str, note: str) -> bool:
        self.invited[profile_id] = note
        self.accepted[profile_id] = self.rng.random() < 0.4  # ~40% accept
        return True

    def check_accepted(self, profile_id: str) -> bool:
        return self.accepted.get(profile_id, False)

    def send_message(self, profile_id: str, text: str) -> bool:
        self.sent_log.append((profile_id, text))
        self.replies[profile_id] = self.rng.choice(self.REPLIES)
        return True

    def get_reply(self, profile_id: str) -> str | None:
        return self.replies.get(profile_id)