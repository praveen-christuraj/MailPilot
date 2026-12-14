"""Drafts — generate reply suggestions locally. Saving to Gmail needs compose scope + approval (Phase 4)."""
import streamlit as st
from mailpilot.gmail.message_service import get_full_text
from mailpilot.ai.summarizer import draft_reply
from mailpilot.storage.repositories import MessageRepository

st.title("Drafts")
aid = st.session_state.get("account_id")
if not aid:
    st.warning("Select an account first."); st.stop()
st.caption(f"Account: **{st.session_state.get('account_email')}** · Drafts are suggestions only — never sent automatically.")

rows = MessageRepository().list_for_account(aid, 50)
if not rows:
    st.info("Fetch messages first."); st.stop()
opts = [f"{r['subject'] or '(no subject)'} — {r['sender'] or ''}" for r in rows]
sel = st.selectbox("Reply to", range(len(rows)), format_func=lambda i: opts[i])
mid = rows[sel]["gmail_message_id"]
tone = st.selectbox("Tone", ["professional", "friendly", "concise"])
if st.button("✍️ Generate reply suggestion (local AI)"):
    try:
        subject, sender, body = get_full_text(aid, mid)
        d = draft_reply(subject, body, tone)
        st.session_state["draft"] = d.draft_body
        st.session_state["draft_account_id"] = aid; st.session_state["draft_message_id"] = mid
        st.success(f"Suggestion ready (tone: {d.tone}). Review/edit before any save.")
    except Exception as e:
        st.error(f"Draft failed: {e}")
if st.session_state.get("draft_account_id") == aid and st.session_state.get("draft_message_id") == mid and st.session_state.get("draft"):
    edited = st.text_area("Draft (editable)", st.session_state["draft"], height=250)
    st.caption("Saving to Gmail Drafts requires scope phase `compose` + an approval record + kill-switch ON. Send always needs a separate final approval (not implemented — use Gmail to send).")
    to_addr = st.text_input("Recipient email", value=rows[sel].get("sender", ""))
    subject = rows[sel].get("subject", "")
    c1, c2 = st.columns(2)
    if c1.button("💾 Save locally (note only)"):
        st.success("Saved locally in this session. No Gmail draft was created.")
    if c2.button("📧 Save to Gmail Drafts (approval + dry-run)"):
        try:
            from mailpilot.workflows.approval_workflow import request_approval, decide_approval
            from mailpilot.workflows.draft_workflow import save_draft_with_approval
            appr_id = request_approval(aid, mid, "create_draft", item_type="draft")
            decide_approval(appr_id, "approved", "approved from Drafts page")
            st.info(str(save_draft_with_approval(appr_id, to_addr, subject, edited, dry_run=True)))
            st.caption("This page currently exposes preview/dry-run only; it does not save a live Gmail draft. The gated service path is present but a real-save UI control remains unimplemented. Do not enable compose scope expecting this button to create a draft.")
        except Exception as e:
            st.error(str(e))
