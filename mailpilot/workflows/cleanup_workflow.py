"""Cleanup recommendations (read-only). Exclusion rules applied before any candidate is created."""
from __future__ import annotations
import logging
from mailpilot.gmail.message_service import search_message_ids, get_metadata
from mailpilot.policy.rules import is_excluded, estimate_recoverable
from mailpilot.storage.repositories import CleanupRepository, AnalysisRepository

log = logging.getLogger(__name__)
DEFAULT_QUERIES = ["older_than:1y has:attachment", "category:promotions older_than:6m", "category:updates older_than:1y", "has:attachment larger:10M"]

def generate_candidates(account_id: str, queries: list[str] = DEFAULT_QUERIES, max_per_query: int = 25) -> dict:
    """Searches with Gmail operators, applies exclusions, stores pending candidates. No Gmail writes."""
    cleanup_repo = CleanupRepository()
    created = excluded = 0
    candidates = []
    for q in queries:
        ids = search_message_ids(account_id, q, max_per_query)
        for mid in ids:
            meta = get_metadata(account_id, mid)
            skip, reason = is_excluded(meta.subject or "", meta.sender or "", meta.snippet or "")
            if skip:
                excluded += 1; continue
            cleanup_repo.add_candidate(account_id, mid, f"Query '{q}' matched; size estimate {meta.size_estimate} bytes (estimate only)", meta.size_estimate)
            created += 1
            candidates.append({"gmail_message_id": mid, "subject": meta.subject, "sender": meta.sender, "estimated_size": meta.size_estimate})
    return {"created": created, "excluded": excluded, "estimated_recoverable_bytes": estimate_recoverable(candidates), "candidates": candidates}
