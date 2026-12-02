import sqlite3
from pathlib import Path

DB_PATH = "data/recruiter.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS roles (
    role_id TEXT PRIMARY KEY,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS candidates (
    role_id TEXT NOT NULL,
    profile_id TEXT NOT NULL,
    name TEXT NOT NULL,
    headline TEXT,
    score INTEGER,
    reason TEXT,
    note TEXT,
    status TEXT NOT NULL,
    reply_text TEXT,
    reply_class TEXT,
    needs_human INTEGER DEFAULT 0,
    invited_at TEXT,
    connected_at TEXT,
    messaged_at TEXT,
    followed_up_at TEXT,
    replied_at TEXT,
    updated_at TEXT,
    PRIMARY KEY (role_id, profile_id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    role_id TEXT,
    profile_id TEXT,
    action TEXT NOT NULL,
    detail TEXT
);
"""


class Store:
    """Only the candidate data needed for the role is stored (privacy requirement)."""

    def __init__(self, path=DB_PATH):
        path = str(path)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # ---- roles
    def ensure_role(self, role_id, status):
        self.db.execute("INSERT OR IGNORE INTO roles VALUES (?, ?)", (role_id, status))
        self.db.commit()

    def get_role_status(self, role_id):
        row = self.db.execute("SELECT status FROM roles WHERE role_id=?", (role_id,)).fetchone()
        return row["status"] if row else None

    def set_role_status(self, role_id, status):
        if status == "open" and self.is_purged(role_id):
            raise ValueError("This role was purged and cannot be reopened.")
        self.db.execute(
            "INSERT INTO roles VALUES (?, ?) ON CONFLICT(role_id) DO UPDATE SET status=excluded.status",
            (role_id, status))
        self.db.commit()

    # ---- candidates
    def add_candidate(self, role_id, p, score, reason, note, now):
        self.db.execute(
            "INSERT OR IGNORE INTO candidates "
            "(role_id, profile_id, name, headline, score, reason, note, status, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (role_id, p.id, p.name, p.headline, score, reason, note, "found",
             now.isoformat(timespec="seconds")))
        self.db.commit()
        self.record(now, role_id, p.id, "pool", f"score={score}")

    def update(self, role_id, pid, now, **fields):
        fields["updated_at"] = now.isoformat(timespec="seconds")
        cols = ", ".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE candidates SET {cols} WHERE role_id=? AND profile_id=?",
                        (*fields.values(), role_id, pid))
        self.db.commit()

    def by_status(self, role_id, status, order="score DESC, profile_id"):
        return self.db.execute(
            f"SELECT * FROM candidates WHERE role_id=? AND status=? ORDER BY {order}",
            (role_id, status)).fetchall()


    def mark_applied(self, role_id, pid, now):
        self.update(role_id, pid, now, status="applied", needs_human=0)
        self.record(now, role_id, pid, "applied", "marked by team")

    def resolve(self, role_id, pid, now):
        self.update(role_id, pid, now, needs_human=0)
        self.record(now, role_id, pid, "resolved", "handled by team")



    def is_purged(self, role_id):
        return self.db.execute("SELECT 1 FROM events WHERE role_id=? AND action='purged'",
                               (role_id,)).fetchone() is not None

    def purge_preview(self, role_id):
        c = self.db.execute("SELECT COUNT(*) FROM candidates WHERE role_id=?", (role_id,)).fetchone()[0]
        e = self.db.execute("SELECT COUNT(*) FROM events WHERE role_id=?", (role_id,)).fetchone()[0]
        return {"candidates": c, "events": e}

    def purge_role(self, role_id, now, hard=False):
        """Remove personal data of a FILLED role. Default: blank the personal fields but keep
        statuses and timestamps (statistics and the no-repeat rule keep working).
        hard=True deletes the rows. Returns the profile ids that were affected."""
        if self.get_role_status(role_id) != "filled":
            raise ValueError("Only a Filled role can be purged.")
        ids = [r[0] for r in self.db.execute(
            "SELECT profile_id FROM candidates WHERE role_id=?", (role_id,))]
        if hard:
            self.db.execute("DELETE FROM candidates WHERE role_id=?", (role_id,))
            self.db.execute("DELETE FROM events WHERE role_id=?", (role_id,))
        else:
            self.db.execute(
                "UPDATE candidates SET name='[purged]', headline=NULL, reason=NULL, note=NULL, "
                "reply_text=NULL WHERE role_id=?", (role_id,))
        self.db.commit()
        self.record(now, role_id, None, "purged", "hard" if hard else "personal fields blanked")
        return ids

    def all_candidates(self, role_id):
        return self.db.execute(
            "SELECT * FROM candidates WHERE role_id=? ORDER BY score DESC, profile_id",
            (role_id,)).fetchall()

    def known_ids(self):
        return {r[0] for r in self.db.execute("SELECT DISTINCT profile_id FROM candidates")}

    def count_role(self, role_id):
        return self.db.execute("SELECT COUNT(*) FROM candidates WHERE role_id=?",
                               (role_id,)).fetchone()[0]

    def engaged_elsewhere(self, role_id, pid):
        """True if this person is already being contacted for a different role."""
        return self.db.execute(
            "SELECT 1 FROM candidates WHERE profile_id=? AND role_id!=? AND status!='found'",
            (pid, role_id)).fetchone() is not None

    # ---- events (audit log, also used for rate limits)
    def record(self, now, role_id, pid, action, detail=""):
        self.db.execute("INSERT INTO events (ts, role_id, profile_id, action, detail) VALUES (?,?,?,?,?)",
                        (now.isoformat(timespec="seconds"), role_id, pid, action, detail))
        self.db.commit()

    def count(self, actions, day, role_id=None):
        q = (f"SELECT COUNT(*) FROM events WHERE action IN ({','.join('?' * len(actions))}) "
             "AND substr(ts,1,10)=?")
        args = [*actions, day]
        if role_id:
            q += " AND role_id=?"
            args.append(role_id)
        return self.db.execute(q, args).fetchone()[0]

    def count_since(self, actions, since_day):
        q = (f"SELECT COUNT(*) FROM events WHERE action IN ({','.join('?' * len(actions))}) "
             "AND substr(ts,1,10)>=?")
        return self.db.execute(q, [*actions, since_day]).fetchone()[0]

    def first_event_day(self, action):
        return self.db.execute("SELECT MIN(substr(ts,1,10)) FROM events WHERE action=?",
                               (action,)).fetchone()[0]

    def already_sent(self, role_id, pid, action):
        return self.db.execute(
            "SELECT 1 FROM events WHERE role_id=? AND profile_id=? AND action=?",
            (role_id, pid, action)).fetchone() is not None

    def funnel(self, role_id):
        def q(sql):
            return self.db.execute(sql, (role_id,)).fetchone()[0]
        ev = lambda a: q(f"SELECT COUNT(*) FROM events WHERE role_id=? AND action='{a}'")
        cand = lambda cond: q(f"SELECT COUNT(*) FROM candidates WHERE role_id=? AND {cond}")
        return {
            "pooled": cand("1=1"),
            "invites_sent": ev("invite"),
            "accepted": cand("connected_at IS NOT NULL"),
            "job_messages": ev("job"),
            "follow_ups": ev("followup"),
            "replies": cand("replied_at IS NOT NULL"),
            "applied": cand("status='applied'"),
            "not_interested": cand("status='not_interested'"),
            "no_response": cand("status='no_response'"),
            "need_human": cand("needs_human=1"),
        }