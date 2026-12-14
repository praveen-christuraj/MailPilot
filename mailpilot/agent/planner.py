"""Turn a plain-language request into a validated, ordered capability plan.

If the configured model is unavailable or returns something unusable, a small
rule-based router keeps the assistant working offline (local Ollama down, no
API key, etc.). The fallback is deterministic and read-only by construction.
"""
from __future__ import annotations

import logging
import re

from mailpilot.ai.llm import chat_json, provider_label
from mailpilot.ai.prompts import SYSTEM_AGENT_PLANNER
from mailpilot.ai.schemas import AgentPlan, AgentStep

from .intents import MAX_STEPS, catalog_text, is_known

log = logging.getLogger(__name__)


def _account_context(account_email: str, cached_count: int) -> str:
    return (
        f"Account email: {account_email or '(none)'}\n"
        f"Cached messages on this device: {cached_count}\n"
        f"AI model: {provider_label()}"
    )


def _model_plan(user_text: str, account_email: str, cached_count: int) -> AgentPlan | None:
    system = (
        SYSTEM_AGENT_PLANNER.replace("{intent_catalog}", catalog_text())
        .replace("{account_context}", _account_context(account_email, cached_count))
    )
    raw = chat_json(system, user_text)
    plan = AgentPlan(**raw)
    if not plan.steps:
        return None
    cleaned: list[AgentStep] = []
    for step in plan.steps[:MAX_STEPS]:
        if not is_known(step.intent):
            log.warning("Model chose unknown intent '%s' — ignored", step.intent)
            continue
        cleaned.append(step)
    if not cleaned:
        return None
    plan.steps = cleaned
    return plan


def _first_match(text: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(pattern, text) for pattern in patterns)


def _fallback_plan(user_text: str) -> AgentPlan:
    text = (user_text or "").strip().lower()
    explanation = "Interpreted with the built-in offline router (model unavailable or unclear)."

    def step(intent: str, **params: str) -> AgentStep:
        return AgentStep(intent=intent, parameters=params, reason="Matched by keyword router.")

    if _first_match(text, (r"\bdigest\b", r"what needs? (my )?attention", r"\btoday\b", r"\binbox (summary|overview)\b")):
        return AgentPlan(steps=[step("digest")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\bthread\b", r"\bconversation\b")) and _first_match(text, (r"\bsummar", r"\brecap\b")):
        return AgentPlan(steps=[step("summarize_thread")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\bsummar", r"\brecap\b", r"\bwhat does .*(say|mean)\b")):
        return AgentPlan(steps=[step("summarize_message")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\bclassif", r"\bcategor", r"\bpriorit", r"\bimportant\b", r"\burgent\b")):
        return AgentPlan(steps=[step("classify_message")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"action item", r"\bto-?dos?\b", r"\bdeadline", r"\bfollow[- ]?up", r"\bnext step")):
        return AgentPlan(steps=[step("extract_action_items")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\bdraft\b", r"\breply\b", r"\brespond\b", r"\bwrite back\b")):
        tone = "concise" if "concise" in text else "friendly" if "friendly" in text else "professional"
        return AgentPlan(steps=[step("draft_reply", tone=tone)], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\bclean ?up\b", r"\bstorage\b", r"\blarge(r)? (mail|message|attachment)", r"\bold (mail|message)")):
        return AgentPlan(steps=[step("cleanup_scan")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\btrash\b", r"\barchive\b", r"\bdelete\b", r"\bremove\b")):
        return AgentPlan(
            steps=[step("propose_cleanup_action", action="trash" if "trash" in text else "archive")],
            explanation=explanation,
            confidence=0.5,
            needs_clarification=True,
            clarification="Which message should this apply to? Include a sender or part of the subject.",
        )
    if _first_match(text, (r"\bfetch\b", r"\bsync\b", r"\brefresh\b", r"\bpull\b", r"\bget .*(mail|message)")):
        return AgentPlan(steps=[step("sync_inbox")], explanation=explanation, confidence=0.6)
    if _first_match(text, (r"\bfind\b", r"\bsearch\b", r"\blook for\b", r"\bshow me\b", r"\bunread\b")):
        query = re.sub(r"^(please\s+)?(find|search(?: for)?|look for|show me)\s+", "", text).strip()
        return AgentPlan(steps=[step("find_messages", query=query or text)], explanation=explanation, confidence=0.55)
    if _first_match(text, (r"\bhelp\b", r"\bhow do\b", r"\bwhat can\b", r"\bhow does\b")):
        return AgentPlan(
            steps=[AgentStep(intent="help", parameters={"question": user_text}, reason="User asked for guidance.")],
            explanation=explanation,
            confidence=0.7,
        )
    return AgentPlan(
        steps=[AgentStep(intent="unknown", parameters={}, reason="No keyword matched.")],
        explanation=explanation,
        confidence=0.0,
        needs_clarification=True,
        clarification=(
            "I could not map that to a MailPilot capability. Try asking for a digest, "
            "a summary, a classification, a reply draft, a cleanup scan, or a mailbox search."
        ),
    )


def interpret_request(
    user_text: str,
    *,
    account_email: str = "",
    cached_count: int = 0,
) -> AgentPlan:
    """Return a validated plan. Falls back to the keyword router on any failure."""
    try:
        plan = _model_plan(user_text, account_email, cached_count)
    except Exception as exc:  # noqa: BLE001 - any model/validation failure falls back
        log.info("Model planning unavailable (%s) — using keyword router", type(exc).__name__)
        plan = None
    if plan is None or not plan.is_valid():
        fallback = _fallback_plan(user_text)
        if plan is not None and plan.needs_clarification:
            fallback.needs_clarification = True
            fallback.clarification = plan.clarification or fallback.clarification
        return fallback
    return plan
