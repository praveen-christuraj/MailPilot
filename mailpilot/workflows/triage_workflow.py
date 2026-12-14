"""Batch triage: classify selected messages one at a time (concurrency=1, bounded batch)."""
from __future__ import annotations
import logging
from mailpilot.gmail.message_service import get_full_text
from mailpilot.ai.classifier import classify_email
from mailpilot.storage.repositories import AnalysisRepository, MessageRepository
from config.settings import BATCH_SIZE, OLLAMA_MODEL

log = logging.getLogger(__name__)

def triage_messages(account_id: str, message_ids: list[str], batch_size: int = BATCH_SIZE) -> dict:
    """Analyses up to batch_size messages. Returns counts. Never modifies Gmail."""
    ids = message_ids[:batch_size]
    analysis_repo = AnalysisRepository()
    analysed = skipped = 0
    for mid in ids:
        try:
            subject, sender, body = get_full_text(account_id, mid)
            result = classify_email(subject, sender, body)
            analysis_repo.save(account_id, mid, result.category, result.priority, None, result.requires_reply, result.confidence, OLLAMA_MODEL)
            analysed += 1
        except Exception as e:
            log.warning("Triage skipped %s: %s", mid, type(e).__name__); skipped += 1
        if progress_callback:
            progress_callback(index, len(ids))
    return {"analysed": analysed, "skipped": skipped, "batch_limit": batch_size}
