import argparse
import sys

sys.path.insert(0, "src")
from recruiter.safety import is_paused, set_paused
from recruiter.store import Store

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
sub.add_parser("pause")
sub.add_parser("resume")
st = sub.add_parser("status")
st.add_argument("role_id")
st.add_argument("value", choices=["open", "filled", "on_hold"])
a = ap.parse_args()

if a.cmd == "pause":
    set_paused(True)
    print("Agent PAUSED. Nothing will be sent.")
elif a.cmd == "resume":
    set_paused(False)
    print("Agent resumed.")
else:
    Store().set_role_status(a.role_id, a.value)
    print(f"Role {a.role_id} is now {a.value}.")