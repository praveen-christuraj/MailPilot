"""Action-item / commitment extraction (read-only, suggestions only)."""
from __future__ import annotations
import logging

from mailpilot.ai.llm import chat_json
from mailpilot.ai.prompts import SYSTEM_EXTRACT_ACTIONS
from mailpilot.ai.schemas import ExtractionResult

log = logging.getLogger(__name__)


def extract_action_items(subject: str, body_excerpt: str) -> ExtractionResult:
    user = f"Subject: {(subject or '')[:300]}\n<email>\n{(body_excerpt or '')[:6000]}\n</email>"
    try:
        raw = chat_json(SYSTEM_EXTRACT_ACTIONS, user)
        return ExtractionResult(**raw)
    except Exception as exc:  # noqa: BLE001 - safe fallback
        log.warning("Action-item extraction failed: %s", type(exc).__name__)
        return ExtractionResult(
            summary=f"(Extraction unavailable — {type(exc).__name__})"
        )
