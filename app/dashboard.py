import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "src")

import pandas as pd
import streamlit as st

from recruiter.adapters.mock import MockLinkedIn
from recruiter.approval import approve, is_approved
from recruiter.messaging import (NOTE_LIMIT, get_templates, render_connection,
                                 render_followup, render_job)
from recruiter.roles import ROLE_TEMPLATE, load_role, validate_role_text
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

if "_pick_next" in st.session_state:          # jump to a role that was just added
    st.session_state["role_pick"] = st.session_state.pop("_pick_next")
role_id = st.sidebar.selectbox("Role", list(roles), key="role_pick",
                               format_func=lambda x: roles[x].title)
role = roles[role_id]
options = ["open", "filled", "on_hold"]
current = store.get_role_status(role_id) or role.status.value
new_status = st.sidebar.selectbox("Role status", options, index=options.index(current))
if new_status != current:
    store.set_role_status(role_id, new_status)
    st.sidebar.success(f"Role set to {new_status}")

if st.sidebar.button("Sync to Google Sheet"):
    st.sidebar.info(push_to_sheet(store, list(roles)))

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(
    ["Dashboard", "Candidates", "Replies & applications", "Messages & approval",
     "Add role", "Sent messages", "Activity log"])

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
    st.subheader(role.title)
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

# ---------------- candidates and ranked list
with tab2:
    cands = pd.DataFrame([dict(c) for c in store.all_candidates(role_id)])
    if cands.empty:
        st.info("No candidates yet. Run scripts/run_daily.py or scripts/run_once.py first.")
    else:
        cands = cands.sort_values(["score", "profile_id"], ascending=[False, True])
        cands.insert(0, "rank", cands["score"].rank(method="min", ascending=False).astype(int))
        st.caption("Score = 50 (meets all must-haves) + 15 target employer + 15 CPA/CMA "
                   "+ 10 ERP + up to 10 skills overlap. Equal scores share a rank.")
        pick = st.multiselect("Filter by status", sorted(cands["status"].unique()))
        view = cands if not pick else cands[cands["status"].isin(pick)]
        st.dataframe(
            view[["rank", "name", "score", "reason", "status", "invited_at", "connected_at",
                  "messaged_at", "followed_up_at", "replied_at", "reply_class", "needs_human"]],
            hide_index=True,
            column_config={"score": st.column_config.ProgressColumn(
                "Score (0-100)", min_value=0, max_value=100, format="%d")})
# ---------------- replies, escalations, applications
with tab3:
    all_c = store.all_candidates(role_id)
    needs = [c for c in all_c if c["needs_human"]]
    waiting = [c for c in all_c if c["status"] == "replied" and not c["needs_human"]]

    st.subheader(f"Needs a human ({len(needs)})")
    if not needs:
        st.success("Nothing to review.")
    for c in needs:
        a, b = st.columns([5, 1])
        a.markdown(f"**{c['name']}** ({c['reply_class']}): {c['reply_text']}")
        if b.button("Resolve", key=f"res-{role_id}-{c['profile_id']}"):
            store.resolve(role_id, c["profile_id"], datetime.now())
            st.rerun()

    st.subheader(f"Replied, waiting for an application ({len(waiting)})")
    st.caption("For website and email roles the agent cannot see applications. "
               "When the team receives one, mark it here.")
    for c in waiting:
        a, b = st.columns([5, 1])
        a.markdown(f"**{c['name']}** ({c['reply_class']}): {c['reply_text']}")
        if b.button("Mark applied", key=f"app-{role_id}-{c['profile_id']}"):
            store.mark_applied(role_id, c["profile_id"], datetime.now())
            st.rerun()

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

# ---------------- add a new role
with tab5:
    st.subheader("Add a new role")
    st.caption("1. Download the template   2. Fill it in   3. Upload it here   "
               "4. Approve its messages (tab Messages & approval)")
    st.download_button("Download the role template (YAML)", ROLE_TEMPLATE,
                       file_name="new_role.yaml", mime="text/yaml")
    saved = st.session_state.pop("role_saved", None)
    if saved:
        st.success(f"Role {saved} saved and selected in the sidebar. "
                   "Open Messages & approval and approve its messages: nothing is sent before that.")
    up = st.file_uploader("Upload the filled role file", type=["yaml", "yml"],
                          key=f"role_upload_{st.session_state.get('upl', 0)}")
    if up is not None:
        raw = up.getvalue().decode("utf-8-sig", errors="replace")
        errors, warnings, new_role = validate_role_text(raw, set(roles))
        for e in errors:
            st.error(e)
        for w in warnings:
            st.warning(w)
        if new_role:
            st.markdown(
                f"**{new_role.title}** for {'a confidential client' if new_role.client_confidential else new_role.client_name}\n\n"
                f"- Apply method: {new_role.apply_method.value} ({new_role.apply_value or 'reply in chat'})\n"
                f"- Target: {new_role.target_count} candidates, {new_role.min_years} to {new_role.max_years} years, "
                f"{', '.join(new_role.locations) or 'any location'}\n"
                f"- Language: {new_role.language}; must-haves: {len(new_role.must_haves)}; "
                f"exclusions: {', '.join(new_role.exclusions) or 'none'}")
            if st.button("Save role"):
                Path("config/roles").mkdir(parents=True, exist_ok=True)
                (Path("config/roles") / f"{new_role.role_id}.yaml").write_text(raw, encoding="utf-8")
                st.session_state["role_saved"] = new_role.role_id
                st.session_state["_pick_next"] = new_role.role_id
                st.session_state["upl"] = st.session_state.get("upl", 0) + 1
                st.rerun()

# ---------------- simulated outbox
with tab6:
    outbox = Path("data/mock_outbox.jsonl")
    if not outbox.exists():
        st.info("No messages sent yet.")
    else:
        rows = [json.loads(x) for x in outbox.read_text(encoding="utf-8").splitlines() if x.strip()]
        df = pd.DataFrame(rows)
        names = {c["profile_id"]: c["name"] for rid in roles for c in store.all_candidates(rid)}
        df.insert(1, "name", df["profile_id"].map(names))
        st.caption("Everything the agent sent through the simulated LinkedIn, newest first.")
        st.dataframe(df.iloc[::-1], hide_index=True)

# ---------------- audit log
with tab7:
    ev = store.db.execute("SELECT ts, role_id, profile_id, action, detail FROM events "
                          "ORDER BY id DESC LIMIT 200").fetchall()
    st.dataframe(pd.DataFrame([dict(e) for e in ev]), hide_index=True)