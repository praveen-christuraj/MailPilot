"""Settings — model, batch size, notifications, data retention, clear cache."""
import streamlit as st
from mailpilot.ai.ollama_client import health_check
from mailpilot.core.config_loader import get_setting, set_setting
from mailpilot.core.paths import data_dir, db_path
from mailpilot.storage.database import get_connection
from config.settings import OLLAMA_MODEL, OLLAMA_BASE_URL, BATCH_SIZE

st.title("Settings")
st.caption("Non-secret preferences only. OAuth tokens are never stored here.")

h = health_check()
st.subheader("Local model (Ollama)")
st.write(f"Base URL: `{OLLAMA_BASE_URL}` · Model: `{OLLAMA_MODEL}`")
st.write("Status: " + ("✅ Running" if h["available"] else f"❌ {h['error']}"))
st.write(f"Installed models: {h['models']}")
if not h["model_installed"]:
    st.code(f"ollama pull {OLLAMA_MODEL}")

st.subheader("Batch & safety")
st.write(f"Triage batch size: {BATCH_SIZE} (conservative for 8 GB laptop) · Concurrency: 1")
st.write("Actions kill-switch: OFF by default. Enable only after approval workflow is tested (edit config/defaults.yaml `actions.enabled`). Real writes are capped at 10 per account per UTC day by default.")
st.write("Permanent deletion: **never implemented**. Trash + manual empty in Gmail only.")

st.subheader("Notifications")
enabled = st.checkbox("Enable Windows toast notifications", value=bool(get_setting("notify_enabled", False)))
if st.button("Save notification setting"):
    set_setting("notify_enabled", enabled); st.success("Saved.")

st.subheader("Data & retention")
st.write(f"Data dir: `{data_dir()}` · DB: `{db_path()}`")
st.caption("Bodies are not persisted. Clearing cache removes cached metadata/analysis for the active account.")
if st.button("🗑️ Clear cached messages + analysis for active account"):
    aid = st.session_state.get("account_id")
    if not aid: st.warning("Select an account first.")
    else:
        conn = get_connection()
        conn.execute("DELETE FROM messages WHERE account_id=?", (aid,))
        conn.execute("DELETE FROM email_analysis WHERE account_id=?", (aid,))
        conn.execute("DELETE FROM cleanup_candidates WHERE account_id=?", (aid,))
        conn.commit(); conn.close()
        st.success("Cache cleared for this account.")
