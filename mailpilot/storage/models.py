"""Dataclasses mirroring DB rows (no tokens, no bodies)."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

@dataclass
class Account:
    id: str; email: str; display_name: str; status: str = "disconnected"
    created_at: Optional[str] = None; last_sync_at: Optional[str] = None; last_error: Optional[str] = None

@dataclass
class MessageMeta:
    account_id: str; gmail_message_id: str; thread_id: Optional[str] = None
    sender: Optional[str] = None; recipients: Optional[str] = None; subject: Optional[str] = None
    received_at: Optional[str] = None; label_ids: Optional[str] = None
    size_estimate: Optional[int] = None; snippet: Optional[str] = None; is_unread: bool = False

@dataclass
class Analysis:
    account_id: str; gmail_message_id: str; category: str; priority: str
    summary: Optional[str] = None; requires_reply: bool = False
    confidence: float = 0.0; model_name: str = ""; analysed_at: Optional[str] = None
