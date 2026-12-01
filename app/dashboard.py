import sys
from pathlib import Path

sys.path.insert(0, "src")

import pandas as pd
import streamlit as st

from recruiter.adapters.mock import MockLinkedIn
from recruiter.approval import approve, is_approved
from recruiter.messaging import (NOTE_LIMIT, get_templates, render_connection,
                                 render_followup, render_job)
from recruiter.roles import load_role
from recruiter.safety import is_paused, set_paused
from recruiter.sheets import push_to_sheet
from recruiter.store import Store

st.set_page_config(page_title="Native AI Recruiter", layout="wide")
st.title("Native AI Recruiter: control panel")
st.caption("Prototype on a simulated LinkedIn. All candidates are synthetic test data.")

roles = {}
for f in sorted(Path("config/roles").glob("*.yaml")):
    r = load_role(str(f))
    roles[r.role_id] = r
store = Store()


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


# ---------------- sidebar: team controls
st.sidebar.header("Agent control")
paused = is_paused()
st.sidebar.write("Agent is **PAUSED**" if paused else "Agent is **RUNNING**")
if st.sidebar.button("Resume agent" if paused else "Pause agent"):
    set_paused(not paused)
    st.rerun()

role_id = st.sidebar.selectbox("Role", list(roles), format_func=lambda x: roles[x].title)
role = roles[role_id]
options = ["open", "filled", "on_hold"]
current = store.get_role_status(role_id) or role.status.value
new_status = st.sidebar.selectbox("Role status", options, index=options.index(current))
if new_status != current:
    store.set_role_status(role_id, new_status)
    st.sidebar.success(f"Role set to {new_status}")

if st.sidebar.button("Sync to Google Sheet"):
    st.sidebar.info(push_to_sheet(store, list(roles)))

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Dashboard", "Candidates", "Needs human", "Messages & approval", "Activity log"])

# ---------------- dashboard
with tab1:
    rows = []
    for r in roles.values():
        f = store.funnel(r.role_id)
        rows.append({
            "Role": r.title, "Status": store.get_role_status(r.role_id) or r.status.value,
            "Pooled": f["pooled"], "Invites sent": f["invites_sent"], "Accepted": f["accepted"],
            "Acceptance rate": pct(f["accepted"], f["invites_sent"]),
            "Job messages": f["job_messages"], "Replies": f["replies"],
            "Reply rate": pct(f["replies"], f["job_messages"]),
            "Applications": f["applied"], "Not interested": f["not_interested"],
            "No response": f["no_response"], "Needs human": f["need_human"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    f = store.funnel(role_id)
    st.subheader(f"{role.title}")
    cols = st.columns(5)
    cols[0].metric("Invites sent", f["invites_sent"])
    cols[1].metric("Acceptance rate", pct(f["accepted"], f["invites_sent"]))
    cols[2].metric("Reply rate", pct(f["replies"], f["job_messages"]))
    cols[3].metric("Applications", f["applied"])
    cols[4].metric("Needs human", f["need_human"])
    st.bar_chart(pd.DataFrame(
        {"count": [f["pooled"], f["invites_sent"], f["accepted"],
                   f["job_messages"], f["replies"], f["applied"]]},
        index=["1 Pooled", "2 Invited", "3 Accepted", "4 Job message", "5 Replied", "6 Applied"]))

# ---------------- candidates
with tab2:
    cands = pd.DataFrame([dict(c) for c in store.all_candidates(role_id)])
    if cands.empty:
        st.info("No candidates yet. Run scripts/run_daily.py first.")
    else:
        pick = st.multiselect("Filter by status", sorted(cands["status"].unique()))
        view = cands if not pick else cands[cands["status"].isin(pick)]
        st.dataframe(view[["profile_id", "name", "score", "status", "invited_at", "connected_at",
                           "messaged_at", "followed_up_at", "replied_at", "reply_class",
                           "needs_human"]], hide_index=True)

# ---------------- escalations
with tab3:
    queue = [c for c in store.all_candidates(role_id) if c["needs_human"]]
    if not queue:
        st.success("Nothing to review.")
    for c in queue:
        st.markdown(f"**{c['name']}** ({c['reply_class']}): {c['reply_text']}")

# ---------------- templates and approval
with tab4:
    tpl = get_templates(role)
    p = MockLinkedIn().profiles[0]
    note = render_connection(role, p, tpl["connection"])
    st.write(f"Preview for a synthetic candidate: {p.name}")
    st.markdown(f"**Connection note** ({len(note)}/{NOTE_LIMIT} characters)")
    st.info(note)
    st.markdown("**Job message**")
    st.info(render_job(role, p, tpl["job"]))
    st.markdown("**Follow-up**")
    st.info(render_followup(role, p, tpl["followup"]))
    if is_approved(role):
        st.success("Approved. The agent can run for this role.")
    else:
        st.warning("Not approved (or edited since approval): the agent sends nothing for this role.")
        if st.button("Approve these messages"):
            approve(role)
            st.rerun()

# ---------------- audit log
with tab5:
    ev = store.db.execute("SELECT ts, role_id, profile_id, action, detail FROM events "
                          "ORDER BY id DESC LIMIT 200").fetchall()
    st.dataframe(pd.DataFrame([dict(e) for e in ev]), hide_index=True)