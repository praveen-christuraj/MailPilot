"""Write operations (Phase 4). Every method requires a valid approval + kill-switch check at workflow layer.
This module never decides approval — it only executes what the approval workflow authorised."""
from __future__ import annotations
from mailpilot.gmail.client import build_gmail_service, execute_with_retry

def trash_message(account_id: str, message_id: str) -> dict:
    svc = build_gmail_service(account_id)
    return svc.users().messages().trash(userId="me", id=message_id).execute()

def archive_message(account_id: str, message_id: str) -> dict:
    """Archive = remove INBOX label (reversible, not deletion)."""
    svc = build_gmail_service(account_id)
    return svc.users().messages().modify(userId="me", id=message_id, body={"removeLabelIds": ["INBOX"]}).execute()

def add_label(account_id: str, message_id: str, label_id: str) -> dict:
    svc = build_gmail_service(account_id)
    return execute_with_retry(svc.users().messages().modify(userId="me", id=message_id, body={"addLabelIds": [label_id]}))

def create_draft(account_id: str, raw_rfc822: str) -> dict:
    import base64
    svc = build_gmail_service(account_id)
    encoded = base64.urlsafe_b64encode(raw_rfc822.encode("utf-8")).decode()
    return svc.users().drafts().create(userId="me", body={"message": {"raw": encoded}}).execute()

# NOTE: messages.delete (permanent delete) is intentionally NOT implemented anywhere in this codebase.
