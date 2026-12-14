"""Gmail message models + MIME parsing. Bodies stay in memory; only metadata is persisted."""
from __future__ import annotations
import base64
from email.utils import parsedate_to_datetime
from pydantic import BaseModel

class MessageMetadata(BaseModel):
    gmail_message_id: str
    thread_id: str | None = None
    sender: str | None = None
    recipients: str | None = None
    subject: str | None = None
    received_at: str | None = None
    label_ids: list[str] = []
    size_estimate: int = 0
    snippet: str | None = None
    is_unread: bool = False

def _decode_body(data: str) -> str:
    try:
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
    except Exception:
        return ""

def extract_text_from_payload(payload: dict, max_chars: int = 8000) -> str:
    """Extract plain-text body from Gmail payload (prefers text/plain)."""
    if not payload: return ""
    mime = payload.get("mimeType", "")
    body = payload.get("body", {})
    if mime == "text/plain" and body.get("data"):
        return _decode_body(body["data"])[:max_chars]
    for part in payload.get("parts", []):
        if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
            return _decode_body(part["body"]["data"])[:max_chars]
    for part in payload.get("parts", []):
        t = extract_text_from_payload(part, max_chars)
        if t: return t
    if mime == "text/html" and body.get("data"):
        return _decode_body(body["data"])[:max_chars]
    return ""

def parse_headers(headers: list[dict]) -> dict[str, str]:
    return {h.get("name", "").lower(): h.get("value", "") for h in headers}

def message_to_metadata(msg: dict) -> MessageMetadata:
    headers = parse_headers(msg.get("payload", {}).get("headers", []))
    date_raw = headers.get("date", "")
    try:
        received = parsedate_to_datetime(date_raw).isoformat() if date_raw else None
    except Exception:
        received = date_raw or None
    labels = msg.get("labelIds", [])
    return MessageMetadata(
        gmail_message_id=msg.get("id", ""), thread_id=msg.get("threadId"),
        sender=headers.get("from"), recipients=headers.get("to"),
        subject=headers.get("subject"), received_at=received,
        label_ids=labels, size_estimate=int(msg.get("sizeEstimate") or 0),
        snippet=msg.get("snippet"), is_unread="UNREAD" in labels)
