import sys

sys.path.insert(0, "src")
from recruiter.adapters.mock import MockLinkedIn, REPLY_BANDS
from recruiter.store import Store

ids = [r[0] for r in Store().db.execute("SELECT profile_id FROM candidates ORDER BY profile_id")]
if not ids:
    sys.exit("No candidates in data/recruiter.db. Run run_once.py first.")

labels = {text: name for (_, text), name in
          zip(REPLY_BANDS, ["interested", "not_interested", "question", "salary"])}
found = []
for seed in range(1, 500):
    m = MockLinkedIn(seed=seed)
    accepted = [p for p in ids if m.check_accepted(p)]
    c = {"interested": 0, "not_interested": 0, "question": 0, "salary": 0, "none": 0}
    for p in accepted:
        c[labels.get(m.get_reply(p), "none")] += 1
    if (all(c[k] >= 1 for k in ("interested", "not_interested", "question", "salary"))
            and c["none"] >= 3 and 10 <= len(accepted) <= 16):
        found.append((seed, len(accepted), c))
for f in found[:8]:
    print(f)