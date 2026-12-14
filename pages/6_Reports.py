"""Account-scoped run history, audit log, daily digest, and downloadable exports."""
from pathlib import Path

import streamlit as st

from mailpilot.reporting.reports import export_summary, list_runs
from mailpilot.storage.repositories import ActionLogRepository, CleanupRepository, MessageRepository
from mailpilot.ui import format_bytes, page_header

page_header(
    "REPORTS",
    "Activity & reports",
    "See what MailPilot has scanned or analysed, review the write audit trail, and download a compact account summary.",
    "📊",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email", "")
if not account_id:
    st.info("Connect a Gmail account before viewing account reports.")
    st.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗")
    st.stop()

cleanup_items = CleanupRepository().list_pending(account_id)
size_estimate = sum(int(item.get("estimated_size") or 0) for item in cleanup_items)
summary_cols = st.columns(3, gap="medium")
summary_cols[0].metric("Cached messages", MessageRepository().count_for_account(account_id))
summary_cols[1].metric("Cleanup to review", len(cleanup_items))
summary_cols[2].metric("Potential space", f"~{format_bytes(size_estimate)}")
summary_cols[2].caption("Gmail sizeEstimate sum · estimate only")

with st.expander("Generate a daily digest", expanded=False):
    st.markdown("Creates an on-demand local summary of urgent mail, messages that may need a reply, and pending cleanup suggestions.")
    if st.button("Generate digest"):
        try:
            from mailpilot.workflows.digest_workflow import generate_digest
            from mailpilot.notifications.windows_notifications import notify
            from mailpilot.core.config_loader import get_setting

            digest = generate_digest(account_id, account_email or account_id)
            st.session_state[f"digest_{account_id}"] = digest["text"]
            notify(
                "MailPilot digest",
                f"Urgent {digest['urgent']} · Needs reply {digest['needs_reply']} · Cleanup pending {digest['cleanup_pending']}",
                enabled=bool(get_setting("notify_enabled", False)),
                priority="high",
                allowed_priorities=["urgent", "high"],
            )
        except Exception as exc:
            st.error(f"Could not generate digest: {exc}")
    digest_text = st.session_state.get(f"digest_{account_id}")
    if digest_text:
        st.text_area("Digest", digest_text, height=190, disabled=True)

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Run history</div>', unsafe_allow_html=True)
runs = list_runs(account_id)
if not runs:
    st.info("No runs have been recorded yet. Start with a bounded inbox fetch or a manual triage scan.")
else:
    st.dataframe(runs, use_container_width=True, hide_index=True)

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Action log</div>', unsafe_allow_html=True)
logs = ActionLogRepository().list_for_account(account_id, 200)
if not logs:
    st.caption("No action log entries yet. Dry-run previews and syncs will appear here when used.")
else:
    st.dataframe(logs, use_container_width=True, hide_index=True)
    real_actions = [entry for entry in logs if not entry.get("dry_run")]
    if not real_actions:
        st.caption("Everything shown so far is a dry run or read-only operation; no real Gmail change is recorded.")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Export account summary</div>', unsafe_allow_html=True)
st.caption(f"Account: {account_email} · Cleanup size values are estimates only.")
format_choice = st.radio("File type", ["csv", "json"], horizontal=True, key=f"export_format_{account_id}")
if st.button("Prepare export"):
    try:
        path = export_summary(account_id, format_choice)
        st.session_state[f"export_path_{account_id}_{format_choice}"] = str(path)
        st.success("Export is ready to download.")
    except Exception as exc:
        st.error(f"Export failed: {exc}")

export_path = st.session_state.get(f"export_path_{account_id}_{format_choice}")
if export_path and Path(export_path).exists():
    data = Path(export_path).read_bytes()
    st.download_button(
        "Download summary",
        data=data,
        file_name=Path(export_path).name,
        mime="application/json" if format_choice == "json" else "text/csv",
        use_container_width=True,
    )
    st.caption(f"Also saved to the local exports folder: `{export_path}`")
