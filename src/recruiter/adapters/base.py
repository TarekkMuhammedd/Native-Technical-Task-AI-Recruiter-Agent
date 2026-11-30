from abc import ABC, abstractmethod
from recruiter.models import LinkedInProfile


class LinkedInAdapter(ABC):
    @abstractmethod
    def search(self, query: str, limit: int) -> list[LinkedInProfile]: ...

    @abstractmethod
    def send_invite(self, profile_id: str, note: str) -> bool: ...

    @abstractmethod
    def check_accepted(self, profile_id: str) -> bool: ...

    @abstractmethod
    def send_message(self, profile_id: str, text: str) -> bool: ...

    @abstractmethod
    def get_reply(self, profile_id: str) -> str | None: ...