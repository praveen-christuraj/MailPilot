"""Deterministic cleanup exclusion rules — important mail is never a candidate."""
from __future__ import annotations

EXCLUSION_KEYWORDS = [
    "receipt", "invoice", "bill", "payment confirmation", "bank statement",
    "travel", "flight", "hotel", "booking confirmation", "ticket",
    "security alert", "password", "verification code", "two-factor",
    "legal", "court", "tax", "contract", "official notice",
    "passport", "visa", "insurance",
]
EXCLUSION_SENDERS_HINT = ["bank", "irs", "gov.", "court", "airline", "booking"]

def is_excluded(subject: str = "", sender: str = "", snippet: str = "", has_action_items: bool = False) -> tuple[bool, str]:
    """Returns (excluded, reason). Excluded mail must never become a cleanup candidate."""
    if has_action_items:
        return True, "Has unresolved action items"
    text = f"{subject} {sender} {snippet}".lower()
    for kw in EXCLUSION_KEYWORDS:
        if kw in text:
            return True, f"Matches exclusion keyword: {kw}"
    return False, ""

def group_candidates(candidates: list[dict]) -> dict[str, list[dict]]:
    """Group by sender for review display."""
    groups: dict[str, list[dict]] = {}
    for c in candidates:
        key = c.get("sender") or "Unknown sender"
        groups.setdefault(key, []).append(c)
    return groups

def estimate_recoverable(candidates: list[dict]) -> int:
    """Sum of sizeEstimate — an ESTIMATE only, not exact storage accounting."""
    return sum(int(c.get("estimated_size") or 0) for c in candidates)
