import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "src")
os.environ.setdefault("LLM_REASONS", "0")
os.environ.setdefault("INTAKE_LLM", "0")

from recruiter.adapters.factory import get_adapter
from recruiter.orchestrator import Orchestrator
from recruiter.roles import load_role
from recruiter.safety import load_limits
from recruiter.sheets import push_to_sheet
from recruiter.store import DB_PATH, Store


def cairo_now() -> datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Africa/Cairo")).replace(tzinfo=None)
    except Exception:          # tzdata missing: fall back to the machine clock
        return datetime.now()


ap = argparse.ArgumentParser(description="Run ONE day of the agent. State persists in data/recruiter.db.")
ap.add_argument("--roles", nargs="+", help="role files (default: every file in config/roles)")
ap.add_argument("--now", help='pretend it is this time, e.g. "2026-12-06 10:00"')
ap.add_argument("--reset", action="store_true", help="delete the DB and the simulated outbox first")
ap.add_argument("--no-sync", action="store_true")
args = ap.parse_args()

if args.reset:
    Path(DB_PATH).unlink(missing_ok=True)
    Path("data/mock_outbox.jsonl").unlink(missing_ok=True)
    print("State reset.")

log_file = Path("data/agent.log")
log_file.parent.mkdir(exist_ok=True)


def log(msg: str) -> None:
    print(msg)
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


files = args.roles or sorted(str(p) for p in Path("config/roles").glob("*.yaml"))
roles = [load_role(f) for f in files]
now = datetime.fromisoformat(args.now) if args.now else cairo_now()

store = Store()
Orchestrator(store, get_adapter(), load_limits(), roles, log=log).run_day(now)

for r in roles:
    f = store.funnel(r.role_id)
    log(f"   {r.title}: pooled {f['pooled']}, invites {f['invites_sent']}, accepted {f['accepted']}, "
        f"job messages {f['job_messages']}, replies {f['replies']}, applied {f['applied']}, "
        f"needs human {f['need_human']}")
if not args.no_sync:
    log(push_to_sheet(store, [r.role_id for r in roles]))