"""Account verification: profile + labels (read-only), with transient API retry."""
from __future__ import annotations
from mailpilot.gmail.client import build_gmail_service, execute_with_retry

def get_profile(account_id: str) -> dict:
    svc = build_gmail_service(account_id)
    return execute_with_retry(svc.users().getProfile(userId="me"))

def list_labels(account_id: str) -> list[dict]:
    svc = build_gmail_service(account_id)
    return execute_with_retry(svc.users().labels().list(userId="me")).get("labels", [])

def test_account(account_id: str) -> dict:
    """Returns authenticated profile and labels; identity always comes from Google."""
    profile = get_profile(account_id)
    labels = list_labels(account_id)
    return {"email": profile.get("emailAddress"), "messages_total": profile.get("messagesTotal"),
            "threads_total": profile.get("threadsTotal"), "labels_count": len(labels),
            "labels": [{"id": item.get("id"), "name": item.get("name"), "type": item.get("type")} for item in labels],
            "history_id": profile.get("historyId")}
