import random
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from recruiter.approval import is_approved
from recruiter.intake import build_search_profile
from recruiter.messaging import (NOTE_LIMIT, get_templates, render_connection,
                                 render_followup, render_job)
from recruiter.models import ApplyMethod, Status
from recruiter.safety import human_delay, in_active_window, is_paused
from recruiter.scoring import rank_candidates
from recruiter.replies import answer_question, classify_reply


class Orchestrator:
    def __init__(self, store, adapter, limits, roles, search_profile_fn=build_search_profile,
                 sleep_fn=None, rng=None, log=print):
        self.store, self.adapter, self.limits, self.roles = store, adapter, limits, roles
        self.search_profile_fn = search_profile_fn
        self.sleep_fn = sleep_fn or (lambda s: None)   # simulation: no real waiting
        self.rng = rng or random.Random(1)
        self.log = log
        self.simulated_wait = 0.0

    # ------------------------------------------------------------ helpers
    def _pace(self):
        d = human_delay(self.limits, self.rng)
        self.simulated_wait += d
        self.sleep_fn(d)

    @staticmethod
    def _days_since(iso, now):
        return (now.date() - datetime.fromisoformat(iso).date()).days

    def _msg_left(self, now):
        return self.limits["daily_messages"] - self.store.count(("job", "followup", "answer"),
                                                                now.date().isoformat())

    def _invite_left(self, now):
        s, L, today = self.store, self.limits, now.date()
        first = s.first_event_day("invite")
        active_days = (today - date.fromisoformat(first)).days if first else 0
        cap = min(L["daily_invites"], L["ramp_start_invites"] + L["ramp_step_per_day"] * active_days)
        daily_left = cap - s.count(("invite",), today.isoformat())
        weekly_left = L["weekly_invites"] - s.count_since(("invite",),
                                                          (today - timedelta(days=6)).isoformat())
        return min(daily_left, weekly_left)

    # ------------------------------------------------------------ main entry
    def run_day(self, now):
        label = now.strftime("%a %Y-%m-%d")
        if is_paused():
            self.log(f"[{label}] PAUSED by the team: no activity")
            return
        if not in_active_window(self.limits, now):
            self.log(f"[{label}] outside active days/hours: no activity")
            return
        for role in self.roles:
            self._run_role(role, now, label)

    def _run_role(self, role, now, label):
        s = self.store
        s.ensure_role(role.role_id, role.status.value)
        if s.get_role_status(role.role_id) != "open":
            self.log(f"[{label}] {role.title}: role is {s.get_role_status(role.role_id)}, skipped")
            return
        if not is_approved(role):
            self.log(f"[{label}] {role.title}: messages NOT approved (or edited since), skipped")
            return
        tpl = get_templates(role)
        self._handle_replies(role, now)
        self._handle_acceptances(role, now)
        self._send_job_messages(role, now)
        self._send_followups(role, now)
        self._close_no_response(role, now)
        self._refill_pool(role, tpl, now)
        self._send_invites(role, now)
        day = now.date().isoformat()
        c = lambda a: s.count((a,), day, role.role_id)
        self.log(f"[{label}] {role.title}: invites {c('invite')}, job messages {c('job')}, "
                 f"follow-ups {c('followup')}, replies {c('reply')}")

    # ------------------------------------------------------------ steps
    def _handle_replies(self, role, now):
        s = self.store
        for st in (Status.MESSAGED, Status.FOLLOWED_UP):
            for c in s.by_status(role.role_id, st.value):
                pid = c["profile_id"]
                reply = self.adapter.get_reply(pid)
                if not reply:
                    continue
                cls = classify_reply(reply)
                needs_human = 0
                if cls == "not_interested":
                    new = Status.NOT_INTERESTED          # stop at the first "no"
                elif cls == "interested" and role.apply_method == ApplyMethod.LINKEDIN_CHAT:
                    new = Status.APPLIED                 # CV received in the chat (simulated)
                else:
                    new = Status.REPLIED
                    if cls == "question":
                        answer = answer_question(role, reply, c["name"])
                        if answer and self._msg_left(now) > 0 and self.adapter.send_message(pid, answer):
                            s.record(now, role.role_id, pid, "answer", "auto-answered from JD FAQ")
                            cls = "question_answered"
                        else:
                            needs_human = 1              # cannot answer: flag it
                    elif cls == "unclear":
                        needs_human = 1
                s.update(role.role_id, pid, now, status=new.value, reply_text=reply,
                         reply_class=cls, replied_at=now.isoformat(timespec="seconds"),
                         needs_human=needs_human)
                s.record(now, role.role_id, pid, "reply", cls)

    def _handle_acceptances(self, role, now):
        s = self.store
        for c in s.by_status(role.role_id, Status.INVITED.value):
            if self.adapter.check_accepted(c["profile_id"]):
                s.update(role.role_id, c["profile_id"], now, status=Status.CONNECTED.value,
                         connected_at=now.isoformat(timespec="seconds"))
                s.record(now, role.role_id, c["profile_id"], "accepted")

    def _send_job_messages(self, role, now):
        s = self.store
        tpl = get_templates(role)["job"]
        for c in s.by_status(role.role_id, Status.CONNECTED.value, order="connected_at, profile_id"):
            if self._msg_left(now) <= 0:
                self.log("   message cap reached for today")
                return
            pid = c["profile_id"]
            if s.already_sent(role.role_id, pid, "job"):
                continue
            self._pace()
            text = render_job(role, SimpleNamespace(name=c["name"]), tpl)
            if self.adapter.send_message(pid, text):
                s.update(role.role_id, pid, now, status=Status.MESSAGED.value,
                         messaged_at=now.isoformat(timespec="seconds"))
                s.record(now, role.role_id, pid, "job")

    def _send_followups(self, role, now):
        s = self.store
        tpl = get_templates(role)["followup"]
        for c in s.by_status(role.role_id, Status.MESSAGED.value, order="messaged_at, profile_id"):
            if self._days_since(c["messaged_at"], now) < self.limits["followup_after_days"]:
                continue
            if self._msg_left(now) <= 0:
                self.log("   message cap reached for today")
                return
            pid = c["profile_id"]
            if s.already_sent(role.role_id, pid, "followup"):   # one follow-up only, ever
                continue
            self._pace()
            text = render_followup(role, SimpleNamespace(name=c["name"]), tpl)
            if self.adapter.send_message(pid, text):
                s.update(role.role_id, pid, now, status=Status.FOLLOWED_UP.value,
                         followed_up_at=now.isoformat(timespec="seconds"))
                s.record(now, role.role_id, pid, "followup")

    def _close_no_response(self, role, now):
        s = self.store
        for c in s.by_status(role.role_id, Status.FOLLOWED_UP.value):
            if self._days_since(c["followed_up_at"], now) >= self.limits["no_response_after_followup_days"]:
                s.update(role.role_id, c["profile_id"], now, status=Status.NO_RESPONSE.value)
                s.record(now, role.role_id, c["profile_id"], "no_response")

    def _refill_pool(self, role, tpl, now):
        s = self.store
        need = role.target_count - s.count_role(role.role_id)
        if need <= 0:
            return
        views_left = self.limits["daily_profile_views"] - s.count(("view",), now.date().isoformat())
        if views_left <= 0:
            self.log("   profile-view cap reached, no new sourcing today")
            return
        search = self.search_profile_fn(role)
        profiles = self.adapter.search(search.boolean_queries[0], limit=views_left)
        for p in profiles:
            s.record(now, role.role_id, p.id, "view")
        sub = role.model_copy(update={"target_count": need})
        # known_ids() covers this role AND other roles, so nobody is pooled twice
        selected, _ = rank_candidates(sub, search, profiles, already_contacted=s.known_ids())
        for r in selected:
            p = r["p"]
            note = render_connection(role, p, tpl["connection"])
            s.add_candidate(role.role_id, p, r["score"], r["reason"], note, now)

    def _send_invites(self, role, now):
        s = self.store
        for c in s.by_status(role.role_id, Status.FOUND.value):
            if self._invite_left(now) <= 0:
                self.log("   invite cap reached for today")
                return
            pid = c["profile_id"]
            if s.engaged_elsewhere(role.role_id, pid) or s.already_sent(role.role_id, pid, "invite"):
                continue
            if len(c["note"]) > NOTE_LIMIT:
                s.record(now, role.role_id, pid, "skipped", "note too long")
                continue
            self._pace()
            if self.adapter.send_invite(pid, c["note"]):
                s.update(role.role_id, pid, now, status=Status.INVITED.value,
                         invited_at=now.isoformat(timespec="seconds"))
                s.record(now, role.role_id, pid, "invite")