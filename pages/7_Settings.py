"""Preferences, service health, safety gates, and account-scoped local data controls."""
from urllib.parse import urlsplit

import streamlit as st

from config.settings import ACTIONS_ENABLED, GMAIL_SCOPE_PHASE, MAX_ACTIONS_PER_DAY, provider_summary
from mailpilot.ai.llm import health_check, ollama_install_command, test_connection
from mailpilot.core.config_loader import get_setting, set_setting
from mailpilot.gmail.auth import is_docker
from mailpilot.core.paths import data_dir, db_path
from mailpilot.storage.database import get_connection
from mailpilot.storage.repositories import LocalDraftRepository, MessageRepository
from mailpilot.ui import callout, escape, page_header, status_pill

page_header(
    "PREFERENCES",
    "Settings & safety",
    "Review local services, account permissions, notifications, and on-device data. OAuth credentials are not stored in these preferences.",
    "⚙️",
)

account_id = st.session_state.get("account_id")
account_email = st.session_state.get("account_email", "")

model_status = health_check()
provider = provider_summary()
health_cols = st.columns(3, gap="medium")
with health_cols[0]:
    with st.container(border=True):
        st.markdown(status_pill(f"{provider['provider']} reachable" if model_status["available"] else f"{provider['provider']} unreachable", "green" if model_status["available"] else "amber"), unsafe_allow_html=True)
        st.caption(provider["base_url"] or "default endpoint")
with health_cols[1]:
    installed = model_status["available"] and model_status["model_installed"]
    with st.container(border=True):
        st.markdown(status_pill("Model available" if installed else "Model unavailable", "green" if installed else "amber"), unsafe_allow_html=True)
        st.caption(provider["model"] or "AI_MODEL not set")
with health_cols[2]:
    with st.container(border=True):
        st.markdown(status_pill("Actions enabled" if ACTIONS_ENABLED else "Actions disabled", "amber" if ACTIONS_ENABLED else "green"), unsafe_allow_html=True)
        st.caption(f"Gmail scope: {GMAIL_SCOPE_PHASE}")

if not model_status["available"]:
    callout(
        f"The AI provider is not reachable: {model_status['error']}. "
        "Check AI_PROVIDER, AI_BASE_URL, AI_API_KEY, and AI_MODEL in your .env file.",
        "warm",
    )
    try:
        base_host = urlsplit(provider["base_url"]).hostname
    except ValueError:
        base_host = ""
    if is_docker() and base_host == "host.docker.internal":
        st.caption(
            "MailPilot is using the host-machine route from Docker. Confirm the AI service is running "
            "and accepts connections from Docker. If host Ollama is bound only to loopback, configure "
            "a reachable bind address and restrict access with your firewall."
        )
elif not model_status["model_installed"]:
    if provider["provider"] == "ollama":
        callout(
            f"The model is not installed on the configured Ollama server. Run: `{ollama_install_command()}`.",
            "warm",
        )
    else:
        callout(
            f"Model `{provider['model']}` was not found at the configured endpoint. "
            "Verify AI_MODEL and that the API key can access it.",
            "warm",
        )

st.markdown('<div class="mp-divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="mp-section-title">AI provider and run limits</div>', unsafe_allow_html=True)
st.markdown(
    f"**Provider:** `{provider['provider']}`  ·  **Model:** `{provider['model'] or 'not set'}`  ·  "
    f"**Base URL:** `{provider['base_url'] or 'provider default'}`  ·  **API key:** "
    f"{escape(provider['api_key_masked']) if provider['api_key_configured'] else 'not configured'}  ·  "
    f"**Timeout:** {provider['timeout_seconds']}s  ·  **JSON mode:** {'on' if provider['json_mode'] else 'off'}"
)
st.caption(
    "Configured in .env. Use AI_BASE_URL to choose the model server: host Ollama, the optional Docker Ollama service, "
    "or any supported API endpoint. Docker runs can connect to host Ollama with host.docker.internal; "
    "the bundled model service is opt-in. See docs/AI_PROVIDERS.md for examples. API keys are masked and never logged."
)
test_col = st.columns([1, 2.2])[0]
if test_col.button("Test AI connection", use_container_width=True):
    with st.spinner("Sending a tiny test completion…"):
        probe = test_connection()
    if probe["ok"]:
        st.success(
            f"Connected to {probe['provider']} · {probe['model']} in {probe['latency_ms']} ms."
        )
    else:
        st.error(f"Connection failed: {probe['error']}")
if model_status["models"]:
    st.caption("Models reported by the endpoint: " + ", ".join(model_status["models"][:12]))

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
