"""Human-reviewed cleanup recommendations with dry-run as the default."""
import streamlit as st

from config.settings import ACTIONS_ENABLED, GMAIL_SCOPE_PHASE
from mailpilot.reporting.reports import record_run
from mailpilot.storage.database import get_connection
from mailpilot.storage.repositories import ApprovalRepository, CleanupRepository, MessageRepository
from mailpilot.ui import callout, escape, format_bytes, page_header, status_pill
from mailpilot.workflows.approval_workflow import (
    decide_approval,
    execute_approved_action,
    request_approval,
)
from mailpilot.workflows.cleanup_workflow import generate_candidates

page_header(
    "CLEANUP",
    "Cleanup review",
    "Find older or larger mail, review every suggestion, and decide one message at a time. A scan never moves or deletes anything.",
    "🧹",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email", "")
if not account_id:
    st.info("Connect a Gmail account before reviewing cleanup suggestions.")
    st.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗")
    st.stop()

write_ready = ACTIONS_ENABLED and GMAIL_SCOPE_PHASE in {"modify", "compose", "send"}
if write_ready:
    callout(f"Write controls are enabled for {account_email}. Each message still needs explicit approval; the app will never permanently delete mail.", "warm")
else:
    callout("Safe mode is active: Gmail is read-only and/or the global write kill-switch is off. You can scan and preview suggestions, but real Gmail changes are blocked.", "aqua")

repo = CleanupRepository()
message_repo = MessageRepository()
pending = repo.list_pending(account_id)
pending_bytes = sum(int(item.get("estimated_size") or 0) for item in pending)
summary_cols = st.columns(3, gap="medium")
summary_cols[0].metric("Pending suggestions", len(pending))
summary_cols[1].metric("Potential space", f"~{format_bytes(pending_bytes)}")
summary_cols[2].metric("Background schedule", "Off")
summary_cols[2].caption("Cleanup scans are user-started in this release.")

scan_col, help_col = st.columns([1, 1.2])
with scan_col:
    if st.button("Find cleanup suggestions", use_container_width=True):
        try:
            with st.spinner("Searching Gmail with read-only queries…"):
                result = generate_candidates(account_id)
            record_run(
                account_id,
                "cleanup_scan",
                scanned=result["created"],
                skipped=result["excluded"],
                pending_review=result["created"],
                notes=f"estimated recoverable (estimate): {result['estimated_recoverable_bytes']} bytes",
            )
            st.success(
                f"Found {result['created']} suggestions; {result['excluded']} important messages were excluded. "
                f"Potential space: ~{format_bytes(result['estimated_recoverable_bytes'])} (estimate only). No mail was changed."
            )
            st.rerun()
        except Exception as exc:
            st.error(f"Cleanup scan failed: {exc}")
with help_col:
    st.page_link("pages/8_Automations.py", label="See what's automated (and what's not)", icon="⚡")

with st.expander("What cleanup scans look for", expanded=False):
    st.markdown(
        "MailPilot searches a small set of Gmail query patterns for old attachments, promotions, updates, and large messages. "
        "Important keywords such as receipts, bills, travel, security notices, tax, legal, and insurance are excluded before a suggestion is created. "
        "Estimated size is Gmail's `sizeEstimate` sum — it is not exact storage accounting."
    )
    st.code("older_than:1y has:attachment\ncategory:promotions older_than:6m\ncategory:updates older_than:1y\nhas:attachment larger:10M", language=None)

pending = repo.list_pending(account_id)
st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown(f'<div class="mp-section-title">Review suggestions <span class="mp-muted">· {len(pending)} pending</span></div>', unsafe_allow_html=True)
if not pending:
    st.info("Nothing is waiting for review. You can run a new scan whenever you are ready.")
else:
    from mailpilot.policy.rules import group_candidates

    enriched = []
    metadata_by_id = {}
    for candidate in pending:
        try:
            metadata = message_repo.get_for_account(account_id, candidate["gmail_message_id"])
        except Exception:
            metadata = {}
        metadata_by_id[candidate["gmail_message_id"]] = metadata
        enriched.append({**candidate, "sender": metadata.get("sender")})
    groups = group_candidates(enriched)
    st.caption(f"Grouped for scanning comfort: {len(groups)} sender(s). Decisions are always individual — no bulk trash action.")
    with st.expander("Sender overview"):
        for sender, candidates in sorted(groups.items(), key=lambda item: -len(item[1]))[:10]:
            st.write(f"**{escape(sender)}** · {len(candidates)} suggestion(s)")

    for candidate in pending:
        message_id = candidate["gmail_message_id"]
        metadata = metadata_by_id.get(message_id, {})
        subject = metadata.get("subject") or "(no subject)"
        sender = metadata.get("sender") or "Unknown sender"
        with st.container(border=True):
            top_left, top_right = st.columns([3, 1])
            top_left.markdown(f"**{escape(subject)}**")
            top_left.caption(f"{escape(sender)} · {escape(metadata.get('received_at') or 'Date unknown')}")
            top_right.markdown(status_pill(f"~{format_bytes(candidate.get('estimated_size'))}", "amber"), unsafe_allow_html=True)
            st.write(f"**Why suggested:** {escape(candidate.get('reason') or 'Matched a cleanup query.')}")
            st.caption(f"Account: {account_email} · Size is an estimate, not an exact amount.")

            button_cols = st.columns(3, gap="small")
            if button_cols[0].button("Approve for Trash", key=f"approve_{candidate['id']}", use_container_width=True):
                try:
                    approval_id = request_approval(account_id, message_id, "trash")
                    decide_approval(approval_id, "approved", "approved from Cleanup Review")
                    st.success(f"Approval #{approval_id} recorded. Nothing changes until execution is deliberately requested below.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not record approval: {exc}")
            if button_cols[1].button("Keep this message", key=f"reject_{candidate['id']}", use_container_width=True):
                repo.set_status(account_id, message_id, "rejected")
                st.success("Suggestion dismissed. The email remains in Gmail.")
                st.rerun()
            if button_cols[2].button("Preview only", key=f"preview_{candidate['id']}", use_container_width=True):
                st.info(f"Dry run: MailPilot would move this one message to Trash on {account_email}. No Gmail change was made.")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Approved actions</div>', unsafe_allow_html=True)
connection = get_connection()
approved_rows = connection.execute(
    "SELECT * FROM approvals WHERE account_id=? AND decision='approved' ORDER BY created_at DESC LIMIT 30",
    (account_id,),
).fetchall()
connection.close()
if not approved_rows:
    st.caption("No approved actions are waiting for execution.")
else:
    for approval in approved_rows:
        with st.expander(f"Approval #{approval['id']} · {approval['requested_action']} · {approval['target_id']}"):
            try:
                metadata = message_repo.get_for_account(account_id, approval["target_id"])
            except Exception:
                metadata = {}
            st.write(f"**{escape(metadata.get('subject') or '(no subject)')}** · {escape(metadata.get('sender') or 'Unknown sender')}")
            st.caption(f"Account: {account_email} · Action: {approval['requested_action']} · Each approval is for one message.")
            if st.button("Run dry-run preview", key=f"dryrun_{approval['id']}"):
                try:
                    st.info(str(execute_approved_action(approval["id"], dry_run=True)))
                except Exception as exc:
                    st.error(str(exc))
            if write_ready:
                confirm = st.checkbox(
                    "I reviewed this message and confirm moving it to Gmail Trash",
                    key=f"confirm_real_{approval['id']}",
                )
                if st.button("Move this message to Trash", key=f"real_{approval['id']}", type="primary", disabled=not confirm):
                    try:
                        result = execute_approved_action(approval["id"], dry_run=False)
                        st.success(str(result))
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Gmail did not change: {exc}")
            else:
                st.caption("Real execution is unavailable until Gmail scope is upgraded and `actions.enabled` is explicitly turned on in configuration. Dry-run remains safe.")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
callout("Scheduled cleanup is not active in this local release. A scan runs only when you click Find cleanup suggestions; it will never run or trash mail in the background.", "warm")
