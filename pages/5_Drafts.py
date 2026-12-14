"""Create, edit, and save local reply drafts; Gmail draft creation stays approval-gated."""
import hashlib

import streamlit as st

from config.settings import ACTIONS_ENABLED, GMAIL_SCOPE_PHASE
from mailpilot.ai.summarizer import draft_reply
from mailpilot.gmail.message_service import get_full_text
from mailpilot.storage.repositories import LocalDraftRepository, MessageRepository
from mailpilot.ui import callout, escape, page_header, status_pill

page_header(
    "DRAFTS",
    "Reply drafts",
    "Write a reply with local AI, edit it yourself, and save it locally. Gmail draft creation is a separate, explicit step; MailPilot never sends replies.",
    "✍️",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email", "")
if not account_id:
    st.info("Connect a Gmail account before creating a reply draft.")
    st.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗")
    st.stop()

message_repo = MessageRepository()
draft_repo = LocalDraftRepository()
messages = message_repo.list_for_account(account_id, 100)
local_drafts = draft_repo.list_for_account(account_id, 100)

compose_tab, saved_tab = st.tabs([f"Write a reply · {account_email}", f"Saved locally · {len(local_drafts)}"])
with compose_tab:
    if not messages:
        st.info("Fetch some messages from Inbox first. You can still review saved drafts in the Saved locally tab.")
        st.page_link("pages/2_Inbox_Overview.py", label="Go to Inbox", icon="📨")
    else:
        message_ids = [row["gmail_message_id"] for row in messages]
        preferred_id = st.session_state.get("draft_source_message_id") or st.session_state.get("inbox_selected_id")
        select_key = f"draft_source_index_{account_id}"
        seed_key = f"draft_source_seed_{account_id}"
        seeded_index = next((i for i, mid in enumerate(message_ids) if mid == preferred_id), 0)
        if st.session_state.get(seed_key) != preferred_id and preferred_id in message_ids:
            st.session_state[select_key] = seeded_index
            st.session_state[seed_key] = preferred_id
        if select_key not in st.session_state:
            st.session_state[select_key] = seeded_index
        selected_index = st.selectbox(
            "Reply to",
            options=range(len(messages)),
            format_func=lambda i: f"{messages[i].get('subject') or '(no subject)'} — {messages[i].get('sender') or 'Unknown sender'}",
            key=select_key,
        )
        source = messages[selected_index]
        message_id = source["gmail_message_id"]
        st.session_state["draft_source_message_id"] = message_id

        details_col, tone_col = st.columns([2.2, 1])
        details_col.markdown(f"**To:** {escape(source.get('sender') or '')}")
        details_col.caption(f"Re: {escape(source.get('subject') or '(no subject)')} · Account: {account_email}")
        tone_key = f"draft_tone_{account_id}_{message_id}"
        tone = tone_col.selectbox("Tone", ["professional", "friendly", "concise"], key=tone_key)

        body_key = f"compose_body_{account_id}_{message_id}"
        recipient_key = f"compose_recipient_{account_id}_{message_id}"
        subject_key = f"compose_subject_{account_id}_{message_id}"
        if body_key not in st.session_state:
            st.session_state[body_key] = ""
        if recipient_key not in st.session_state:
            st.session_state[recipient_key] = source.get("sender") or ""
        if subject_key not in st.session_state:
            original_subject = source.get("subject") or ""
            st.session_state[subject_key] = original_subject if original_subject.lower().startswith("re:") else f"Re: {original_subject}" if original_subject else "Re:"

        if st.button("Generate a reply suggestion"):
            try:
                with st.spinner("Reading this message and drafting locally…"):
                    subject, sender, body = get_full_text(account_id, message_id)
                    result = draft_reply(subject, body, tone)
                st.session_state[body_key] = result.draft_body
                st.session_state[recipient_key] = sender or source.get("sender") or ""
                st.session_state[subject_key] = subject if subject.lower().startswith("re:") else f"Re: {subject}" if subject else "Re:"
                st.success(f"Suggestion ready in a {result.tone} tone. Review and edit before saving.")
            except Exception as exc:
                st.error(f"Could not create a reply suggestion: {exc}")

        recipient_col, subject_col = st.columns([1, 1.6])
        recipient = recipient_col.text_input("To", key=recipient_key)
        subject = subject_col.text_input("Subject", key=subject_key)
        edited = st.text_area("Reply draft", key=body_key, height=260, placeholder="Generate a suggestion or write your reply here…")
        st.caption("The original Gmail body is fetched only when needed and kept in memory. Local reply drafts are stored in MailPilot's on-device database.")

        save_local_col, preview_col = st.columns(2)
        if save_local_col.button("Save draft locally", use_container_width=True, disabled=not edited.strip()):
            try:
                saved_id = draft_repo.save(account_id, message_id, recipient, subject, edited, tone)
                st.success(f"Saved locally as draft #{saved_id}. It is available in the Saved locally tab.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save the local draft: {exc}")
        if preview_col.button("Preview Gmail draft save", use_container_width=True, disabled=not edited.strip() or not recipient.strip()):
            try:
                from mailpilot.workflows.approval_workflow import decide_approval, request_approval
                from mailpilot.workflows.draft_workflow import save_draft_with_approval

                approval_id = request_approval(account_id, message_id, "create_draft", item_type="draft")
                decide_approval(approval_id, "approved", "user reviewed draft preview")
                result = save_draft_with_approval(approval_id, recipient, subject, edited, dry_run=True)
                st.info(f"{result['result']}. The Gmail Drafts folder was not changed.")
            except Exception as exc:
                st.error(f"Preview failed: {exc}")

        st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="mp-section-title">Save a copy to Gmail Drafts</div>', unsafe_allow_html=True)
        can_save_gmail = ACTIONS_ENABLED and GMAIL_SCOPE_PHASE in {"compose", "send"}
        approval_fingerprint = hashlib.sha256(chr(0).join((recipient, subject, edited)).encode("utf-8")).hexdigest()[:12]
        if can_save_gmail:
            st.markdown(status_pill("Gmail draft save is configured", "green"), unsafe_allow_html=True)
            reviewed = st.checkbox(
                "I reviewed the recipient, subject, and text, and approve saving this as a Gmail draft (not sending it).",
                key=f"approve_gmail_draft_{account_id}_{message_id}_{approval_fingerprint}",
            )
            if st.button("Save to Gmail Drafts", type="primary", disabled=not reviewed or not edited.strip() or not recipient.strip() or not subject.strip()):
                try:
                    from mailpilot.workflows.approval_workflow import decide_approval, request_approval
                    from mailpilot.workflows.draft_workflow import save_draft_with_approval

                    approval_id = request_approval(account_id, message_id, "create_draft", item_type="draft")
                    decide_approval(approval_id, "approved", "user explicitly approved Gmail draft save")
                    result = save_draft_with_approval(approval_id, recipient, subject, edited, dry_run=False)
                    st.success(f"Saved to Gmail Drafts. Draft ID: {result.get('gmail_draft_id') or 'created'}. MailPilot did not send it.")
                except Exception as exc:
                    st.error(f"Gmail draft was not saved: {exc}")
        else:
            callout(
                "Saving to Gmail is locked until both `GMAIL_SCOPE_PHASE=compose` and `actions.enabled=true` are explicitly configured, followed by reconnecting Gmail for the new scope. You can always save locally instead.",
                "warm",
            )
        st.caption("Sending email is not implemented. Review and send a Gmail draft yourself in Gmail when you are ready.")

with saved_tab:
    if not local_drafts:
        st.info("No local drafts yet. Generate a reply or write one in the Write a reply tab, then choose Save draft locally.")
    else:
        draft_ids = [item["id"] for item in local_drafts]
        selected_draft_id = st.selectbox(
            "Choose a saved draft",
            options=draft_ids,
            format_func=lambda draft_id: next(
                f"{item.get('subject') or '(no subject)'} · {item.get('updated_at') or ''}"
                for item in local_drafts if item["id"] == draft_id
            ),
            key=f"saved_draft_picker_{account_id}",
        )
        saved = draft_repo.get_for_account(account_id, selected_draft_id)
        loaded_key = f"saved_draft_loaded_{account_id}"
        body_key = f"saved_draft_body_{account_id}_{selected_draft_id}"
        recipient_key = f"saved_draft_recipient_{account_id}_{selected_draft_id}"
        subject_key = f"saved_draft_subject_{account_id}_{selected_draft_id}"
        tone_key = f"saved_draft_tone_{account_id}_{selected_draft_id}"
        if st.session_state.get(loaded_key) != selected_draft_id:
            st.session_state[body_key] = saved["body"]
            st.session_state[recipient_key] = saved.get("recipient") or ""
            st.session_state[subject_key] = saved.get("subject") or ""
            st.session_state[tone_key] = saved.get("tone") or "professional"
            st.session_state[loaded_key] = selected_draft_id

        st.caption(f"Saved {saved.get('updated_at') or 'recently'} · account: {account_email} · source message: {saved.get('source_message_id') or 'not linked'}")
        edit_recipient, edit_subject = st.columns([1, 1.6])
        edited_recipient = edit_recipient.text_input("To", key=recipient_key)
        edited_subject = edit_subject.text_input("Subject", key=subject_key)
        edited_tone = st.selectbox("Tone label", ["professional", "friendly", "concise"], key=tone_key)
        edited_body = st.text_area("Edit local draft", key=body_key, height=280)
        save_col, delete_col = st.columns([1, 1])
        if save_col.button("Save changes", use_container_width=True):
            try:
                draft_repo.save(
                    account_id,
                    saved.get("source_message_id"),
                    edited_recipient,
                    edited_subject,
                    edited_body,
                    edited_tone,
                    draft_id=selected_draft_id,
                )
                st.success("Draft updated on this device.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not update this draft: {exc}")
        with delete_col:
            with st.popover("Delete local draft"):
                confirm_delete = st.checkbox("Delete this saved draft", key=f"confirm_delete_draft_{selected_draft_id}")
                if st.button("Delete draft", key=f"delete_draft_{selected_draft_id}", disabled=not confirm_delete):
                    draft_repo.delete_for_account(account_id, selected_draft_id)
                    st.success("Local draft deleted. No Gmail content was changed.")
                    st.session_state.pop(loaded_key, None)
                    st.rerun()
