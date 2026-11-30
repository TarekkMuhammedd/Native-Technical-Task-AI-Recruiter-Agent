import time
from recruiter.roles import load_role
from recruiter.intake import build_search_profile
from recruiter.adapters.mock import MockLinkedIn
from recruiter.scoring import rank_candidates, save_csv

t = time.time()
role = load_role("config/roles/senior_accountant.yaml")

print("Building search profile (first run is slow, then cached)...")
search = build_search_profile(role)
print("Titles:", search.titles)
print("Boolean queries:")
for q in search.boolean_queries:
    print("  ", q)

linkedin = MockLinkedIn()
profiles = linkedin.search(search.boolean_queries[0], limit=200)
print(f"\nFound {len(profiles)} profiles")

selected, rejected = rank_candidates(role, search, profiles)
save_csv(selected, rejected)

print(f"\nTop {len(selected)} candidates (rejected {len(rejected)}):")
for i, r in enumerate(selected, 1):
    p = r["p"]
    print(f"{i:2}. {r['score']:3}  {p.name:22} {p.current_title} @ {p.current_company}")
    print(f"        {r['reason']}")
print(f"\nDone in {time.time() - t:.0f}s. Saved samples/ranked_output.csv and samples/rejected.csv")