"""A transparent control center for manual and not-yet-enabled automation features."""
import streamlit as st

from config.settings import ACTIONS_ENABLED, GMAIL_SCOPE_PHASE
from mailpilot.ai.llm import provider_label
from mailpilot.ui import callout, page_header, status_pill

page_header(
    "CONTROL CENTER",
    "Automations",
    "See what MailPilot can run today, what always needs your review, and which background actions are intentionally not available yet.",
    "⚡",
)

st.markdown(
    '<div class="mp-privacy-strip"><b>Current operating mode:</b> user-started, bounded runs. MailPilot does not watch your account in the background or send messages automatically.</div>',
    unsafe_allow_html=True,
)
st.write("")

items = [
    {
        "icon": "📨",
        "title": "Inbox fetch",
        "status": "Available · manual",
        "tone": "green",
        "body": "Fetch up to a small, explicit batch from Gmail using a query you can see. It stores message metadata and never changes the mailbox.",
        "page": "pages/2_Inbox_Overview.py",
        "link": "Open inbox",
    },
    {
        "icon": "🧠",
        "title": "AI triage and summaries",
        "status": f"Available · {provider_label()}",
        "tone": "green",
        "body": "Run classification, summaries, and reply suggestions on demand. Results are recommendations; the model cannot take Gmail actions.",
        "page": "pages/3_Email_Review.py",
        "link": "Review messages",
    },
    {
        "icon": "✍️",
        "title": "Reply drafts",
        "status": "Available · human reviewed",
        "tone": "blue",
        "body": "Create and keep editable local drafts. Saving to Gmail Drafts is separately scope- and kill-switch-gated. Sending is not implemented.",
        "page": "pages/5_Drafts.py",
        "link": "Open drafts",
    },
    {
        "icon": "🧹",
        "title": "Cleanup suggestions",
        "status": "Available · review each item",
        "tone": "blue",
        "body": "Run a read-only cleanup scan when you choose. Important mail is excluded, size values are estimates, and any Trash action requires an approval and a separate execution step.",
        "page": "pages/4_Cleanup_Review.py",
        "link": "Review cleanup",
    },
    {
        "icon": "🗓️",
        "title": "Scheduled cleanup scans",
        "status": "Not active",
        "tone": "amber",
        "body": "There is no background worker or recurring scheduler in this local release. Cleanup runs only when you click Find cleanup suggestions; it never runs while you are away.",
        "page": "pages/4_Cleanup_Review.py",
        "link": "Run a scan manually",
    },
    {
        "icon": "📤",
        "title": "Auto-send / automatic replies",
        "status": "Not available",
        "tone": "gray",
        "body": "MailPilot does not send email or auto-reply. Draft suggestions are never sent, and permanent deletion is not implemented.",
        "page": "pages/5_Drafts.py",
        "link": "Prepare a draft",
    },
]

for start in range(0, len(items), 2):
    columns = st.columns(2, gap="medium")
    for column, item in zip(columns, items[start:start + 2]):
        with column:
            with st.container(border=True):
                icon_col, text_col = st.columns([.35, 1.65])
                icon_col.markdown(f"<div class='mp-feature-icon'>{item['icon']}</div>", unsafe_allow_html=True)
                text_col.markdown(f"### {item['title']}")
                text_col.markdown(status_pill(item["status"], item["tone"]), unsafe_allow_html=True)
                st.write(item["body"])
                st.page_link(item["page"], label=item["link"], icon=item["icon"])

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Write controls</div>', unsafe_allow_html=True)
if ACTIONS_ENABLED and GMAIL_SCOPE_PHASE != "readonly":
    callout(f"The global action switch is on and the configured Gmail phase is `{GMAIL_SCOPE_PHASE}`. Each supported write still needs an explicit approval; inspect Settings and the action log before enabling real changes.", "warm")
else:
    callout(f"Gmail write mode is locked. Current scope: `{GMAIL_SCOPE_PHASE}` · global actions switch: {'ON' if ACTIONS_ENABLED else 'OFF'}. Read-only browsing and dry-run previews remain available.", "aqua")

st.markdown('<div class="mp-section-title">What runs on a schedule?</div>', unsafe_allow_html=True)
st.markdown(
    "Nothing at the moment. This app runs when you open it and waits for a deliberate click before syncing, analysing, or scanning. "
    "That keeps the current local version predictable: no surprise network runs, no background Trash actions, and no generated reply gets sent."
)
st.page_link("pages/9_Getting_Started.py", label="Read the setup and safety guide", icon="🧭")
