"""MailPilot — local-first email workspace and Streamlit navigation shell."""
from __future__ import annotations

import streamlit as st

from mailpilot.ai.llm import health_check, ollama_install_command, provider_label
from mailpilot.core.account_manager import AccountManager
from mailpilot.core.config_loader import setup_logging
from mailpilot.storage.database import init_db
from mailpilot.storage.repositories import (
    AnalysisRepository,
    ApprovalRepository,
    CleanupRepository,
    MessageRepository,
)
from mailpilot.ui import APP_ICON, HERO_IMAGE, escape, install_theme, metric_tile, status_pill

setup_logging()
init_db()

st.set_page_config(
    page_title="MailPilot · Local inbox",
    page_icon=str(APP_ICON),
    layout="wide",
    initial_sidebar_state="expanded",
)
install_theme()


def _render_home() -> None:
    """A welcoming landing page that turns the main workflows into clear next steps."""
    account_id = st.session_state.get("account_id")
    account_email = st.session_state.get("account_email", "")

    left, right = st.columns([1.12, .88], gap="large")
    with left:
        st.markdown(
            '<section class="mp-hero">'
            '<div class="mp-hero-kicker">Local-first email workspace</div>'
            '<h1>Your inbox,<br>with a little more calm.</h1>'
            '<p>MailPilot helps you find what matters, understand long threads, draft thoughtful replies, and review cleanup suggestions — one deliberate step at a time.</p>'
            '<div class="mp-hero-quiet">Private by design · Human in control · No automatic sending</div>'
            '</section>',
            unsafe_allow_html=True,
        )
        st.write("")
        cta_left, cta_right = st.columns([1, 1])
        if not account_id:
            cta_left.page_link("pages/1_Accounts.py", label="Connect Gmail", icon="🔗", use_container_width=True)
        else:
            cta_left.page_link("pages/2_Inbox_Overview.py", label="Open inbox", icon="📨", use_container_width=True)
        cta_right.page_link("pages/9_Getting_Started.py", label="Setup guide", icon="🧭", use_container_width=True)

    with right:
        st.image(str(HERO_IMAGE), use_container_width=True)
        st.caption("Illustration: MailPilot's calm, review-first workflow.")

    st.markdown("<div class='mp-divider'></div>", unsafe_allow_html=True)

    if not account_id:
        st.markdown('<div class="mp-section-title">Start with three small steps</div>', unsafe_allow_html=True)
        st.markdown('<div class="mp-section-copy">You can explore the dashboard before connecting an account. MailPilot will not change Gmail while you set it up.</div>', unsafe_allow_html=True)
        step_cols = st.columns(3, gap="medium")
        step_items = [
            ("01", "Prepare your AI provider", "Use host Ollama, optional Docker Ollama, or any compatible model endpoint configured in .env."),
            ("02", "Connect a Gmail account", "Add Google's Desktop OAuth client and approve the account in Accounts."),
            ("03", "Fetch and review", "Choose a bounded inbox sync, then open messages and review AI suggestions."),
        ]
        for col, (number, title, body) in zip(step_cols, step_items):
            with col:
                st.markdown(
                    f'<div class="mp-step-card"><span class="mp-step-number">{number}</span>'
                    f'<h3>{title}</h3><p>{body}</p></div>',
                    unsafe_allow_html=True,
                )
        st.write("")
        st.markdown(
            '<div class="mp-privacy-strip"><b>Safe starting point:</b> Gmail access is read-only by default. MailPilot never sends messages automatically, and permanent deletion is not implemented.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(f'<div class="mp-section-title">Your workspace <span class="mp-muted">· {escape(account_email)}</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="mp-section-copy">A quick snapshot for the selected account. All counts and actions stay scoped to this inbox.</div>', unsafe_allow_html=True)

        message_repo = MessageRepository()
        analyses = AnalysisRepository().list_for_account(account_id, 500)
        pending_cleanup = CleanupRepository().list_pending(account_id)
        pending_approvals = ApprovalRepository().list_pending(account_id)
        urgent_count = sum(1 for item in analyses if item.get("priority") == "urgent")
        reply_count = sum(1 for item in analyses if item.get("requires_reply"))
        cards = st.columns(4, gap="medium")
        with cards[0]: metric_tile("Cached messages", message_repo.count_for_account(account_id), "Fetched from Gmail on request")
        with cards[1]: metric_tile("Needs a reply", reply_count, "Local-AI reviewed")
        with cards[2]: metric_tile("Urgent", urgent_count, "From analysed messages")
        with cards[3]: metric_tile("Cleanup to review", len(pending_cleanup), "No changes made yet")

        st.write("")
        health = health_check()
        model_status = "Ready" if health["available"] and health["model_installed"] else "Needs setup"
        model_tone = "green" if model_status == "Ready" else "amber"
        status_left, status_right = st.columns([1.2, .8], gap="large")
        with status_left:
            st.markdown('<div class="mp-section-title">Pick up where you left off</div>', unsafe_allow_html=True)
            actions = st.columns(4, gap="small")
            actions[0].page_link("pages/2_Inbox_Overview.py", label="Browse inbox", icon="📨", use_container_width=True)
            actions[1].page_link("pages/3_Email_Review.py", label="Review mail", icon="🧠", use_container_width=True)
            actions[2].page_link("pages/4_Cleanup_Review.py", label="Review cleanup", icon="🧹", use_container_width=True)
            actions[3].page_link("pages/5_Drafts.py", label="Draft a reply", icon="✍️", use_container_width=True)
        with status_right:
            st.markdown(
                '<div class="mp-status-card" style="padding:1rem 1.1rem">'
                '<div style="font-weight:800;color:#17223f;margin-bottom:.4rem">AI provider</div>'
                f'<div>{status_pill(model_status, model_tone)}</div>'
                f'<div style="font-size:.82rem;color:#68748d;margin-top:.55rem">{escape(provider_label())}</div>'
                f'<div style="font-size:.82rem;color:#68748d;margin-top:.35rem">{len(pending_approvals)} approvals awaiting review · write actions remain gated</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            if not health["available"]:
                st.caption("Configure AI_PROVIDER / AI_BASE_URL / AI_API_KEY / AI_MODEL in .env to enable summaries, classification, and reply suggestions. Browsing synced mail still works.")
            elif not health["model_installed"]:
                if health.get("provider") == "ollama":
                    st.caption(f"Install the model on the configured Ollama server with: `{escape(ollama_install_command())}`")
                else:
                    st.caption(f"Model '{escape(str(health.get('model')))}' was not found at the configured endpoint. Check AI_MODEL and AI_BASE_URL.")

        recent = message_repo.list_for_account(account_id, 5)
        if recent:
            st.write("")
            st.markdown('<div class="mp-section-title">Recently fetched</div>', unsafe_allow_html=True)
            for row in recent[:4]:
                subject = escape(row.get("subject") or "(no subject)")
                sender = escape(row.get("sender") or "Unknown sender")
                snippet = escape((row.get("snippet") or "").strip()[:135])
                unread = "●" if row.get("is_unread") else "○"
                st.markdown(
                    f'<div class="mp-mail-card"><div class="mp-mail-sender">{unread} &nbsp;{sender}</div>'
                    f'<div class="mp-mail-subject">{subject}</div><div class="mp-mail-snippet">{snippet}</div></div>',
                    unsafe_allow_html=True,
                )
            st.page_link("pages/2_Inbox_Overview.py", label="See all cached mail", icon="📨")

    st.write("")
    feature_cols = st.columns(3, gap="medium")
    features = [
        ("⌁", "Any AI provider", "Summaries, categories, and reply suggestions run through the model you configure in .env — local Ollama, an optional Docker service, or any compatible API."),
        ("✓", "Review before change", "Cleanup suggestions are per-message. Approval, dry-run, scope checks, and a write kill-switch protect Gmail."),
        ("✉", "Drafts stay yours", "MailPilot can prepare and save a local draft for you to edit. It never sends a reply automatically."),
    ]
    for col, (icon, title, body) in zip(feature_cols, features):
        with col:
            st.markdown(
                f'<div class="mp-feature"><div class="mp-feature-icon">{icon}</div>'
                f'<h3>{title}</h3><p>{body}</p></div>',
                unsafe_allow_html=True,
            )


# Account picker is always visible; sensitive message/draft content is cleared on account switch.
account_manager = AccountManager()
accounts = account_manager.list_accounts()
account_ids = [account.id for account in accounts]

if account_ids:
    if st.session_state.get("account_picker") not in account_ids:
        st.session_state["account_picker"] = account_ids[0]
    with st.sidebar:
        brand_left, brand_right = st.columns([.34, 1.66])
        with brand_left:
            st.image(str(APP_ICON), width=42)
        with brand_right:
            st.markdown("<div style='font-size:1.1rem;font-weight:850;letter-spacing:-.035em;color:#17223f'>MailPilot</div><div style='font-size:.72rem;color:#7a859a'>LOCAL-FIRST WORKSPACE</div>", unsafe_allow_html=True)
        st.divider()
        st.caption("ACTIVE INBOX")
        selected_id = st.selectbox(
            "Choose an account",
            options=account_ids,
            format_func=lambda account_id: next(
                (f"{account.display_name} · {account.email}" for account in accounts if account.id == account_id), account_id
            ),
            key="account_picker",
            label_visibility="collapsed",
        )
        previous_id = st.session_state.get("account_id")
        if previous_id and previous_id != selected_id:
            transient_keys = {
                "body", "subject", "sender", "body_account_id", "body_message_id",
                "draft", "draft_account_id", "draft_message_id", "inbox_selected_id",
                "inbox_open_body_account_id", "inbox_open_body_message_id", "inbox_open_body",
                "inbox_open_subject", "inbox_open_sender", "review_source_message_id", "draft_source_message_id",
            }
            account_prefixes = (
                f"compose_body_{previous_id}_", f"compose_recipient_{previous_id}_",
                f"compose_subject_{previous_id}_", f"draft_tone_{previous_id}_",
                f"saved_draft_body_{previous_id}_", f"saved_draft_recipient_{previous_id}_",
                f"saved_draft_subject_{previous_id}_", f"saved_draft_tone_{previous_id}_",
                f"summary_result_{previous_id}_", f"classify_result_{previous_id}_",
                f"review_summary_{previous_id}_", f"review_classification_{previous_id}_",
                f"thread_summary_{previous_id}_", f"approve_gmail_draft_{previous_id}_",
                f"inbox_local_search_{previous_id}", f"inbox_filter_{previous_id}",
                f"inbox_page_{previous_id}", f"draft_source_index_{previous_id}",
                f"draft_source_seed_{previous_id}", f"saved_draft_picker_{previous_id}",
                f"saved_draft_loaded_{previous_id}", f"digest_{previous_id}",
            )
            for key in list(st.session_state.keys()):
                if key in transient_keys or key.startswith(account_prefixes):
                    st.session_state.pop(key, None)
        selected_account = next(account for account in accounts if account.id == selected_id)
        st.session_state["account_id"] = selected_account.id
        st.session_state["account_email"] = selected_account.email
        account_tone = "green" if selected_account.status == "connected" else "amber"
        st.markdown(status_pill(selected_account.status.title(), account_tone), unsafe_allow_html=True)
        if selected_account.status != "connected":
            st.caption("Reconnect this account to fetch mail.")
else:
    st.session_state["account_id"] = None
    st.session_state["account_email"] = None
    with st.sidebar:
        brand_left, brand_right = st.columns([.34, 1.66])
        with brand_left:
            st.image(str(APP_ICON), width=42)
        with brand_right:
            st.markdown("<div style='font-size:1.1rem;font-weight:850;letter-spacing:-.035em;color:#17223f'>MailPilot</div><div style='font-size:.72rem;color:#7a859a'>LOCAL-FIRST WORKSPACE</div>", unsafe_allow_html=True)
        st.divider()
        st.info("Connect a Gmail account to begin.")

page_groups = {
    "Workspace": [
        st.Page(_render_home, title="Home", icon="🏠", url_path="home", default=True),
        st.Page("pages/2_Inbox_Overview.py", title="Inbox", icon="📨", url_path="inbox"),
        st.Page("pages/3_Email_Review.py", title="Review & triage", icon="🧠", url_path="review"),
        st.Page("pages/10_AI_Assistant.py", title="Ask MailPilot", icon="🤖", url_path="assistant"),
    ],
    "Manage": [
        st.Page("pages/4_Cleanup_Review.py", title="Cleanup review", icon="🧹", url_path="cleanup"),
        st.Page("pages/5_Drafts.py", title="Drafts", icon="✍️", url_path="drafts"),
        st.Page("pages/8_Automations.py", title="Automations", icon="⚡", url_path="automations"),
        st.Page("pages/6_Reports.py", title="Reports", icon="📊", url_path="reports"),
    ],
    "Setup & support": [
        st.Page("pages/1_Accounts.py", title="Accounts", icon="👤", url_path="accounts"),
        st.Page("pages/7_Settings.py", title="Settings", icon="⚙️", url_path="settings"),
        st.Page("pages/9_Getting_Started.py", title="Getting started", icon="🧭", url_path="getting-started"),
    ],
}

navigation = st.navigation(page_groups, position="sidebar")
with st.sidebar:
    st.divider()
    st.caption("Your data stays on this device. Gmail access starts read-only.")
navigation.run()
