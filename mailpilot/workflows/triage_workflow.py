"""Batch triage: classify selected messages one at a time (bounded batch)."""
from __future__ import annotations
import logging
from typing import Callable

from mailpilot.ai.classifier import classify_email
from mailpilot.ai.llm import current_model_name
from mailpilot.gmail.message_service import get_full_text
from mailpilot.storage.repositories import AnalysisRepository
from config.settings import BATCH_SIZE

log = logging.getLogger(__name__)


def triage_messages(
    account_id: str,
    message_ids: list[str],
    batch_size: int = BATCH_SIZE,
    progress_callback: Callable[[int, int], None] | None = None,
) -> dict:
    """Analyses up to batch_size messages. Returns counts. Never modifies Gmail.

    progress_callback(done, total) is optional so callers can render a bar.
    """
    ids = message_ids[:batch_size]
    analysis_repo = AnalysisRepository()
    model_name = current_model_name()
    analysed = skipped = 0
    total = len(ids)
    for index, mid in enumerate(ids, start=1):
        try:
            subject, sender, body = get_full_text(account_id, mid)
            result = classify_email(subject, sender, body)
            analysis_repo.save(
                account_id,
                mid,
                result.category,
                result.priority,
                None,
                result.requires_reply,
                result.confidence,
                model_name,
            )
            analysed += 1
        except Exception as e:
            log.warning("Triage skipped %s: %s", mid, type(e).__name__)
            skipped += 1
        if progress_callback:
            try:
                progress_callback(index, total)
            except Exception:  # noqa: BLE001 - a UI callback must not break a run
                log.debug("progress callback failed", exc_info=True)
    return {"analysed": analysed, "skipped": skipped, "batch_limit": batch_size}
