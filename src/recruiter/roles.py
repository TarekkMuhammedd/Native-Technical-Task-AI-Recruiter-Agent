from pathlib import Path
import yaml
from recruiter.models import RoleConfig


def load_role(path: str) -> RoleConfig:
    return RoleConfig(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))