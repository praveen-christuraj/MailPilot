"""Preferences, service health, safety gates, and account-scoped local data controls."""
import streamlit as st

from config.settings import ACTIONS_ENABLED, BATCH_SIZE, GMAIL_SCOPE_PHASE, MAX_ACTIONS_PER_DAY, OLLAMA_BASE_URL, OLLAMA_MODEL
from mailpilot.ai.ollama_client import health_check
from mailpilot.core.config_loader import get_setting, set_setting
from mailpilot.core.paths import data_dir, db_path
from mailpilot.storage.database import get_connection
from mailpilot.storage.repositories import LocalDraftRepository, MessageRepository
from mailpilot.ui import callout, page_header, status_pill

page_header(
    "PREFERENCES",
    "Settings & safety",
    "Review local services, account permissions, notifications, and on-device data. OAuth credentials are not stored in these preferences.",
    "⚙️",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email", "")

model_status = health_check()
health_cols = st.columns(3, gap="medium")
with health_cols[0]:
    with st.container(border=True):
        st.markdown(status_pill("Ollama online" if model_status["available"] else "Ollama offline", "green" if model_status["available"] else "amber"), unsafe_allow_html=True)
        st.caption(OLLAMA_BASE_URL)
with health_cols[1]:
    installed = model_status["available"] and model_status["model_installed"]
    with st.container(border=True):
        st.markdown(status_pill("Model ready" if installed else "Model missing", "green" if installed else "amber"), unsafe_allow_html=True)
        st.caption(OLLAMA_MODEL)
with health_cols[2]:
    with st.container(border=True):
        st.markdown(status_pill("Actions enabled" if ACTIONS_ENABLED else "Actions disabled", "amber" if ACTIONS_ENABLED else "green"), unsafe_allow_html=True)
        st.caption(f"Gmail scope: {GMAIL_SCOPE_PHASE}")

if not model_status["available"]:
    callout(f"Ollama is not reachable: {model_status['error']}. Start Ollama to use local summaries and draft suggestions.", "warm")
elif not model_status["model_installed"]:
    callout(f"Install the configured model once with: `ollama pull {OLLAMA_MODEL}`.", "warm")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Local AI and run limits</div>', unsafe_allow_html=True)
st.markdown(f"**Ollama URL:** `{OLLAMA_BASE_URL}`  ·  **Model:** `{OLLAMA_MODEL}`  ·  **Triage batch size:** {BATCH_SIZE}  ·  **Concurrency:** 1")
if model_status["models"]:
    st.caption("Models reported by Ollama: " + ", ".join(model_status["models"]))

st.markdown('<div class="mp-section-title">Gmail write safety</div>', unsafe_allow_html=True)
if GMAIL_SCOPE_PHASE == "readonly" or not ACTIONS_ENABLED:
    callout(
        f"Current configuration is safe by default: scope `{GMAIL_SCOPE_PHASE}`, global write switch `{'ON' if ACTIONS_ENABLED else 'OFF'}`. Real Gmail changes remain blocked unless both the required scope and kill-switch are explicitly enabled.",
        "aqua",
    )
else:
    callout(
        f"Write controls are configured: scope `{GMAIL_SCOPE_PHASE}`, kill-switch `ON`, maximum {MAX_ACTIONS_PER_DAY} successful writes per account per UTC day. Review approvals and the action log before making changes.",
        "warm",
    )
with st.expander("What can MailPilot change?"):
    st.markdown(
        "- Read/search and local analysis are user-started.\n"
        "- Archive/Trash require the Gmail `modify` scope, a recorded per-message approval, and the global switch. A dry-run preview is the default.\n"
        "- Saving a reply to Gmail Drafts requires the `compose` scope, a separate review, and the global switch. MailPilot does not send.\n"
        "- Permanent deletion and emptying Trash are not implemented.\n"
        "- Scope changes are made in configuration and require reconnecting the Gmail account to grant the new permission."
    )

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Notifications</div>', unsafe_allow_html=True)
enabled = st.checkbox("Enable Windows toast notifications", value=bool(get_setting("notify_enabled", False)))
if st.button("Save notification preference"):
    set_setting("notify_enabled", enabled)
    st.success("Notification preference saved on this device.")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">On-device data</div>', unsafe_allow_html=True)
st.caption(f"Data directory: `{data_dir()}` · Database: `{db_path()}`")
if account_id:
    cached_count = MessageRepository().count_for_account(account_id)
    saved_count = len(LocalDraftRepository().list_for_account(account_id, 1000))
    st.caption(f"Active account: **{account_email}** · {cached_count} cached messages · {saved_count} locally saved drafts")
    st.markdown("Full Gmail message bodies are not persisted. Local reply drafts are saved on this device and removed when the account's local data is removed.")

    clear_cache = st.checkbox("I understand this clears cached message metadata, analysis, cleanup suggestions, and approvals for this account.", key=f"confirm_clear_cache_{account_id}")
    if st.button("Clear cached mail and analysis", disabled=not clear_cache):
        connection = get_connection()
        for table in ("messages", "email_analysis", "cleanup_candidates", "approvals"):
            connection.execute(f"DELETE FROM {table} WHERE account_id=?", (account_id,))
        connection.commit()
        connection.close()
        for key in ("inbox_open_body", "body", "subject", "sender"):
            st.session_state.pop(key, None)
        st.success("Cached mail, analysis, cleanup suggestions, and approvals were cleared for the active account. Gmail was not changed.")
        st.rerun()
else:
    st.info("Select an account in the sidebar to view account-scoped data controls.")

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">Scheduling</div>', unsafe_allow_html=True)
callout("Scheduled syncs and cleanup scans are not active. MailPilot only works when it is open and you start a task; no background jobs or surprise cleanup runs are configured.", "warm")
st.page_link("pages/8_Automations.py", label="See automation availability", icon="⚡")
