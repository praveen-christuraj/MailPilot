"""Account isolation integration test (uses temp DB via MAILPILOT_DATA_DIR). Mocked Gmail — no real calls."""
import os
def test_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("MAILPILOT_DATA_DIR", str(tmp_path))
    from mailpilot.storage.database import init_db
    from mailpilot.storage.repositories import AccountRepository, MessageRepository
    from mailpilot.storage.models import MessageMeta
    init_db()
    repo = AccountRepository()
    a = repo.create("a@gmail.com", "A"); b = repo.create("b@gmail.com", "B")
    mr = MessageRepository()
    mr.upsert(MessageMeta(account_id=a.id, gmail_message_id="m1", subject="A mail"))
    mr.upsert(MessageMeta(account_id=b.id, gmail_message_id="m2", subject="B mail"))
    assert mr.count_for_account(a.id) == 1 and mr.count_for_account(b.id) == 1
    assert mr.list_for_account(a.id)[0]["gmail_message_id"] == "m1"
