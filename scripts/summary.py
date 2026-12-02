import sys

sys.path.insert(0, "src")
from recruiter.store import Store

s = Store()
q = lambda sql: s.db.execute(sql).fetchall()

print("== Status per role ==")
for r in q("SELECT role_id, status, COUNT(*) FROM candidates GROUP BY role_id, status ORDER BY role_id, status"):
    print(f"  {r[0]:26} {r[1]:15} {r[2]}")

print("\n== Actions per role ==")
for r in q("SELECT role_id, action, COUNT(*) FROM events WHERE action NOT IN ('view','pool') "
           "GROUP BY role_id, action ORDER BY role_id, action"):
    print(f"  {r[0]:26} {r[1]:15} {r[2]}")

print("\n== Invitations per day ==")
for r in q("SELECT substr(ts,1,10), COUNT(*) FROM events WHERE action='invite' GROUP BY 1 ORDER BY 1"):
    print(f"  {r[0]}  {r[1]}")

shared = q("SELECT COUNT(*) FROM (SELECT profile_id FROM candidates GROUP BY profile_id "
           "HAVING COUNT(DISTINCT role_id) > 1)")[0][0]
dupes = q("SELECT COUNT(*) FROM (SELECT 1 FROM events WHERE action IN ('invite','job','followup') "
          "GROUP BY role_id, profile_id, action HAVING COUNT(*) > 1)")[0][0]
print(f"\nCandidates pooled for more than one role: {shared}")
print(f"Duplicate invitations/messages/follow-ups: {dupes}")
print(f"Longest connection note: {q('SELECT MAX(LENGTH(note)) FROM candidates')[0][0]} characters")
print("Reply classes:", [tuple(r) for r in
                         q("SELECT reply_class, COUNT(*) FROM candidates "
                           "WHERE reply_class IS NOT NULL GROUP BY 1")])