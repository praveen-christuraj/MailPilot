"""Windows toast notifications — only for user-configured priorities. Silent no-op if disabled."""
from __future__ import annotations
import logging
log = logging.getLogger(__name__)

def notify(title: str, message: str, enabled: bool = False, priority: str = "normal", allowed_priorities: list[str] | None = None) -> bool:
    if not enabled: return False
    if allowed_priorities is not None and priority not in allowed_priorities: return False
    try:
        from plyer import notification
        notification.notify(title=title, message=message, app_name="MailPilot Local", timeout=10)
        return True
    except Exception as e:
        log.info("Notification fallback (plyer unavailable): %s — %s", title, message[:80])
        return False
