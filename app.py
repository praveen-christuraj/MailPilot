"""MailPilot Local — Home / Overview. Local-only dashboard (127.0.0.1)."""
import streamlit as st
from mailpilot.core.config_loader import setup_logging
from mailpilot.storage.database import init_db
from mailpilot.core.account_manager import AccountManager
from mailpilot.storage.repositories import MessageRepository, AnalysisRepository, CleanupRepository, ApprovalRepository
from mailpilot.ai.ollama_client import health_check
from config.settings import OLLAMA_MODEL

setup_logging()
init_db()

st.set_page_config(page_title="MailPilot Local", page_icon="✉️", layout="wide")
st.title("✉️ MailPilot Local")
st.caption("Local-only Gmail assistant · Dashboard binds to 127.0.0.1 · AI runs on your laptop via Ollama · No cloud AI fallback")

# --- Account selector (sidebar, always visible) ---
mgr = AccountManager()
accounts = mgr.list_accounts()
with st.sidebar:
    st.subheader("Active account")
    if not accounts:
        st.warning("No Gmail accounts connected yet. Go to **Accounts** to connect one.")
        st.session_state["account_id"] = None
    else:
        labels = [f"{a.display_name} ({a.email})" for a in accounts]
        idx = st.selectbox("Select account", range(len(accounts)), format_func=lambda i: labels[i])
        selected_account_id = accounts[idx].id
        previous_account_id = st.session_state.get("account_id")
        if previous_account_id and previous_account_id != selected_account_id:
            # Clear transient message content/drafts so account switches cannot reveal prior-account data.
            for key in ("body", "subject", "sender", "body_account_id", "body_message_id", "draft", "draft_account_id", "draft_message_id"):
                st.session_state.pop(key, None)
        st.session_state["account_id"] = selected_account_id
        st.session_state["account_email"] = accounts[idx].email
        st.caption(f"Status: {accounts[idx].status}")

# --- Ollama status ---
h = health_check()
col1, col2, col3, col4 = st.columns(4)
col1.metric("Ollama", "✅ Running" if h["available"] else "❌ Not running")
col2.metric("Model", OLLAMA_MODEL, "✅ installed" if h["model_installed"] else "❌ missing — ollama pull " + OLLAMA_MODEL)
col3.metric("Gmail scope", "Read-only (Phase 1)" if __import__("config.settings", fromlist=["GMAIL_SCOPE_PHASE"]).GMAIL_SCOPE_PHASE == "readonly" else __import__("config.settings", fromlist=["GMAIL_SCOPE_PHASE"]).GMAIL_SCOPE_PHASE)
col4.metric("Actions kill-switch", "OFF (safe)" if not __import__("config.settings", fromlist=["ACTIONS_ENABLED"]).ACTIONS_ENABLED else "ON")

if not h["available"]:
    st.error(f"Ollama not reachable: {h['error']}. Start Ollama, then refresh. Gmail still works; AI features will show needs_review.")
elif not h["model_installed"]:
    st.warning(f"Model {OLLAMA_MODEL} not installed. Run `ollama pull {OLLAMA_MODEL}` in a terminal.")

# --- Per-account overview ---
aid = st.session_state.get("account_id")
if aid:
    st.subheader(f"Overview — {st.session_state.get('account_email')}")
    msg_repo = MessageRepository(); ana_repo = AnalysisRepository(); clean_repo = CleanupRepository(); appr_repo = ApprovalRepository()
    total = msg_repo.count_for_account(aid)
    analyses = ana_repo.list_for_account(aid, 500)
    pending_clean = len(clean_repo.list_pending(aid))
    pending_appr = len(appr_repo.list_pending(aid))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Cached messages", total)
    c2.metric("Analysed", len(analyses))
    c3.metric("Cleanup candidates pending", pending_clean)
    c4.metric("Approvals pending", pending_appr)
    urgent = sum(1 for a in analyses if a["priority"] == "urgent")
    needs_reply = sum(1 for a in analyses if a["requires_reply"])
    st.info(f"Urgent: {urgent} · Needs reply: {needs_reply} · All actions run on account **{st.session_state.get('account_email')}** only.")
    st.markdown("Use the left navigation: **Accounts → Inbox Overview → Email Review → Cleanup Review → Drafts → Reports → Settings**.")
else:
    st.info("Connect a Gmail account to begin. Phase 1 is read-only: no email will be modified, archived, trashed, or sent.")
