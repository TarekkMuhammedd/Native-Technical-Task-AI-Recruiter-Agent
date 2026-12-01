import os


def get_adapter():
    """LINKEDIN_ADAPTER=mock (default) or real. The mock is what the demo uses."""
    kind = os.getenv("LINKEDIN_ADAPTER", "mock")
    if kind == "mock":
        from recruiter.adapters.mock import MockLinkedIn
        return MockLinkedIn(outbox_path="data/mock_outbox.jsonl")
    if kind == "real":
        from recruiter.adapters.real_stub import RealLinkedInStub
        return RealLinkedInStub()
    raise ValueError(f"Unknown LINKEDIN_ADAPTER: {kind}")