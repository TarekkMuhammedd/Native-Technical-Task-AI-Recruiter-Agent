import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "src")
from recruiter.sheets import push_to_sheet
from recruiter.store import Store

ap = argparse.ArgumentParser(description="Remove the personal data of a FILLED role.")
ap.add_argument("role_id")
ap.add_argument("--yes", action="store_true", help="really do it (default: preview only)")
ap.add_argument("--hard", action="store_true",
                help="delete the rows entirely (loses statistics and the no-repeat rule)")
args = ap.parse_args()

store = Store()
status = store.get_role_status(args.role_id)
if status != "filled":
    sys.exit(f"Role {args.role_id} is '{status}'. Mark it Filled first: only finished roles can be purged.")

p = store.purge_preview(args.role_id)
action = "DELETE all rows" if args.hard else "blank names, headlines, notes, reasons and reply texts"
print(f"Role {args.role_id}: {p['candidates']} candidates, {p['events']} events. Will {action}.")
if not args.yes:
    sys.exit("Preview only. Add --yes to apply.")

ids = set(store.purge_role(args.role_id, datetime.now(), hard=args.hard))

outbox = Path("data/mock_outbox.jsonl")           # simulated LinkedIn messages (demo only)
if outbox.exists():
    keep = [ln for ln in outbox.read_text(encoding="utf-8").splitlines()
            if ln.strip() and json.loads(ln)["profile_id"] not in ids]
    outbox.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")
Path(f"samples/status_{args.role_id}.csv").unlink(missing_ok=True)   # exported tracking sheet

print("Purged.", push_to_sheet(store, [args.role_id]))
print("This role is closed for good: it cannot be reopened.")