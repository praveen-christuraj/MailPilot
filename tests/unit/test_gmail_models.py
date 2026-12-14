"""MIME/header parsing + query construction tests (mocked, no network)."""
from mailpilot.gmail.models import message_to_metadata, extract_text_from_payload

SAMPLE = {"id": "abc123", "threadId": "t1", "sizeEstimate": 2048, "snippet": "hi",
          "labelIds": ["INBOX", "UNREAD"],
          "payload": {"headers": [{"name": "From", "value": "a@x.com"}, {"name": "To", "value": "me@gmail.com"},
                                  {"name": "Subject", "value": "Hello"}, {"name": "Date", "value": "Mon, 01 Jan 2024 10:00:00 +0000"}],
                      "mimeType": "text/plain", "body": {"data": "SGVsbG8gYm9keQ"}}}

def test_metadata_parse():
    m = message_to_metadata(SAMPLE)
    assert m.gmail_message_id == "abc123" and m.subject == "Hello" and m.is_unread is True

def test_body_extract():
    assert "Hello body" in extract_text_from_payload(SAMPLE["payload"])
