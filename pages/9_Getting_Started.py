"""In-app setup manual with readiness checks, install variants, and illustrated workflow examples."""
import streamlit as st

from mailpilot.ai.llm import current_model_name, health_check, ollama_install_command, provider_label
from mailpilot.core.account_manager import AccountManager
from mailpilot.core.paths import oauth_client_path
from mailpilot.gmail.auth import is_docker
from mailpilot.ui import (
    HERO_IMAGE,
    WORKFLOW_IMAGE,
    callout,
    escape,
    page_header,
    status_pill,
)

page_header(
    "HELP & SETUP",
    "Getting started with MailPilot",
    "A practical, step-by-step manual built into the app. Check readiness, connect Gmail, fetch your first messages, and learn what is safe to automate.",
    "🧭",
)

mode = "Docker Compose" if is_docker() else "Native install"
health = health_check()
client_path = oauth_client_path()
accounts = AccountManager().list_accounts()
connected_count = sum(1 for account in accounts if account.status == "connected")
model_ready = health["available"] and health["model_installed"]

status_cols = st.columns(4, gap="medium")
with status_cols[0]:
    with st.container(border=True):
        st.markdown(status_pill(mode, "blue"), unsafe_allow_html=True)
        st.caption("Install mode")
with status_cols[1]:
    with st.container(border=True):
        st.markdown(status_pill("AI provider ready" if health["available"] else "AI provider unreachable", "green" if health["available"] else "amber"), unsafe_allow_html=True)
        st.caption(str(health.get("provider") or "provider"))
with status_cols[2]:
    with st.container(border=True):
        st.markdown(status_pill("Model available" if model_ready else "Model unavailable", "green" if model_ready else "amber"), unsafe_allow_html=True)
        st.caption(current_model_name())
with status_cols[3]:
    with st.container(border=True):
        st.markdown(status_pill(f"{connected_count} connected", "green" if connected_count else "amber"), unsafe_allow_html=True)
        st.caption("Gmail accounts")

st.write("")
with st.expander("1 · Install and start MailPilot", expanded=not connected_count):
    st.markdown("### Choose the way you run it")
    install_mode = st.radio(
        "How do you want to run MailPilot?",
        ["Native Windows", "Docker Compose", "AI API / custom URL"],
        index=1 if is_docker() else 0,
        horizontal=True,
        label_visibility="collapsed",
    )
    if install_mode == "Native Windows":
        st.markdown("**You need:** Windows and Python 3.11 x64. Use a native Ollama server or configure any compatible API in `.env`.")
        st.code("ollama pull qwen3:0.6b\n.\\Start-MailPilot.ps1", language="powershell")
        st.caption("The start script creates a local virtual environment and opens MailPilot at http://127.0.0.1:8501. You can also double-click Start-MailPilot.bat. The model pull is optional if your selected provider is already ready.")
    elif install_mode == "AI API / custom URL":
        st.markdown(
            "**You need:** a model endpoint and (if required) its API key. Copy `.env.example` to `.env`, then set:\n\n"
            "```\nAI_PROVIDER=openai_compatible\nAI_BASE_URL=https://api.example.com/v1\nAI_API_KEY=your-key\nAI_MODEL=your-model-id\n```\n\n"
            "This works for OpenAI-compatible hosted or local servers. Anthropic, Gemini, and Azure have dedicated provider settings. "
            "See docs/AI_PROVIDERS.md for endpoint examples."
        )
        st.caption("When you use a hosted provider, the email text you ask about is sent to that provider. A local Ollama or local compatible server keeps inference on your device.")
    else:
        st.markdown("**You need:** Docker Desktop installed and running. Choose the model source in `.env`:")
        st.markdown("**Use Ollama already running on this PC (no Docker model download):**")
        st.code("AI_PROVIDER=ollama\nAI_BASE_URL=http://host.docker.internal:11434\nAI_MODEL=qwen3:0.6b\nAI_API_KEY=", language="bash")
        st.code("New-Item -ItemType Directory -Force .\\secrets | Out-Null\ndocker compose up -d --build", language="powershell")
        st.markdown("**Or opt into Ollama inside Docker:** set `AI_BASE_URL=http://ollama:11434`, then run:")
        st.code("docker compose --profile bundled-ai up -d --build\ndocker compose --profile bundled-ai exec ollama ollama pull qwen3:0.6b", language="powershell")
        st.caption("Open http://127.0.0.1:8501. Only the dashboard is published. The bundled Ollama profile is opt-in and never downloads a model automatically.")
    if not health["available"]:
        callout("The AI provider is not responding yet. Check AI_PROVIDER / AI_BASE_URL / AI_API_KEY / AI_MODEL in .env, then refresh. Gmail browsing still works without AI.", "warm")
        if is_docker():
            st.caption("Inside Docker, localhost refers to the MailPilot container. Host services are reached through host.docker.internal; confirm the model server is running and reachable from Docker.")
    elif not health["model_installed"]:
        if health.get("provider") == "ollama":
            callout(f"Ollama is reachable, but the model is missing. Run `{ollama_install_command()}` on the configured Ollama server.", "warm")
        else:
            callout(f"Model `{current_model_name()}` was not found at the configured endpoint. Verify AI_MODEL and API-key access.", "warm")
    else:
        callout(f"AI is ready. MailPilot is using `{provider_label()}`.", "aqua")

with st.expander("2 · Prepare Gmail OAuth access", expanded=not client_path.exists()):
    st.markdown("### Create a Google OAuth Desktop app client")
    st.markdown(
        "1. In Google Cloud Console, choose or create a project and enable the **Gmail API**.\n"
        "2. Configure the OAuth consent screen. If the app is in testing mode, add the Gmail address you will connect as a test user.\n"
        "3. Create an OAuth client ID with application type **Desktop app** and download its JSON file.\n"
        "4. Rename the downloaded file to `google_oauth_client.json` and place it at the path shown below.\n"
        "5. If using Docker, restart the `mailpilot` container after adding the file so the read-only mount is visible."
    )
    if is_docker():
        st.code(f"Project folder on your computer: secrets/google_oauth_client.json\nContainer mount path: {client_path}", language=None)
    else:
        st.code(str(client_path), language=None)
    if client_path.exists():
        st.markdown(status_pill("OAuth client found", "green"), unsafe_allow_html=True)
    else:
        st.markdown(status_pill("OAuth client not found", "amber"), unsafe_allow_html=True)
    st.page_link("https://console.cloud.google.com/apis/library/gmail.googleapis.com", label="Open the Gmail API in Google Cloud", icon="🔧")
    st.page_link("https://console.cloud.google.com/auth/clients", label="Open Google OAuth clients", icon="🔑")
    st.page_link("pages/1_Accounts.py", label="Open Accounts to connect Gmail", icon="👤")
    st.page_link("https://github.com/praveen-christuraj/MailPilot/blob/main/docs/OAUTH_SETUP.md", label="Open the detailed OAuth guide", icon="📖")
    if is_docker():
        st.caption("Docker uses a manual browser flow: open the sign-in URL, allow access, copy the full redirect URL even if the redirect page itself cannot load, and paste it back in Accounts.")
    else:
        st.caption("Native mode opens a browser sign-in window. Google returns to the local app after approval.")

with st.expander("3 · Connect an account and choose the active inbox", expanded=bool(client_path.exists() and not connected_count)):
    st.markdown(
        "1. Go to **Accounts** and set a short display name, such as Work or Personal.\n"
        "2. Select **Connect Gmail with Google** (native) or follow the numbered link-and-paste steps (Docker).\n"
        "3. Return here and confirm the account status shows Connected. Use the account picker in the left sidebar to switch inboxes."
    )
    st.page_link("pages/1_Accounts.py", label="Go to Accounts", icon="👤")
    if accounts:
        for account in accounts:
            tone = "green" if account.status == "connected" else "amber"
            st.markdown(f"{status_pill(account.status.title(), tone)} &nbsp; **{escape(account.display_name)}** · {escape(account.email)}", unsafe_allow_html=True)

with st.expander("4 · Fetch and read your first messages", expanded=bool(connected_count)):
    st.markdown(
        "1. Open **Inbox**. Enter a Gmail query such as `in:inbox newer_than:30d` and choose a message limit.\n"
        "2. Select **Fetch from Gmail**. This reads a bounded batch of metadata; it does not change Gmail.\n"
        "3. Use the local search and filters to find unread mail, urgent items, or messages marked as needing a reply.\n"
        "4. Select a message, then click **Open full message**. The body is loaded into session memory only; it is not saved in the MailPilot database."
    )
    st.page_link("pages/2_Inbox_Overview.py", label="Open Inbox", icon="📨")

with st.expander("5 · Review, draft, and clean up safely"):
    st.markdown(
        "- **Review & triage:** run a small local-AI batch, or open one message to summarize, classify, and summarize its thread.\n"
        "- **Drafts:** generate or write a reply, edit it, and save it locally. Gmail Drafts are a separate scope-gated operation. Sending is not implemented.\n"
        "- **Cleanup review:** scan for suggestions, review the reason and sender, approve one item, preview a dry run, and only then consider a real action if you explicitly configured write access.\n"
        "- **Reports:** inspect run history, action logs, and export a compact summary."
    )
    link_cols = st.columns(4)
    link_cols[0].page_link("pages/3_Email_Review.py", label="Review & triage", icon="🧠", use_container_width=True)
    link_cols[1].page_link("pages/5_Drafts.py", label="Reply drafts", icon="✍️", use_container_width=True)
    link_cols[2].page_link("pages/4_Cleanup_Review.py", label="Cleanup review", icon="🧹", use_container_width=True)
    link_cols[3].page_link("pages/8_Automations.py", label="Automation status", icon="⚡", use_container_width=True)

with st.expander("Illustrated example · the everyday MailPilot flow", expanded=True):
    st.image(str(WORKFLOW_IMAGE), use_container_width=True)
    st.caption("Example: fetch a small inbox batch → understand messages with local AI → review a recommendation yourself.")
    example_left, example_right = st.columns([1.1, .9], gap="large")
    with example_left:
        st.markdown("**Inbox example**")
        st.image(str(HERO_IMAGE), use_container_width=True)
        st.caption("Illustration (not a live screenshot) of a two-pane reading layout, with message content kept opaque and easy to scan.")
    with example_right:
        st.markdown("**What happens behind the scenes**")
        st.markdown(
            "- Gmail search reads metadata only until you open a message.\n"
            "- The local model returns suggestions; Python policy and your approval control any supported write.\n"
            "- Your generated local reply draft stays editable and is never sent by MailPilot."
        )
        callout("Content stays high-contrast. Frosted/liquid-glass styling is reserved for controls and navigation, not email text or content cards.", "aqua")

with st.expander("Safety, scheduling, and troubleshooting"):
    st.markdown(
        "**Safe defaults**\n"
        "- Gmail starts in read-only mode. Trash/archive/draft writes require explicit configuration and approval.\n"
        "- There is no background scheduler in this release. Cleanup scans run only when you start them.\n"
        "- Automatic replies and sending are not implemented. Permanent deletion and empty-Trash actions are not implemented.\n"
        "- Original message bodies are not persisted; locally saved reply drafts are kept in the local MailPilot database.\n\n"
        "**If something is not ready**\n"
        "- AI provider unreachable: check AI_PROVIDER / AI_BASE_URL / AI_API_KEY / AI_MODEL in .env, then refresh.\n"
        "- Model missing: for Ollama run `" + ollama_install_command() + "` on the configured server; for API providers verify AI_MODEL.\n"
        "- Gmail sign-in fails: verify the OAuth Desktop JSON path, Gmail API enablement, consent-screen test-user list, and the mode-specific redirect instructions in the OAuth guide."
    )
    st.page_link("pages/7_Settings.py", label="Open Settings", icon="⚙️")
