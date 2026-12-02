from datetime import datetime, timedelta

import pytest

from recruiter import approval, safety
from recruiter.adapters.mock import MockLinkedIn
from recruiter.approval import approve
from recruiter.intake import _fallback_profile
from recruiter.messaging import NOTE_LIMIT
from recruiter.orchestrator import Orchestrator
from recruiter.roles import load_role
from recruiter.store import Store

START = datetime(2026, 12, 6, 10, 0)  # a Sunday


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(approval, "APPROVAL_DIR", tmp_path / "approvals")
    monkeypatch.setattr(safety, "PAUSE_FILE", tmp_path / "PAUSED")


def build(n_roles=1):
    base = load_role("config/roles/senior_accountant.yaml")
    roles = [base.model_copy(update={"role_id": f"{base.role_id}-{i}"}) for i in range(n_roles)]
    for r in roles:
        approve(r)
    store = Store(":memory:")
    orch = Orchestrator(store, MockLinkedIn(), safety.load_limits(), roles,
                        search_profile_fn=_fallback_profile, log=lambda *_: None)
    return orch, store, roles


def run(orch, days, start=START):
    for i in range(days):
        orch.run_day(start + timedelta(days=i))


def total_sends(store):
    return store.db.execute(
        "SELECT COUNT(*) FROM events WHERE action IN ('invite','job','followup')").fetchone()[0]


def test_no_duplicate_messages_per_role():
    orch, store, _ = build()
    run(orch, 21)
    dupes = store.db.execute(
        "SELECT profile_id, action, COUNT(*) c FROM events "
        "WHERE action IN ('invite','job','followup') "
        "GROUP BY role_id, profile_id, action HAVING c > 1").fetchall()
    assert dupes == []


def test_follow_up_only_after_two_days():
    orch, store, _ = build()
    run(orch, 21)
    rows = store.db.execute("SELECT messaged_at, followed_up_at FROM candidates "
                            "WHERE followed_up_at IS NOT NULL").fetchall()
    assert rows, "expected at least one follow-up in 21 days"
    for r in rows:
        gap = (datetime.fromisoformat(r["followed_up_at"]).date()
               - datetime.fromisoformat(r["messaged_at"]).date()).days
        assert gap >= 2


def test_stops_messaging_after_not_interested():
    orch, store, _ = build()
    run(orch, 21)
    declined = store.db.execute(
        "SELECT role_id, profile_id FROM candidates WHERE status='not_interested'").fetchall()
    if not declined:
        pytest.skip("no declined candidates in this run")
    for d in declined:
        reply_id = store.db.execute(
            "SELECT MAX(id) FROM events WHERE role_id=? AND profile_id=? AND action='reply'",
            (d[0], d[1])).fetchone()[0]
        later = store.db.execute(
            "SELECT COUNT(*) FROM events WHERE role_id=? AND profile_id=? AND id>? "
            "AND action IN ('invite','job','followup')", (d[0], d[1], reply_id)).fetchone()[0]
        assert later == 0


def test_excluded_company_never_contacted():
    orch, store, _ = build()
    run(orch, 21)
    excluded = {p.id for p in orch.adapter.profiles if "Delta" in p.current_company}
    assert excluded
    assert excluded.isdisjoint(store.known_ids())


def test_daily_invite_cap_and_ramp_up():
    orch, store, _ = build()
    run(orch, 10)
    L = safety.load_limits()
    days = store.db.execute("SELECT substr(ts,1,10) d, COUNT(*) c FROM events "
                            "WHERE action='invite' GROUP BY d ORDER BY d").fetchall()
    assert days[0]["c"] == L["ramp_start_invites"]
    assert all(r["c"] <= L["daily_invites"] for r in days)


def test_weekend_and_pause_send_nothing():
    orch, store, _ = build()
    orch.run_day(datetime(2026, 12, 4, 10, 0))  # Friday
    assert store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    safety.set_paused(True)
    orch.run_day(START)
    assert store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    safety.set_paused(False)
    orch.run_day(START)
    assert store.count(("invite",), START.date().isoformat()) > 0


def test_on_hold_stops_outreach_and_reopen_resumes():
    orch, store, roles = build()
    run(orch, 2)
    before = total_sends(store)
    store.set_role_status(roles[0].role_id, "on_hold")
    run(orch, 3, start=START + timedelta(days=2))
    assert total_sends(store) == before
    store.set_role_status(roles[0].role_id, "open")
    orch.run_day(START + timedelta(days=7))
    assert total_sends(store) > before


def test_two_roles_never_share_a_candidate():
    orch, store, _ = build(n_roles=2)
    run(orch, 14)
    shared = store.db.execute("SELECT profile_id FROM candidates GROUP BY profile_id "
                              "HAVING COUNT(DISTINCT role_id) > 1").fetchall()
    assert shared == []


def test_notes_fit_linkedin_limit():
    orch, store, _ = build()
    run(orch, 1)
    notes = [r[0] for r in store.db.execute("SELECT note FROM candidates")]
    assert notes and all(len(n) <= NOTE_LIMIT for n in notes)

def test_answers_logged_and_unanswerable_escalated():
    orch, store, _ = build()
    run(orch, 21)
    for c in store.db.execute("SELECT * FROM candidates WHERE reply_class='question_answered'"):
        assert c["needs_human"] == 0
        assert store.already_sent(c["role_id"], c["profile_id"], "answer")
    for c in store.db.execute("SELECT * FROM candidates WHERE reply_class='question'"):
        assert c["needs_human"] == 1
        assert not store.already_sent(c["role_id"], c["profile_id"], "answer")


def test_state_survives_restarts(tmp_path):
    base = load_role("config/roles/senior_accountant.yaml")
    role = base.model_copy(update={"role_id": "persist-1"})
    approve(role)
    db = tmp_path / "state.db"
    for i in range(10):          # a fresh Store and Orchestrator each day = a new process
        orch = Orchestrator(Store(db), MockLinkedIn(), safety.load_limits(), [role],
                            search_profile_fn=_fallback_profile, log=lambda *_: None)
        orch.run_day(START + timedelta(days=i))
    s = Store(db)
    assert s.db.execute("SELECT COUNT(*) FROM events WHERE action='job'").fetchone()[0] > 0
    dupes = s.db.execute(
        "SELECT 1 FROM events WHERE action IN ('invite','job','followup') "
        "GROUP BY role_id, profile_id, action HAVING COUNT(*) > 1").fetchall()
    assert dupes == []


def test_team_can_mark_applied_and_resolve():
    orch, store, _ = build()
    run(orch, 21)
    row = store.db.execute(
        "SELECT role_id, profile_id FROM candidates WHERE status='replied' LIMIT 1").fetchone()
    if not row:
        pytest.skip("no replied candidates in this run")
    store.mark_applied(row[0], row[1], START)
    got = store.db.execute(
        "SELECT status, needs_human FROM candidates WHERE role_id=? AND profile_id=?",
        (row[0], row[1])).fetchone()
    assert got["status"] == "applied" and got["needs_human"] == 0


def test_purge_requires_filled_and_blanks_personal_data():
    orch, store, roles = build()
    run(orch, 10)
    rid = roles[0].role_id
    with pytest.raises(ValueError):
        store.purge_role(rid, START)                  # still open: refused
    before = store.funnel(rid)
    store.set_role_status(rid, "filled")
    store.purge_role(rid, START)
    rows = store.all_candidates(rid)
    assert rows and all(r["name"] == "[purged]" and r["note"] is None and r["reply_text"] is None for r in rows)
    assert store.funnel(rid) == before                # statistics survive
    with pytest.raises(ValueError):
        store.set_role_status(rid, "open")            # a purged role cannot be reopened


def test_hard_purge_deletes_rows():
    orch, store, roles = build()
    run(orch, 10)
    rid = roles[0].role_id
    store.set_role_status(rid, "filled")
    store.purge_role(rid, START, hard=True)
    assert store.count_role(rid) == 0