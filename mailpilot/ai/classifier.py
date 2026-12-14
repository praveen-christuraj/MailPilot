"""Email classifier — validates output, applies confidence threshold, safe fallback."""
from __future__ import annotations
import logging
from mailpilot.ai.ollama_client import chat_json
from mailpilot.ai.prompts import SYSTEM_CLASSIFY, classify_prompt
from mailpilot.ai.schemas import ClassificationResult
from config.settings import CONFIDENCE_THRESHOLD

log = logging.getLogger(__name__)

def classify_email(subject: str, sender: str, body_excerpt: str) -> ClassificationResult:
    try:
        raw = chat_json(SYSTEM_CLASSIFY, classify_prompt(subject, sender, body_excerpt))
        result = ClassificationResult(**raw)
    except Exception as e:
        log.warning("Classification failed, using needs_review fallback: %s", type(e).__name__)
        return ClassificationResult(category="needs_review", priority="needs_review", confidence=0.0, evidence=[f"fallback: {type(e).__name__}"])
    if not result.is_valid():
        return ClassificationResult(category="needs_review", priority="needs_review", confidence=0.0, evidence=["invalid schema values"])
    if result.confidence < CONFIDENCE_THRESHOLD:
        result.category = "needs_review"; result.priority = "needs_review"
        result.cleanup_candidate = False  # low confidence can never recommend cleanup
    return result
