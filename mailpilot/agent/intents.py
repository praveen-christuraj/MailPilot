"""Capability catalog for the MailPilot agent.

Every capability is a deterministic Python function. The model only chooses
which capability fits the user's request — it never calls Gmail directly.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class IntentSpec:
    name: str
    description: str
    parameters: dict[str, str] = field(default_factory=dict)
    read_only: bool = True
    handler: str = ""

    def catalog_line(self) -> str:
        if self.parameters:
            params = ", ".join(f"{key} ({kind})" for key, kind in self.parameters.items())
            return f"- {self.name}: {self.description} Parameters: {params}."
        return f"- {self.name}: {self.description}"


INTENTS: dict[str, IntentSpec] = {
    spec.name: spec
    for spec in [
        IntentSpec(
            "help",
            "Answer a question about how MailPilot works or email workflow best practice.",
            {"question": "string"},
        ),
        IntentSpec(
            "sync_inbox",
            "Fetch a small bounded batch of recent Gmail metadata (read-only; no mailbox changes).",
            {"query": "string, optional Gmail search", "limit": "integer, optional 5-50"},
        ),
        IntentSpec(
            "find_messages",
            "Find messages already cached on this device, or optionally search Gmail with a query.",
            {"query": "string", "source": "cache or gmail", "max_results": "integer, optional"},
        ),
        IntentSpec(
            "digest",
            "Produce a digest of urgent mail, messages needing a reply, and pending cleanup.",
        ),
        IntentSpec(
            "summarize_message",
            "Summarise one message with the configured AI model.",
            {"message_ref": "string, optional subject/sender/ID"},
        ),
        IntentSpec(
            "classify_message",
            "Classify one message into category and priority with confidence and evidence.",
            {"message_ref": "string, optional subject/sender/ID"},
        ),
        IntentSpec(
            "summarize_thread",
            "Summarise the whole email thread a message belongs to.",
            {"message_ref": "string, optional subject/sender/ID"},
        ),
        IntentSpec(
            "extract_action_items",
            "Extract commitments, to-dos, deadlines, and owners from one message.",
            {"message_ref": "string, optional subject/sender/ID"},
        ),
        IntentSpec(
            "draft_reply",
            "Draft a suggested reply (stays a local suggestion; never sent).",
            {"message_ref": "string, optional subject/sender/ID", "tone": "professional|friendly|concise"},
        ),
        IntentSpec(
            "explain_analysis",
            "Explain an existing AI classification/summary for one message in plain language.",
            {"message_ref": "string, optional subject/sender/ID"},
        ),
        IntentSpec(
            "cleanup_scan",
            "Run a read-only cleanup scan and explain the suggestions.",
        ),
        IntentSpec(
            "propose_cleanup_action",
            "Prepare a Trash/archive proposal for a specific message. Still requires human approval.",
            {"message_ref": "string", "action": "trash or archive"},
            read_only=False,
        ),
        IntentSpec(
            "unknown",
            "Use when no capability fits. Ask a short clarifying question.",
        ),
    ]
}

MAX_STEPS = 3


def catalog_text() -> str:
    return "\n".join(spec.catalog_line() for spec in INTENTS.values() if spec.name != "unknown")


def is_known(intent: str) -> bool:
    return intent in INTENTS


def get(intent: str) -> IntentSpec:
    return INTENTS.get(intent, INTENTS["unknown"])
