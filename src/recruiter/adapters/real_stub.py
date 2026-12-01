import os

from recruiter.adapters.base import LinkedInAdapter
from recruiter.models import LinkedInProfile


class RealLinkedInStub(LinkedInAdapter):
    """Where a real integration would plug in. Intentionally NOT implemented.

    Two realistic options, both only on a dedicated test account:
      1. A third-party cloud automation tool (use its API behind these methods).
      2. A browser agent (e.g. Playwright) driving a logged-in test account.
    Whichever is used, every call must pass through the same caps, delays,
    working hours and pause switch in safety.py and the orchestrator.
    """

    def __init__(self):
        if os.getenv("REAL_LINKEDIN_CONFIRM") != "I_USE_A_TEST_ACCOUNT":
            raise RuntimeError(
                "Real LinkedIn adapter is disabled. Set REAL_LINKEDIN_CONFIRM="
                "I_USE_A_TEST_ACCOUNT only for a dedicated test account.")

    def search(self, query: str, limit: int) -> list[LinkedInProfile]:
        raise NotImplementedError("Run the Boolean query via the chosen tool; map results to LinkedInProfile.")

    def send_invite(self, profile_id: str, note: str) -> bool:
        raise NotImplementedError("Send the connection request with the (<= note limit) note.")

    def check_accepted(self, profile_id: str) -> bool:
        raise NotImplementedError("Check whether the connection was accepted.")

    def send_message(self, profile_id: str, text: str) -> bool:
        raise NotImplementedError("Send a direct message to an accepted connection.")

    def get_reply(self, profile_id: str) -> str | None:
        raise NotImplementedError("Return the latest inbound message from this person, if any.")