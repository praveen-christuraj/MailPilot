"""Conversational assistant: describe a request, MailPilot interprets it and runs it."""
from __future__ import annotations

import streamlit as st

from mailpilot.agent.assistant import handle_request
from mailpilot.ai.llm import health_check, provider_label
from mailpilot.storage.repositories import MessageRepository
from mailpilot.ui import callout, escape, page_header, status_pill

page_header(
    "ASSISTANT",
    "Ask MailPilot",
    "Describe what you want in plain language. MailPilot interprets the request, runs the right read-only capability, and explains the result. It never sends or deletes email.",
    "🤖",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email", "")
if not account_id:
    st.info("Connect a Gmail account to use the assistant.")
    st.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗")
    st.stop()

health = health_check()
cached_count = MessageRepository().count_for_account(account_id)
model_ready = bool(health["available"] and health["model_installed"])

status_left, status_right = st.columns([1.4, 1])
with status_left:
    st.markdown(
        f"Account: **{escape(account_email)}** &nbsp; {status_pill('AI ready' if model_ready else 'AI needs setup', 'green' if model_ready else 'amber')} &nbsp; <span class='mp-muted'>{escape(provider_label())}</span>",
        unsafe_allow_html=True,
    )
with status_right:
    st.caption(f"{cached_count} cached message(s) · provider: {escape(str(health.get('provider')))}")

if not model_ready:
    callout(
        f"AI is not ready: {health.get('error') or 'provider unavailable'}. "
        "The assistant can still use its offline keyword router for basic requests, "
        "but summaries, classification, and interpretations need a working model. "
        "Check Settings → AI provider or your .env configuration.",
        "warm",
    )

EXAMPLES = [
    "Give me a digest of what needs attention",
    "Summarise the most recent message",
    "Classify this message and tell me if it is urgent",
    "Draft a friendly reply to the latest email",
    "Find messages from my bank",
    "Scan for cleanup suggestions",
    "Extract action items from the newest message",
]

history_key = f"assistant_history_{account_id}"
if history_key not in st.session_state:
    st.session_state[history_key] = []

with st.container(border=True):
    example_cols = st.columns(len(EXAMPLES))
    for index, (col, example) in enumerate(zip(example_cols, EXAMPLES)):
        if col.button(example, key=f"assistant_example_{index}", use_container_width=True):
            st.session_state[f"assistant_input_{account_id}"] = example
            st.rerun()

    input_key = f"assistant_input_{account_id}"
    user_text = st.text_area(
        "Your request",
        key=input_key,
        height=90,
        placeholder="For example: summarise the latest message and draft a concise reply",
    )
    ask_col, clear_col = st.columns([1, 1])
    asked = ask_col.button("Ask MailPilot", type="primary", use_container_width=True, disabled=not user_text.strip())
    if clear_col.button("Clear conversation", use_container_width=True):
        st.session_state[history_key] = []
        st.rerun()

    if asked:
        request = user_text.strip()
        with st.spinner("MailPilot is interpreting your request…"):
            try:
                turn = handle_request(
                    account_id,
                    request,
                    account_email=account_email,
                    cached_count=cached_count,
                )
            except Exception as exc:  # noqa: BLE001 - show a calm error, keep history
                turn = {
                    "request": request,
                    "plan": {"explanation": "", "steps": []},
                    "results": [],
                    "interpretation": {
                        "answer": f"Something went wrong while handling that request: {type(exc).__name__}.",
                        "highlights": [],
                        "suggested_next": "Try again, or check Settings for AI provider status.",
                    },
                    "model": provider_label(),
                    "provider": provider_label(),
                }
        st.session_state[history_key].append(turn)
        st.session_state[history_key] = st.session_state[history_key][-10:]
        st.session_state.pop(input_key, None)
        st.rerun()

for turn in reversed(st.session_state.get(history_key, [])):
    with st.container(border=True):
        st.markdown('<div class="mp-section-title">You asked</div>', unsafe_allow_html=True)
        st.write(escape(turn.get("request", "")))
        interpretation = turn.get("interpretation") or {}
        st.markdown('<div class="mp-section-title" style="margin-top:.8rem">MailPilot</div>', unsafe_allow_html=True)
        st.write(escape(interpretation.get("answer", "")))
        highlights = interpretation.get("highlights") or []
        if highlights:
            for highlight in highlights:
                st.markdown(f"- {escape(highlight)}")
        if interpretation.get("suggested_next"):
            st.caption(f"Suggested next step: {escape(interpretation['suggested_next'])}")

        plan = turn.get("plan") or {}
        if plan.get("needs_clarification"):
            callout(f"Clarification needed: {plan.get('clarification')}", "warm")
        if plan.get("explanation"):
            st.caption(f"Interpretation: {escape(plan['explanation'])}")

        results = turn.get("results") or []
        if results:
            with st.expander(f"Steps · {len(results)}", expanded=False):
                for item in results:
                    tone = "green" if item.get("status") == "ok" else "amber" if item.get("status") == "needs_input" else "red"
                    st.markdown(
                        f"**{escape(str(item.get('intent')))}** &nbsp; {status_pill(str(item.get('status')), tone)}"
                        + ("" if item.get("read_only") else " &nbsp; " + status_pill("proposal only", "blue")),
                        unsafe_allow_html=True,
                    )
                    if item.get("reason"):
                        st.caption(escape(item["reason"]))
                    if item.get("error"):
                        st.warning(escape(item["error"]))
                    if item.get("data") is not None:
                        st.json(item["data"])

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
callout(
    "The assistant can read and analyse your cached mail, fetch bounded batches, draft suggestions, and record cleanup proposals. "
    "It cannot send, trash, archive, or label Gmail by itself — proposals still need your approval in Cleanup review. "
    "If your configured AI provider is a cloud service, the email text you ask about is sent to that provider; use a local provider for fully on-device inference.",
    "aqua",
)
