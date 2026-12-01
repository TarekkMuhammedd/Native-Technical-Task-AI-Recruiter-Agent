import argparse
import csv
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, "src")
os.environ.setdefault("LLM_REASONS", "0")   # no slow LLM calls in the daily loop
os.environ.setdefault("INTAKE_LLM", "0")    # intake: cache or code fallback only

from recruiter.adapters.factory import get_adapter
from recruiter.orchestrator import Orchestrator
from recruiter.roles import load_role
from recruiter.safety import load_limits, set_paused
from recruiter.sheets import push_to_sheet
from recruiter.store import DB_PATH, Store

ap = argparse.ArgumentParser()
ap.add_argument("--roles", nargs="+", default=["config/roles/senior_accountant.yaml"])
ap.add_argument("--days", type=int, default=12)
ap.add_argument("--start", help="YYYY-MM-DD (default: today)")
ap.add_argument("--target-count", type=int, help="override target_count for every role")
ap.add_argument("--keep-db", action="store_true",
                help="keep the DB from a previous run (the mock LinkedIn forgets its state, so use rarely)")
ap.add_argument("--live-pacing", action="store_true", help="really sleep 45-180s between actions")
ap.add_argument("--pause-days", default="", help="day indexes with the pause switch on, e.g. 3,4")
ap.add_argument("--status-schedule", default="", help="e.g. 2:on_hold,5:open (applies to all roles)")
args = ap.parse_args()

if not args.keep_db:
    Path(DB_PATH).unlink(missing_ok=True)
    Path("data/mock_outbox.jsonl").unlink(missing_ok=True)

roles = [load_role(p) for p in args.roles]
if args.target_count:
    roles = [r.model_copy(update={"target_count": args.target_count}) for r in roles]
store = Store()
orch = Orchestrator(store, get_adapter(), load_limits(), roles,
                    sleep_fn=time.sleep if args.live_pacing else None)

start = (datetime.fromisoformat(args.start) if args.start else datetime.now()).replace(
    hour=10, minute=0, second=0, microsecond=0)
pause_days = {int(x) for x in args.pause_days.split(",") if x}
schedule = {int(k): v for k, v in (x.split(":") for x in args.status_schedule.split(",") if x)}

for i in range(args.days):
    set_paused(i in pause_days)
    if i in schedule:
        for r in roles:
            store.set_role_status(r.role_id, schedule[i])
        print(f"   >> team set role status to '{schedule[i]}'")
    orch.run_day(start + timedelta(days=i))
set_paused(False)

print("\n=== FUNNEL ===")
Path("samples").mkdir(exist_ok=True)
for r in roles:
    f = store.funnel(r.role_id)
    rate = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
    print(f"{r.title} ({r.role_id}): {f}")
    print(f"   acceptance rate {rate(f['accepted'], f['invites_sent'])}, "
          f"reply rate {rate(f['replies'], f['job_messages'])}")
    out = Path(f"samples/status_{r.role_id}.csv")
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["profile_id", "name", "score", "status", "invited_at", "connected_at",
                    "messaged_at", "followed_up_at", "replied_at", "reply_class", "needs_human"])
        for c in store.all_candidates(r.role_id):
            w.writerow([c["profile_id"], c["name"], c["score"], c["status"], c["invited_at"],
                        c["connected_at"], c["messaged_at"], c["followed_up_at"], c["replied_at"],
                        c["reply_class"], c["needs_human"]])
    print(f"   tracking sheet saved to {out}")

shared = store.db.execute(
    "SELECT COUNT(*) FROM (SELECT profile_id FROM candidates "
    "GROUP BY profile_id HAVING COUNT(DISTINCT role_id) > 1)").fetchone()[0]
print(f"\nCandidates pooled for more than one role: {shared}  (must be 0)")
print(push_to_sheet(store, [r.role_id for r in roles]))
print(f"Total simulated pacing delay: {orch.simulated_wait / 3600:.1f} hours of waiting avoided")