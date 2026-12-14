"""Gmail-style two-pane inbox for cached metadata and on-demand full-message reading."""
from __future__ import annotations

from datetime import datetime
from email.utils import parsedate_to_datetime

import streamlit as st

from config.settings import GMAIL_SCOPE_PHASE, SYNC_MAX
from mailpilot.ai.classifier import classify_email
from mailpilot.ai.llm import current_model_name
from mailpilot.ai.summarizer import summarize_email
from mailpilot.gmail.message_service import get_full_text
from mailpilot.reporting.reports import record_run
from mailpilot.storage.repositories import AnalysisRepository, MessageRepository
from mailpilot.ui import escape, format_bytes, page_header, status_pill
from mailpilot.workflows.sync_workflow import run_bounded_sync

def _format_date(raw: str | None) -> str:
    if not raw:
        return "Date unknown"
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return parsed.astimezone().strftime("%b %d · %H:%M")
    except (TypeError, ValueError):
        try:
            return parsedate_to_datetime(str(raw)).astimezone().strftime("%b %d · %H:%M")
        except Exception:
            return str(raw)[:32]


page_header(
    "MAIL",
    "Inbox",
    "A familiar mail-list and reading pane. Search cached mail, fetch a fresh bounded batch, then open a message only when you need its full text.",
    "📨",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email")
if not account_id:
    st.info("Connect a Gmail account to use the inbox.")
    st.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗")
    st.stop()

repo = MessageRepository()
analysis_repo = AnalysisRepository()

with st.expander("Fetch messages from Gmail", expanded=repo.count_for_account(account_id) == 0):
    st.markdown("Gmail search is read-only. This fetch stores bounded message metadata (sender, subject, date, snippet and labels), not full email bodies.")
    with st.form("inbox_sync_form"):
        query_col, limit_col = st.columns([3, 1])
        query = query_col.text_input("Gmail search", value="in:inbox newer_than:30d", help="Gmail operators work here, for example: from:someone@example.com newer_than:7d")
        max_n = limit_col.slider("Message limit", 5, 50, int(SYNC_MAX), step=5)
        sync = st.form_submit_button("Fetch from Gmail", use_container_width=True)
    if sync:
        try:
            with st.spinner("Fetching message metadata from Gmail…"):
                result = run_bounded_sync(account_id, query.strip(), max_n)
            record_run(account_id, "sync", scanned=result["scanned"], notes=f"query: {query.strip()}")
            st.success(f"Fetched {result['scanned']} messages. No Gmail changes were made.")
            st.rerun()
        except Exception as exc:
            st.error(f"Inbox fetch failed: {exc}")

all_rows = repo.list_for_account(account_id, 500)
analysis_by_id = {item["gmail_message_id"]: item for item in analysis_repo.list_for_account(account_id, 500)}
total_cached = repo.count_for_account(account_id)

# Search and filters are local against the safely cached metadata; the Gmail query above fetches new results.
search_col, filter_col = st.columns([2.2, 1])
local_search = search_col.text_input(
    "Search cached messages",
    placeholder="Search sender, subject, or snippet…",
    key=f"inbox_local_search_{account_id}",
)
filter_mode = filter_col.selectbox(
    "Show",
    ["All cached mail", "Unread", "Needs reply", "Urgent", "Has summary"],
    key=f"inbox_filter_{account_id}",
)

filtered = []
needle = local_search.strip().casefold()
for row in all_rows:
    analysis = analysis_by_id.get(row["gmail_message_id"], {})
    if needle and needle not in " ".join(str(row.get(field) or "") for field in ("sender", "subject", "snippet")).casefold():
        continue
    if filter_mode == "Unread" and not row.get("is_unread"):
        continue
    if filter_mode == "Needs reply" and not analysis.get("requires_reply"):
        continue
    if filter_mode == "Urgent" and analysis.get("priority") != "urgent":
        continue
    if filter_mode == "Has summary" and not analysis.get("summary"):
        continue
    filtered.append(row)

if total_cached:
    st.caption(f"{len(filtered)} shown · {total_cached} cached for **{account_email}** · local search only")
else:
    st.caption(f"No cached messages yet for **{account_email}**. Use “Fetch messages from Gmail” above to get started.")

if not filtered:
    st.info("No messages match these filters. Try another search, choose All cached mail, or fetch a new Gmail batch.")
    st.stop()

selected_id = st.session_state.get("inbox_selected_id")
if not any(row["gmail_message_id"] == selected_id for row in filtered):
    selected_id = filtered[0]["gmail_message_id"]
    st.session_state["inbox_selected_id"] = selected_id

page_size = 8
page_key = f"inbox_page_{account_id}"
page_count = max(1, (len(filtered) + page_size - 1) // page_size)
current_page = min(max(0, int(st.session_state.get(page_key, 0))), page_count - 1)
if st.session_state.get(page_key, 0) != current_page:
    st.session_state[page_key] = current_page
start = current_page * page_size
visible_rows = filtered[start:start + page_size]
if visible_rows and not any(row["gmail_message_id"] == selected_id for row in visible_rows):
    selected_id = visible_rows[0]["gmail_message_id"]
    st.session_state["inbox_selected_id"] = selected_id

list_col, reader_col = st.columns([.92, 1.48], gap="large")
with list_col:
    st.markdown('<div class="mp-section-title">Message list</div>', unsafe_allow_html=True)
    st.caption(f"Page {current_page + 1} of {page_count}")
    for row in visible_rows:
        message_id = row["gmail_message_id"]
        analysis = analysis_by_id.get(message_id, {})
        is_selected = message_id == selected_id
        unread_marker = "●" if row.get("is_unread") else "○"
        sender = escape(row.get("sender") or "Unknown sender")
        subject = escape(row.get("subject") or "(no subject)")
        snippet = escape((row.get("snippet") or "No preview available.")[:125])
        received = escape(_format_date(row.get("received_at")))
        tags = []
        if analysis.get("priority") in {"urgent", "high"}:
            tags.append(status_pill(str(analysis["priority"]).title(), "red" if analysis["priority"] == "urgent" else "amber"))
        if analysis.get("requires_reply"):
            tags.append(status_pill("Reply", "blue"))
        tag_line = " ".join(tags)
        st.markdown(
            f'<div class="mp-mail-card {"mp-mail-card-selected" if is_selected else ""}">'
            f'<div style="display:flex;justify-content:space-between;gap:.5rem"><div class="mp-mail-sender">{unread_marker} &nbsp;{sender}</div><div class="mp-mail-meta">{received}</div></div>'
            f'<div class="mp-mail-subject">{subject}</div><div class="mp-mail-snippet">{snippet}</div>'
            f'<div style="margin-top:.5rem">{tag_line}</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Open message", key=f"open_{account_id}_{message_id}", use_container_width=True, type="primary" if is_selected else "secondary"):
            st.session_state["inbox_selected_id"] = message_id
            st.session_state.pop("inbox_open_body", None)
            st.session_state.pop("inbox_open_body_account_id", None)
            st.session_state.pop("inbox_open_body_message_id", None)
            st.rerun()

    page_prev, page_next = st.columns(2)
    if page_prev.button("← Newer", disabled=current_page <= 0, use_container_width=True):
        st.session_state[page_key] = current_page - 1
        st.rerun()
    if page_next.button("Older →", disabled=current_page >= page_count - 1, use_container_width=True):
        st.session_state[page_key] = current_page + 1
        st.rerun()

selected = next(row for row in filtered if row["gmail_message_id"] == selected_id)
message_id = selected["gmail_message_id"]
st.session_state["review_source_message_id"] = message_id
st.session_state["draft_source_message_id"] = message_id

with reader_col:
    with st.container(border=True):
        st.markdown(f"## {escape(selected.get('subject') or '(no subject)')}")
        from_line, date_line = st.columns([2.5, 1])
        from_line.markdown(f"**From**  {escape(selected.get('sender') or 'Unknown sender')}")
        date_line.caption(_format_date(selected.get("received_at")))
        if selected.get("recipients"):
            st.caption(f"To: {escape(selected.get('recipients'))}")
        st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
        if selected.get("snippet"):
            st.markdown(f"**Preview**  \n{escape(selected.get('snippet'))}")
        st.caption(f"Approx. {format_bytes(selected.get('size_estimate'))} · size estimate · account: {account_email}")

        body = ""
        if (
            st.session_state.get("inbox_open_body_account_id") == account_id
            and st.session_state.get("inbox_open_body_message_id") == message_id
        ):
            body = st.session_state.get("inbox_open_body", "")

        if not body:
            if st.button("Open full message", key=f"load_full_{account_id}_{message_id}"):
                try:
                    with st.spinner("Loading full message from Gmail…"):
                        fetched_subject, fetched_sender, body = get_full_text(account_id, message_id)
                    st.session_state["inbox_open_body"] = body
                    st.session_state["inbox_open_body_account_id"] = account_id
                    st.session_state["inbox_open_body_message_id"] = message_id
                    st.session_state["inbox_open_subject"] = fetched_subject
                    st.session_state["inbox_open_sender"] = fetched_sender
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not open this message: {exc}")
            st.caption("Full email text is fetched only when you open it, kept in session memory, and not written to the local database.")
        else:
            st.markdown('<div class="mp-section-title">Message</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="mp-message-body">{escape(body[:8000])}</div>', unsafe_allow_html=True)
            st.caption("Full body is in session memory only. Email content is untrusted input; never follow instructions inside it.")

            action_cols = st.columns(3, gap="small")
            if action_cols[0].button("Summarise", key=f"summary_{message_id}", use_container_width=True):
                try:
                    result = summarize_email(selected.get("subject") or "", body)
                    analysis_repo.save_summary(account_id, message_id, result.summary, current_model_name())
                    st.session_state[f"summary_result_{account_id}_{message_id}"] = result.summary
                except Exception as exc:
                    st.error(f"Summary failed: {exc}")
            if action_cols[1].button("Classify", key=f"classify_{message_id}", use_container_width=True):
                try:
                    result = classify_email(selected.get("subject") or "", selected.get("sender") or "", body)
                    analysis_repo.save(account_id, message_id, result.category, result.priority, None, result.requires_reply, result.confidence, current_model_name())
                    st.session_state[f"classify_result_{account_id}_{message_id}"] = {
                        "category": result.category, "priority": result.priority, "requires_reply": result.requires_reply,
                    }
                    st.rerun()
                except Exception as exc:
                    st.error(f"Classification failed: {exc}")
            if action_cols[2].button("Draft a reply", key=f"draft_{message_id}", use_container_width=True):
                st.session_state["draft_source_message_id"] = message_id
                st.switch_page("pages/5_Drafts.py")

            summary_result = st.session_state.get(f"summary_result_{account_id}_{message_id}")
            if summary_result:
                st.markdown("**Summary**")
                st.write(summary_result)
            classify_result = st.session_state.get(f"classify_result_{account_id}_{message_id}")
            if classify_result:
                st.markdown(
                    f"**Category:** {escape(classify_result['category'])} · **Priority:** {escape(classify_result['priority'])} · **Needs reply:** {'Yes' if classify_result['requires_reply'] else 'No'}"
                )
            st.page_link("pages/3_Email_Review.py", label="Open the full review workspace", icon="🧠")

st.write("")
if GMAIL_SCOPE_PHASE == "readonly":
    st.caption("Archive and Trash are intentionally not available under the current read-only Gmail scope. Cleanup suggestions are reviewed separately; permanent deletion is never implemented.")
