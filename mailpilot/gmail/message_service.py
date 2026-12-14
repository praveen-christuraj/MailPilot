"""Message search/read (read-only). Bounded fetches; full bodies only on demand. Retry/backoff on transient errors."""
from __future__ import annotations
from mailpilot.gmail.client import build_gmail_service, execute_with_retry
from mailpilot.gmail.models import message_to_metadata, extract_text_from_payload

def search_message_ids(account_id: str, query: str, max_results: int = 25) -> list[str]:
    svc = build_gmail_service(account_id)
    req = svc.users().messages().list(userId="me", q=query, maxResults=min(max_results, 500))
    resp = execute_with_retry(req)
    return [m["id"] for m in resp.get("messages", [])]

def get_metadata(account_id: str, message_id: str):
    svc = build_gmail_service(account_id)
    req = svc.users().messages().get(userId="me", id=message_id, format="metadata",
        metadataHeaders=["From", "To", "Subject", "Date"])
    return message_to_metadata(execute_with_retry(req))

def get_full_text(account_id: str, message_id: str) -> tuple[str, str, str]:
    """Returns (subject, sender, body_text). Body stays in memory — caller must not persist it."""
    svc = build_gmail_service(account_id)
    req = svc.users().messages().get(userId="me", id=message_id, format="full")
    msg = execute_with_retry(req)
    meta = message_to_metadata(msg)
    body = extract_text_from_payload(msg.get("payload", {}))
    return meta.subject or "", meta.sender or "", body

def get_thread_texts(account_id: str, thread_id: str, max_messages: int = 10) -> list[tuple[str, str, str]]:
    """Fetches up to max_messages full texts in a thread (for thread summarisation). In memory only."""
    svc = build_gmail_service(account_id)
    req = svc.users().threads().get(userId="me", id=thread_id, format="full")
    thread = execute_with_retry(req)
    out = []
    for msg in thread.get("messages", [])[:max_messages]:
        meta = message_to_metadata(msg)
        body = extract_text_from_payload(msg.get("payload", {}))
        out.append((meta.subject or "", meta.sender or "", body))
    return out

def fetch_bounded_metadata(account_id: str, query: str, max_results: int = 25):
    ids = search_message_ids(account_id, query, max_results)
    return [get_metadata(account_id, mid) for mid in ids]

def history_changes(account_id: str, start_history_id: str, max_results: int = 100) -> dict:
    """Incremental sync via Gmail history. Returns {messages, history_id}. Raises on expired cursor (caller falls back)."""
    svc = build_gmail_service(account_id)
    req = svc.users().history().list(userId="me", startHistoryId=start_history_id, maxResults=max_results, historyTypes=["messageAdded"])
    return execute_with_retry(req)
