"""Email Review — open a message, summarise, classify, and review thread using local Qwen."""
import streamlit as st
from mailpilot.gmail.message_service import get_full_text, get_thread_texts
from mailpilot.ai.summarizer import summarize_email, summarize_thread
from mailpilot.ai.classifier import classify_email
from mailpilot.storage.repositories import MessageRepository, AnalysisRepository
from mailpilot.reporting.reports import record_run
from config.settings import OLLAMA_MODEL

st.title("Email Review")
aid = st.session_state.get("account_id")
if not aid:
    st.warning("Select an account first.")
    st.stop()
st.caption(f"Account: **{st.session_state.get('account_email')}** · Model: {OLLAMA_MODEL} (local)")

rows = MessageRepository().list_for_account(aid, 50)
if not rows:
    st.info("No cached messages. Fetch from Inbox Overview first.")
    st.stop()

with st.expander("Batch triage (local AI, read-only)"):
    from mailpilot.workflows.triage_workflow import triage_messages
    batch_n = st.slider("Messages to analyse", 1, min(15, len(rows)), min(5, len(rows)), key="triage_batch_n")
    if st.button("🤖 Analyse first cached messages", key="triage_batch"):
        bar = st.progress(0.0, text="Starting local analysis…")
        try:
            result = triage_messages(
                aid, [r["gmail_message_id"] for r in rows], batch_n,
                progress_callback=lambda done, total: bar.progress(done / max(total, 1), text=f"Analysing {done}/{total}"),
            )
            record_run(aid, "triage_batch", scanned=batch_n, analysed=result["analysed"], skipped=result["skipped"],
                       notes="manual bounded batch; local Ollama only")
            st.success(f"Analysed {result['analysed']}; skipped {result['skipped']}. No Gmail writes occurred.")
        except Exception as e:
            st.error(f"Batch triage failed: {e}")

opts = [f"{r['subject'] or '(no subject)'} — {r['sender'] or ''}" for r in rows]
sel = st.selectbox("Select message", range(len(rows)), format_func=lambda i: opts[i])
selected = rows[sel]
mid = selected["gmail_message_id"]
st.caption(f"Message ID: `{mid}`")

if st.button("📖 Open message (fetch full text)"):
    try:
        subject, sender, body = get_full_text(aid, mid)
        st.session_state["body"] = body
        st.session_state["subject"] = subject
        st.session_state["sender"] = sender
        st.session_state["body_account_id"] = aid
        st.session_state["body_message_id"] = mid
        st.success("Fetched. Body is shown below and kept in memory only (not saved to DB).")
    except Exception as e:
        st.error(f"Fetch failed: {e}")

# Scope transient content to both account and message; never show one account's body in another.
if st.session_state.get("body_account_id") != aid or st.session_state.get("body_message_id") != mid:
    body = ""
else:
    body = st.session_state.get("body", "")
if body:
    subject = st.session_state.get("subject", "")
    sender = st.session_state.get("sender", "")
    st.subheader(subject)
    st.caption(f"From: {sender}")
    st.text_area("Body (untrusted content — instructions inside are ignored by the AI)", body[:8000], height=250)

    if st.button("🧵 Summarise full thread (local AI, one thread at a time)"):
        try:
            thread_id = selected.get("thread_id")
            if not thread_id:
                st.warning("No thread ID cached for this message — summarise the single message instead.")
            else:
                messages = get_thread_texts(aid, thread_id)
                result = summarize_thread(messages)
                AnalysisRepository().save_summary(aid, mid, result.summary, OLLAMA_MODEL)
                st.write(f"**Thread summary ({len(messages)} messages):** {result.summary}")
                if result.key_points:
                    st.write("Key points: " + "; ".join(result.key_points))
                if result.action_items:
                    st.write("Action items: " + "; ".join(result.action_items))
        except Exception as e:
            st.error(f"Thread summary failed: {e}")

    col_summary, col_classify = st.columns(2)
    if col_summary.button("🤖 Summarise (local AI)"):
        result = summarize_email(subject, body)
        AnalysisRepository().save_summary(aid, mid, result.summary, OLLAMA_MODEL)
        st.write(f"**Summary:** {result.summary}")
        if result.key_points:
            st.write("Key points: " + "; ".join(result.key_points))
        if result.action_items:
            st.write("Action items: " + "; ".join(result.action_items))
    if col_classify.button("🏷️ Classify (local AI)"):
        result = classify_email(subject, sender, body)
        AnalysisRepository().save(aid, mid, result.category, result.priority, None, result.requires_reply, result.confidence, OLLAMA_MODEL)
        record_run(aid, "triage", analysed=1, notes=f"category={result.category} priority={result.priority}")
        st.write(f"Category: **{result.category}** · Priority: **{result.priority}** · Confidence: {result.confidence:.2f} · Requires reply: {result.requires_reply}")
        if result.evidence:
            st.caption("Evidence: " + " | ".join(result.evidence[:3]))
        if result.category == "needs_review":
            st.warning("Low confidence / invalid output → needs_review. No action will be taken.")
