"""Summarisation (single + thread) + reply drafting (drafts are suggestions only — never auto-sent)."""
from __future__ import annotations
from mailpilot.ai.ollama_client import chat_json
from mailpilot.ai.prompts import SYSTEM_SUMMARIZE, SYSTEM_DRAFT, summarize_prompt, draft_prompt
from mailpilot.ai.schemas import SummaryResult, DraftResult

def summarize_email(subject: str, body_excerpt: str) -> SummaryResult:
    try:
        raw = chat_json(SYSTEM_SUMMARIZE, summarize_prompt(subject, body_excerpt))
        return SummaryResult(**raw)
    except Exception:
        return SummaryResult(summary="(Summary unavailable — model error or invalid output)", key_points=[], action_items=[])

def summarize_thread(messages: list[tuple[str, str, str]]) -> SummaryResult:
    """Summarises one thread at a time (bounded). messages = [(subject, sender, body), ...]."""
    combined = "\n\n--- message ---\n".join(f"Subject: {s[:200]}\nFrom: {f[:150]}\n{b[:2500]}" for s, f, b in messages[:5])
    try:
        raw = chat_json(SYSTEM_SUMMARIZE, f"Thread with {len(messages)} messages:\n<email>\n{combined[:6000]}\n</email>")
        return SummaryResult(**raw)
    except Exception:
        return SummaryResult(summary="(Thread summary unavailable — model error or invalid output)", key_points=[], action_items=[])

def draft_reply(subject: str, body_excerpt: str, tone: str = "professional") -> DraftResult:
    try:
        raw = chat_json(SYSTEM_DRAFT, draft_prompt(subject, body_excerpt, tone))
        return DraftResult(**raw)
    except Exception:
        return DraftResult(draft_body="(Draft unavailable — model error)", tone=tone)
