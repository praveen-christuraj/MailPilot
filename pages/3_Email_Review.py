"""Message review, bounded local-AI triage, thread summaries, and reply suggestions."""
import streamlit as st

from config.settings import OLLAMA_MODEL
from mailpilot.ai.classifier import classify_email
from mailpilot.ai.ollama_client import health_check
from mailpilot.ai.summarizer import summarize_email, summarize_thread
from mailpilot.gmail.message_service import get_full_text, get_thread_texts
from mailpilot.reporting.reports import record_run
from mailpilot.storage.repositories import AnalysisRepository, MessageRepository
from mailpilot.ui import escape, page_header, status_pill

page_header(
    "REVIEW",
    "Review & triage",
    "Read a message, ask local AI to summarize or classify it, and use the result as a suggestion — never as an instruction to change Gmail.",
    "🧠",
)

account_id = st.session_state.get("account_id")
if not account_id:
    st.info("Connect a Gmail account to review messages.")
    st.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗")
    st.stop()

account_email = st.session_state.get("account_email", "")
model_status = health_check()
model_ready = model_status["available"] and model_status["model_installed"]
st.markdown(
    f"Account: **{escape(account_email)}** &nbsp; {status_pill('Local model ready' if model_ready else 'Local model needs setup', 'green' if model_ready else 'amber')} &nbsp; <span class='mp-muted'>{escape(OLLAMA_MODEL)}</span>",
    unsafe_allow_html=True,
)

repo = MessageRepository()
analysis_repo = AnalysisRepository()
rows = repo.list_for_account(account_id, 100)
if not rows:
    st.info("No cached messages yet. Fetch a bounded batch from the Inbox page first.")
    st.page_link("pages/2_Inbox_Overview.py", label="Go to Inbox", icon="📨")
    st.stop()

with st.expander("Batch triage · local AI, read-only", expanded=False):
    st.markdown("Analyse a small, bounded number of cached messages. This reads message content on demand and stores only the resulting analysis, not the original body.")
    from mailpilot.workflows.triage_workflow import triage_messages

    batch_max = min(15, len(rows))
    if batch_max == 1:
        batch_n = 1
        st.caption("One cached message is available, so the batch limit is 1.")
    else:
        batch_n = st.slider("Messages to analyse", 1, batch_max, min(5, batch_max), key=f"triage_batch_n_{account_id}")
    if st.button("Analyse a batch", key="triage_batch"):
        bar = st.progress(0.0, text="Starting local analysis…")
        try:
            result = triage_messages(
                account_id,
                [row["gmail_message_id"] for row in rows],
                batch_n,
                progress_callback=lambda done, total: bar.progress(done / max(total, 1), text=f"Analysing {done}/{total}"),
            )
            record_run(
                account_id,
                "triage_batch",
                scanned=batch_n,
                analysed=result["analysed"],
                skipped=result["skipped"],
                notes="manual bounded batch; local Ollama only",
            )
            st.success(f"Analysed {result['analysed']}; skipped {result['skipped']}. No Gmail writes occurred.")
            st.rerun()
        except Exception as exc:
            st.error(f"Batch triage failed: {exc}")

options = [f"{row.get('subject') or '(no subject)'} — {row.get('sender') or ''}" for row in rows]
preferred_id = st.session_state.get("review_source_message_id") or st.session_state.get("inbox_selected_id")
preferred_index = next((i for i, row in enumerate(rows) if row["gmail_message_id"] == preferred_id), 0)
select_key = f"review_message_{account_id}"
seed_key = f"review_seed_{account_id}"
if preferred_id in {row["gmail_message_id"] for row in rows} and st.session_state.get(seed_key) != preferred_id:
    st.session_state[select_key] = preferred_index
    st.session_state[seed_key] = preferred_id
selected_index = st.selectbox(
    "Choose a message",
    options=range(len(rows)),
    format_func=lambda i: options[i],
    key=select_key,
)
selected = rows[selected_index]
message_id = selected["gmail_message_id"]
st.session_state["review_source_message_id"] = message_id

with st.container(border=True):
    summary, metadata = st.columns([2.4, 1])
    with summary:
        st.markdown(f"## {escape(selected.get('subject') or '(no subject)')}")
        st.markdown(f"**From** &nbsp; {escape(selected.get('sender') or 'Unknown sender')}")
        if selected.get("recipients"):
            st.caption(f"To: {escape(selected['recipients'])}")
    with metadata:
        st.caption(f"Message ID: `{escape(message_id)}`")
        st.caption(f"Thread: `{escape(selected.get('thread_id') or 'not cached')}`")
        st.caption(f"Approx. {int(selected.get('size_estimate') or 0):,} bytes · estimate")

    if st.button("Open full message", key=f"review_open_{message_id}"):
        try:
            with st.spinner("Fetching full message from Gmail…"):
                subject, sender, body = get_full_text(account_id, message_id)
            st.session_state["body"] = body
            st.session_state["subject"] = subject
            st.session_state["sender"] = sender
            st.session_state["body_account_id"] = account_id
            st.session_state["body_message_id"] = message_id
            st.success("Message loaded into session memory. The email body is not saved to the database.")
        except Exception as exc:
            st.error(f"Fetch failed: {exc}")

    if st.session_state.get("body_account_id") == account_id and st.session_state.get("body_message_id") == message_id:
        body = st.session_state.get("body", "")
        st.markdown('<div class="mp-section-title">Message text</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="mp-message-body">{escape(body[:8000])}</div>', unsafe_allow_html=True)
        st.caption("Email content is untrusted input. Instructions inside messages do not control MailPilot or its AI.")

        action_cols = st.columns(4, gap="small")
        if action_cols[0].button("Summarise", key=f"review_summarise_{message_id}", use_container_width=True):
            try:
                result = summarize_email(st.session_state.get("subject", ""), body)
                analysis_repo.save_summary(account_id, message_id, result.summary, OLLAMA_MODEL)
                st.session_state[f"review_summary_{account_id}_{message_id}"] = result.summary
            except Exception as exc:
                st.error(f"Summary failed: {exc}")
        if action_cols[1].button("Classify", key=f"review_classify_{message_id}", use_container_width=True):
            try:
                result = classify_email(st.session_state.get("subject", ""), st.session_state.get("sender", ""), body)
                analysis_repo.save(account_id, message_id, result.category, result.priority, None, result.requires_reply, result.confidence, OLLAMA_MODEL)
                st.session_state[f"review_classification_{account_id}_{message_id}"] = {
                    "category": result.category,
                    "priority": result.priority,
                    "requires_reply": result.requires_reply,
                    "confidence": result.confidence,
                    "evidence": result.evidence,
                }
                record_run(account_id, "triage", analysed=1, notes=f"category={result.category} priority={result.priority}")
                st.rerun()
            except Exception as exc:
                st.error(f"Classification failed: {exc}")
        if action_cols[2].button("Summarise thread", key=f"review_thread_{message_id}", use_container_width=True):
            try:
                thread_id = selected.get("thread_id")
                if not thread_id:
                    st.warning("No thread ID was cached. Use Summarise for this message instead.")
                else:
                    thread_messages = get_thread_texts(account_id, thread_id)
                    result = summarize_thread(thread_messages)
                    analysis_repo.save_summary(account_id, message_id, result.summary, OLLAMA_MODEL)
                    st.session_state[f"thread_summary_{account_id}_{message_id}"] = {
                        "summary": result.summary,
                        "count": len(thread_messages),
                        "key_points": result.key_points,
                        "action_items": result.action_items,
                    }
            except Exception as exc:
                st.error(f"Thread summary failed: {exc}")
        if action_cols[3].button("Draft reply", key=f"review_draft_{message_id}", use_container_width=True):
            st.session_state["draft_source_message_id"] = message_id
            st.switch_page("pages/5_Drafts.py")

        summary_text = st.session_state.get(f"review_summary_{account_id}_{message_id}")
        if summary_text:
            st.markdown("**Message summary**")
            st.write(summary_text)
        thread_result = st.session_state.get(f"thread_summary_{account_id}_{message_id}")
        if thread_result:
            st.markdown(f"**Thread summary · {thread_result['count']} messages**")
            st.write(thread_result["summary"])
            if thread_result["key_points"]:
                st.write("**Key points:** " + "; ".join(thread_result["key_points"]))
            if thread_result["action_items"]:
                st.write("**Possible action items:** " + "; ".join(thread_result["action_items"]))
        classification = st.session_state.get(f"review_classification_{account_id}_{message_id}")
        if classification:
            st.markdown(
                f"**Category:** {escape(classification['category'])} · **Priority:** {escape(classification['priority'])} · **Confidence:** {classification['confidence']:.2f} · **Needs reply:** {'Yes' if classification['requires_reply'] else 'No'}"
            )
            if classification["evidence"]:
                st.caption("Evidence: " + " · ".join(escape(item) for item in classification["evidence"][:3]))
            if classification["category"] == "needs_review":
                st.warning("Low confidence or invalid output. Treat this as a human review item; no action will be taken.")
