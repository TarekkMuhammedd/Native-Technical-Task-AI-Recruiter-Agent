import random
from pathlib import Path
import yaml

LIMITS_FILE = Path("config/limits.yaml")
PAUSE_FILE = Path("data/PAUSED")
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def load_limits(path=LIMITS_FILE) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def is_paused() -> bool:
    return PAUSE_FILE.exists()


def set_paused(flag: bool) -> None:
    if flag:
        PAUSE_FILE.parent.mkdir(parents=True, exist_ok=True)
        PAUSE_FILE.write_text("paused", encoding="utf-8")
    elif PAUSE_FILE.exists():
        PAUSE_FILE.unlink()


def in_active_window(limits, now) -> bool:
    return (DAYS[now.weekday()] in limits["active_days"]
            and limits["active_start_hour"] <= now.hour < limits["active_end_hour"])


def human_delay(limits, rng: random.Random) -> float:
    return rng.uniform(limits["min_delay_seconds"], limits["max_delay_seconds"])