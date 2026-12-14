"""Sync: incremental via Gmail history when a cursor exists, else bounded rescan (safe fallback). Read-only."""
from __future__ import annotations
import logging, json
from mailpilot.gmail.message_service import fetch_bounded_metadata, history_changes, get_metadata
from mailpilot.storage.repositories import MessageRepository, SyncStateRepository, ActionLogRepository
from mailpilot.storage.models import MessageMeta
from config.settings import SYNC_MAX

log = logging.getLogger(__name__)

def _upsert(account_id: str, m) -> None:
    MessageRepository().upsert(MessageMeta(account_id=account_id, gmail_message_id=m.gmail_message_id, thread_id=m.thread_id,
        sender=m.sender, recipients=m.recipients, subject=m.subject, received_at=m.received_at,
        label_ids=json.dumps(m.label_ids), size_estimate=m.size_estimate, snippet=m.snippet, is_unread=m.is_unread))

def run_bounded_sync(account_id: str, query: str = "in:inbox newer_than:30d", max_results: int = SYNC_MAX) -> dict:
    """Fetches at most max_results metadata rows. Returns {scanned, query, mode}. No writes to Gmail."""
    metas = fetch_bounded_metadata(account_id, query, max_results)
    for m in metas: _upsert(account_id, m)
    # Store latest history cursor for future incremental sync (best-effort).
    try:
        from mailpilot.gmail.account_service import get_profile
        SyncStateRepository().set_history(account_id, get_profile(account_id).get("historyId", ""))
    except Exception:
        pass
    ActionLogRepository().log(account_id, None, "sync", True, f"success: scanned {len(metas)} (query: {query})")
    log.info("Sync complete for %s: %d messages", account_id, len(metas))
    return {"scanned": len(metas), "query": query, "mode": "bounded_rescan"}

def run_incremental_sync(account_id: str, max_results: int = 100) -> dict:
    """Uses stored historyId. Falls back to bounded rescan if cursor expired/invalid (explained to user)."""
    state = SyncStateRepository().get(account_id)
    cursor = (state or {}).get("history_id")
    if not cursor:
        r = run_bounded_sync(account_id)
        r["mode"] = "bounded_rescan (no cursor yet)"
        return r
    try:
        resp = history_changes(account_id, cursor, max_results)
        # Gmail history resources expose additions under messagesAdded[].message;
        # some API response forms also include a top-level messages[] list.
        added_ids = []
        for h in resp.get("history", []):
            for entry in h.get("messagesAdded", []):
                mid = entry.get("message", {}).get("id")
                if mid: added_ids.append(mid)
            for msg in h.get("messages", []):
                mid = msg.get("id")
                if mid: added_ids.append(mid)
        added = list(dict.fromkeys(added_ids))
        for mid in added[:max_results]:
            try: _upsert(account_id, get_metadata(account_id, mid))
            except Exception: continue
        new_cursor = resp.get("historyId", cursor)
        SyncStateRepository().set_history(account_id, new_cursor)
        ActionLogRepository().log(account_id, None, "sync_incremental", True, f"success: {len(added)} changes")
        return {"scanned": len(added), "mode": "incremental", "query": "history.list"}
    except Exception as e:
        log.warning("Incremental sync failed (%s) — falling back to bounded rescan", type(e).__name__)
        r = run_bounded_sync(account_id)
        r["mode"] = f"bounded_rescan (history cursor expired: {type(e).__name__})"
        return r
