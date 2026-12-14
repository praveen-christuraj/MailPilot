"""MailPilot agent — request interpretation and capability orchestration."""
from .assistant import handle_request
from .intents import INTENTS, catalog_text
from .planner import interpret_request
from .runner import execute_plan

__all__ = [
    "INTENTS",
    "catalog_text",
    "execute_plan",
    "handle_request",
    "interpret_request",
]
