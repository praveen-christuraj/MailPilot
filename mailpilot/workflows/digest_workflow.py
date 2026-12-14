"""Daily digest (on demand, read-only): urgent/high + needs-reply + pending cleanup counts."""
from __future__ import annotations
from mailpilot.storage.repositories import AnalysisRepository, CleanupRepository, MessageRepository

def generate_digest(account_id: str, account_email: str) -> dict:
    analyses = AnalysisRepository().list_for_account(account_id, 200)
    urgent = [a for a in analyses if a["priority"] == "urgent"]
    high = [a for a in analyses if a["priority"] == "high"]
    needs_reply = [a for a in analyses if a["requires_reply"]]
    pending_cleanup = CleanupRepository().list_pending(account_id)
    total_cached = MessageRepository().count_for_account(account_id)
    lines = [
        f"MailPilot digest for {account_email}",
        f"Cached messages: {total_cached} · Analysed: {len(analyses)}",
        f"Urgent: {len(urgent)} · High: {len(high)} · Needs reply: {len(needs_reply)}",
        f"Cleanup candidates pending: {len(pending_cleanup)} (sizes are estimates only)",
    ]
    for a in urgent[:5]:
        lines.append(f"- URGENT {a['gmail_message_id']}: {a['category']} (conf {a['confidence']:.2f})")
    for a in needs_reply[:5]:
        lines.append(f"- REPLY {a['gmail_message_id']}: {a['category']}")
    return {"text": "\n".join(lines), "urgent": len(urgent), "high": len(high),
            "needs_reply": len(needs_reply), "cleanup_pending": len(pending_cleanup)}
