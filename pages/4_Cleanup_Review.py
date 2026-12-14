"""Cleanup Review — candidates + approval queue. Dry-run default. No 'Clean all'."""
import streamlit as st
from mailpilot.workflows.cleanup_workflow import generate_candidates
from mailpilot.storage.repositories import CleanupRepository, ApprovalRepository, MessageRepository
from mailpilot.workflows.approval_workflow import request_approval, decide_approval, execute_approved_action
from mailpilot.reporting.reports import record_run

st.title("Cleanup Review")
aid = st.session_state.get("account_id")
if not aid:
    st.warning("Select an account first."); st.stop()
st.caption(f"Account: **{st.session_state.get('account_email')}** · Sizes are Gmail sizeEstimate sums — **estimates only**, not exact storage accounting.")

if st.button("🔍 Generate cleanup recommendations (read-only search)"):
    try:
        with st.spinner("Searching Gmail…"):
            r = generate_candidates(aid)
        record_run(aid, "cleanup_scan", scanned=r["created"], skipped=r["excluded"], pending_review=r["created"],
                   notes=f"estimated recoverable (estimate): {r['estimated_recoverable_bytes']} bytes")
        st.success(f"Created {r['created']} candidates, excluded {r['excluded']} important messages. Estimated recoverable: ~{r['estimated_recoverable_bytes']} bytes (estimate only). Nothing was deleted.")
        st.rerun()
    except Exception as e:
        st.error(f"Cleanup scan failed: {e}")

repo = CleanupRepository(); msg_repo = MessageRepository()
pending = repo.list_pending(aid)
st.subheader(f"Pending candidates ({len(pending)})")
# Grouped summary by sender (review aid — decisions are still per-item, never bulk)
if pending:
    from mailpilot.policy.rules import group_candidates
    enriched = []
    for c in pending:
        try: m = msg_repo.get_for_account(aid, c["gmail_message_id"])
        except Exception: m = {}
        enriched.append({**c, "sender": m.get("sender")})
    groups = group_candidates(enriched)
    st.caption(f"Grouped by sender: {len(groups)} sender(s) · largest: {max((len(v) for v in groups.values()), default=0)} messages")
    for sender, items in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:5]:
        st.caption(f"- {sender}: {len(items)} candidate(s)")
for c in pending:
    try: meta = msg_repo.get_for_account(aid, c["gmail_message_id"])
    except Exception: meta = {}
    with st.expander(f"{meta.get('subject') or c['gmail_message_id']} — {meta.get('sender') or ''} (~{c['estimated_size']} bytes est.)"):
        st.write(f"Reason: {c['reason']}")
        st.write(f"Date: {meta.get('received_at') or 'unknown'} · Account: {st.session_state.get('account_email')}")
        col_a, col_b, col_c = st.columns(3)
        if col_a.button("✅ Approve Trash", key=f"ap_{c['id']}"):
            try:
                appr_id = request_approval(aid, c["gmail_message_id"], "trash")
                decide_approval(appr_id, "approved", "approved from Cleanup Review")
                st.success(f"Approval #{appr_id} recorded. Execute it below (dry-run first).")
                st.rerun()
            except Exception as e: st.error(str(e))
        if col_b.button("❌ Reject (keep)", key=f"rj_{c['id']}"):
            repo.set_status(aid, c["gmail_message_id"], "rejected"); st.success("Rejected — decision preserved."); st.rerun()
        if col_c.button("👁️ Dry-run preview", key=f"dr_{c['id']}"):
            st.info(f"Dry run: would move `{c['gmail_message_id']}` to Trash on {st.session_state.get('account_email')}. No change made.")

st.divider()
st.subheader("Pending approvals — execute (dry-run default)")
approvals = ApprovalRepository().list_pending(aid)
approved = [a for a in approvals if a["decision"] == "approved"]
# Show approved ones from full list via direct query
from mailpilot.storage.database import get_connection
conn = get_connection()
rows = conn.execute("SELECT * FROM approvals WHERE account_id=? AND decision='approved' ORDER BY created_at DESC LIMIT 20", (aid,)).fetchall()
conn.close()
if not rows: st.caption("No approved actions awaiting execution.")
for a in rows:
    with st.expander(f"Approval #{a['id']}: {a['requested_action']} → `{a['target_id']}`"):
        st.write(f"Account: {st.session_state.get('account_email')} · Action: {a['requested_action']} · Dry-run is default.")
        if st.button("▶️ Execute (dry-run preview)", key=f"exd_{a['id']}"):
            try: st.info(str(execute_approved_action(a["id"], dry_run=True)))
            except Exception as e: st.error(str(e))
        if st.button("▶️ Execute for real (requires kill-switch ON)", key=f"exr_{a['id']}"):
            try: st.success(str(execute_approved_action(a["id"], dry_run=False)))
            except Exception as e: st.error(str(e))
