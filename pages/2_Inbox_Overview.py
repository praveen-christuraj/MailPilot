"""Inbox Overview — bounded sync + paginated message list."""
import streamlit as st
from mailpilot.workflows.sync_workflow import run_bounded_sync, run_incremental_sync
from mailpilot.storage.repositories import MessageRepository, AnalysisRepository
from mailpilot.reporting.reports import record_run
from config.settings import SYNC_MAX

st.title("Inbox Overview")
aid = st.session_state.get("account_id")
if not aid:
    st.warning("Select an account in the sidebar first."); st.stop()
st.caption(f"Active account: **{st.session_state.get('account_email')}** — all queries run on this account only.")

query = st.text_input("Gmail search query", value="in:inbox newer_than:30d")
max_n = st.slider("Max messages (bounded)", 5, 50, SYNC_MAX)
if st.button("🔄 Fetch recent messages (read-only)"):
    try:
        with st.spinner("Fetching metadata from Gmail…"):
            r = run_bounded_sync(aid, query, max_n)
        record_run(aid, "sync", scanned=r["scanned"], notes=f"query: {query}")
        st.success(f"Scanned {r['scanned']} messages (query: `{query}`). No Gmail writes occurred.")
        st.rerun()
    except Exception as e:
        st.error(f"Sync failed: {e}")

repo = MessageRepository()
total = repo.count_for_account(aid)
st.write(f"Cached messages for this account: **{total}**")
page_size = 25
page = st.number_input("Page", 1, max(1, (total + page_size - 1) // page_size))
rows = repo.list_for_account(aid, page_size, (page - 1) * page_size)
analysis_by_id = {a["gmail_message_id"]: a for a in AnalysisRepository().list_for_account(aid, 500)}
for r in rows:
    unread = "🔵 " if r["is_unread"] else "⚪ "
    a = analysis_by_id.get(r["gmail_message_id"], {})
    intelligence = f" · {a.get('category') or 'unclassified'} / {a.get('priority') or '—'}"
    st.markdown(f"{unread} **{r['subject'] or '(no subject)'}** — {r['sender'] or ''} · {r['received_at'] or ''} · ~{r['size_estimate'] or 0} bytes (estimate){intelligence}")
    if a.get("summary"): st.caption(f"Summary: {a['summary'][:180]}")
    st.caption(f"ID: `{r['gmail_message_id']}` · Snippet: {(r['snippet'] or '')[:160]}")
