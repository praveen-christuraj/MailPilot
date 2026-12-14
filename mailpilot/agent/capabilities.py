"""Deterministic capability handlers.

These functions are the agent's hands. They are ordinary Python: the model can
only pick one, never bypass it. Everything here is read-only except
`propose_cleanup_action`, which only creates a pending local approval record —
no Gmail write happens until a human executes it from the existing workflow.
"""
from __future__ import annotations

import logging

from config.settings import SYNC_MAX
from mailpilot.ai.classifier import classify_email
from mailpilot.ai.extractor import extract_action_items as extract_actions
from mailpilot.ai.llm import current_model_name
from mailpilot.ai.summarizer import draft_reply as generate_draft
from mailpilot.ai.summarizer import summarize_email
from mailpilot.ai.summarizer import summarize_thread as summarize_thread_text
from mailpilot.core.exceptions import AgentIntentError
from mailpilot.gmail.message_service import get_full_text, get_thread_texts
from mailpilot.storage.repositories import AnalysisRepository, MessageRepository
from mailpilot.workflows.cleanup_workflow import generate_candidates
from mailpilot.workflows.digest_workflow import generate_digest
from mailpilot.workflows.sync_workflow import run_bounded_sync

log = logging.getLogger(__name__)

DEFAULT_QUERY = "in:inbox newer_than:30d"
TONES = {"professional", "friendly", "concise"}


# --- message resolution ----------------------------------------------------
def _cached_rows(account_id: str, limit: int = 500) -> list[dict]:
    return MessageRepository().list_for_account(account_id, limit)


def _search_cached(account_id: str, needle: str, limit: int = 20) -> list[dict]:
    needle = (needle or "").strip().casefold()
    if not needle:
        return []
    matches = []
    for row in _cached_rows(account_id):
        haystack = " ".join(
            str(row.get(field) or "") for field in ("sender", "subject", "snippet")
        ).casefold()
        if needle in haystack:
            matches.append(row)
        if len(matches) >= limit:
            break
    return matches


def resolve_message(account_id: str, ref: str | None = None) -> dict:
    """Resolve a user-supplied message reference to one cached message row."""
    rows = _cached_rows(account_id)
    if not rows:
        raise AgentIntentError(
            "No cached messages are available. Ask MailPilot to fetch your inbox first."
        )
    if ref:
        ref_clean = ref.strip()
        for row in rows:
            if row.get("gmail_message_id") == ref_clean:
                return row
        matches = _search_cached(account_id, ref_clean)
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            preview = "; ".join(
                (row.get("subject") or "(no subject)")[:60] for row in matches[:5]
            )
            raise AgentIntentError(
                f"'{ref_clean}' matches {len(matches)} cached messages ({preview}). "
                "Be more specific — include a sender or more of the subject."
            )
        raise AgentIntentError(
            f"Could not find a cached message matching '{ref_clean}'. "
            "Fetch the inbox first or use a sender/subject fragment."
        )
    return rows[0]


def _message_view(row: dict) -> dict:
    return {
        "message_id": row.get("gmail_message_id"),
        "subject": row.get("subject") or "(no subject)",
        "sender": row.get("sender") or "Unknown sender",
        "received_at": row.get("received_at"),
    }


def _analysis(account_id: str, message_id: str) -> dict | None:
    for item in AnalysisRepository().list_for_account(account_id, 500):
        if item.get("gmail_message_id") == message_id:
            return item
    return None


# --- capability handlers ---------------------------------------------------
def help(account_id: str, params: dict, context: dict) -> dict:
    return {"question": str(params.get("question") or context.get("user_request") or "")}


def sync_inbox(account_id: str, params: dict, context: dict) -> dict:
    query = str(params.get("query") or DEFAULT_QUERY).strip() or DEFAULT_QUERY
    try:
        limit = int(params.get("limit") or SYNC_MAX)
    except (TypeError, ValueError):
        limit = SYNC_MAX
    limit = max(1, min(50, limit))
    result = run_bounded_sync(account_id, query, limit)
    return {
        "query": result["query"],
        "scanned": result["scanned"],
        "mode": result["mode"],
        "note": "Read-only: Gmail metadata was cached, no mailbox change was made.",
    }


def find_messages(account_id: str, params: dict, context: dict) -> dict:
    query = str(params.get("query") or "").strip()
    source = str(params.get("source") or "cache").strip().lower()
    try:
        limit = int(params.get("max_results") or 10)
    except (TypeError, ValueError):
        limit = 10
    limit = max(1, min(50, limit))

    if source == "gmail":
        result = run_bounded_sync(account_id, query or DEFAULT_QUERY, limit)
        needle = query.strip().casefold()
        rows = _cached_rows(account_id)
        if needle:
            rows = [
                row
                for row in rows
                if needle
                in " ".join(
                    str(row.get(field) or "") for field in ("sender", "subject", "snippet")
                ).casefold()
            ]
        matches = [_message_view(row) for row in rows[:limit]]
        return {
            "source": "gmail",
            "query": result["query"],
            "scanned": result["scanned"],
            "matches": matches,
            "note": "Fetched read-only metadata from Gmail; no mailbox change was made.",
        }

    if not query:
        raise AgentIntentError("Tell MailPilot what to look for, for example 'unread from Alice'.")
    matches = _search_cached(account_id, query, limit)
    if not matches:
        return {
            "source": "cache",
            "query": query,
            "matches": [],
            "note": "No cached message matched. Fetch the inbox or search Gmail instead.",
        }
    return {
        "source": "cache",
        "query": query,
        "matches": [_message_view(row) for row in matches],
    }


def digest(account_id: str, params: dict, context: dict) -> dict:
    result = generate_digest(account_id, context.get("account_email") or account_id)
    return result


def summarize_message(account_id: str, params: dict, context: dict) -> dict:
    row = resolve_message(account_id, params.get("message_ref"))
    subject, _sender, body = get_full_text(account_id, row["gmail_message_id"])
    result = summarize_email(subject, body)
    AnalysisRepository().save_summary(
        account_id, row["gmail_message_id"], result.summary, current_model_name()
    )
    return {
        **_message_view(row),
        "summary": result.summary,
        "key_points": result.key_points,
        "action_items": result.action_items,
    }


def classify_message(account_id: str, params: dict, context: dict) -> dict:
    row = resolve_message(account_id, params.get("message_ref"))
    subject, sender, body = get_full_text(account_id, row["gmail_message_id"])
    result = classify_email(subject, sender, body)
    AnalysisRepository().save(
        account_id,
        row["gmail_message_id"],
        result.category,
        result.priority,
        None,
        result.requires_reply,
        result.confidence,
        current_model_name(),
    )
    return {
        **_message_view(row),
        "category": result.category,
        "priority": result.priority,
        "requires_reply": result.requires_reply,
        "confidence": result.confidence,
        "evidence": result.evidence,
    }


def summarize_thread(account_id: str, params: dict, context: dict) -> dict:
    row = resolve_message(account_id, params.get("message_ref"))
    thread_id = row.get("thread_id")
    if not thread_id:
        raise AgentIntentError("This message has no cached thread ID. Use summarize_message instead.")
    messages = get_thread_texts(account_id, thread_id)
    result = summarize_thread_text(messages)
    AnalysisRepository().save_summary(
        account_id, row["gmail_message_id"], result.summary, current_model_name()
    )
    return {
        **_message_view(row),
        "thread_id": thread_id,
        "message_count": len(messages),
        "summary": result.summary,
        "key_points": result.key_points,
        "action_items": result.action_items,
    }


def extract_action_items(account_id: str, params: dict, context: dict) -> dict:
    row = resolve_message(account_id, params.get("message_ref"))
    subject, _sender, body = get_full_text(account_id, row["gmail_message_id"])
    result = extract_actions(subject, body)
    return {
        **_message_view(row),
        "action_items": [item.model_dump() for item in result.action_items],
        "deadlines": result.deadlines,
        "summary": result.summary,
    }


def draft_reply(account_id: str, params: dict, context: dict) -> dict:
    row = resolve_message(account_id, params.get("message_ref"))
    tone = str(params.get("tone") or "professional").strip().lower()
    if tone not in TONES:
        tone = "professional"
    subject, sender, body = get_full_text(account_id, row["gmail_message_id"])
    result = generate_draft(subject, body, tone)
    original_subject = subject or row.get("subject") or ""
    reply_subject = (
        original_subject
        if original_subject.lower().startswith("re:")
        else f"Re: {original_subject}" if original_subject else "Re:"
    )
    return {
        **_message_view(row),
        "recipient": sender or row.get("sender") or "",
        "subject": reply_subject,
        "draft_body": result.draft_body,
        "tone": result.tone,
        "note": "Suggestion only — MailPilot never sends it.",
    }


def explain_analysis(account_id: str, params: dict, context: dict) -> dict:
    row = resolve_message(account_id, params.get("message_ref"))
    analysis = _analysis(account_id, row["gmail_message_id"])
    if not analysis:
        raise AgentIntentError(
            "This message has no saved AI analysis yet. Run classify_message or summarize_message first."
        )
    return {
        **_message_view(row),
        "category": analysis.get("category"),
        "priority": analysis.get("priority"),
        "confidence": analysis.get("confidence"),
        "requires_reply": bool(analysis.get("requires_reply")),
        "summary": analysis.get("summary"),
        "model_name": analysis.get("model_name"),
        "analysed_at": analysis.get("analysed_at"),
    }


def cleanup_scan(account_id: str, params: dict, context: dict) -> dict:
    result = generate_candidates(account_id)
    return {
        "created": result["created"],
        "excluded": result["excluded"],
        "estimated_recoverable_bytes": result["estimated_recoverable_bytes"],
        "candidates": result["candidates"][:10],
        "note": "Read-only scan. No message was moved or deleted.",
    }


def propose_cleanup_action(account_id: str, params: dict, context: dict) -> dict:
    action = str(params.get("action") or "").strip().lower()
    if action not in {"trash", "archive"}:
        raise AgentIntentError("Only 'trash' or 'archive' proposals are supported.")
    row = resolve_message(account_id, params.get("message_ref"))
    from mailpilot.workflows.approval_workflow import request_approval

    approval_id = request_approval(account_id, row["gmail_message_id"], action, item_type="message")
    return {
        **_message_view(row),
        "action": action,
        "approval_id": approval_id,
        "status": "pending_human_approval",
        "note": (
            "A pending approval was recorded locally. MailPilot did not change Gmail. "
            "Open Cleanup review to preview and explicitly execute, or dismiss it."
        ),
    }


def unknown(account_id: str, params: dict, context: dict) -> dict:
    return {"note": "No MailPilot capability matched this request."}


HANDLERS = {
    "help": help,
    "sync_inbox": sync_inbox,
    "find_messages": find_messages,
    "digest": digest,
    "summarize_message": summarize_message,
    "classify_message": classify_message,
    "summarize_thread": summarize_thread,
    "extract_action_items": extract_action_items,
    "draft_reply": draft_reply,
    "explain_analysis": explain_analysis,
    "cleanup_scan": cleanup_scan,
    "propose_cleanup_action": propose_cleanup_action,
    "unknown": unknown,
}
