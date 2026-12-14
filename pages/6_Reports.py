"""Reports — run history, action log, CSV/JSON export."""
import streamlit as st
from mailpilot.reporting.reports import list_runs, export_summary
from mailpilot.storage.repositories import ActionLogRepository

st.title("Reports")
aid = st.session_state.get("account_id")
if not aid:
    st.warning("Select an account first."); st.stop()
st.caption(f"Account: **{st.session_state.get('account_email')}**")

st.subheader("Daily digest (on demand)")
if st.button("📋 Generate digest"):
    try:
        from mailpilot.workflows.digest_workflow import generate_digest
        from mailpilot.notifications.windows_notifications import notify
        d = generate_digest(aid, st.session_state.get("account_email", aid))
        st.text_area("Digest", d["text"], height=200)
        notify("MailPilot digest", f"Urgent {d['urgent']} · Needs reply {d['needs_reply']} · Cleanup pending {d['cleanup_pending']}",
               enabled=bool(__import__("mailpilot.core.config_loader", fromlist=["get_setting"]).get_setting("notify_enabled", False)),
               priority="high", allowed_priorities=["urgent", "high"])
    except Exception as e:
        st.error(str(e))

st.subheader("Run history")
runs = list_runs(aid)
if not runs: st.caption("No runs yet.")
else: st.dataframe(runs, use_container_width=True)

st.subheader("Action log (audit)")
logs = ActionLogRepository().list_for_account(aid)
if not logs: st.caption("No actions logged.")
else: st.dataframe(logs, use_container_width=True)

st.subheader("Export summary")
fmt = st.radio("Format", ["csv", "json"])
if st.button("📥 Export"):
    try:
        p = export_summary(aid, fmt)
        st.success(f"Exported to `{p}` (sizes are estimates only).")
    except Exception as e:
        st.error(str(e))
