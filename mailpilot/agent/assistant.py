"""High-level assistant: interpret → execute → explain.

The model is used twice: once to understand the request, once to explain the
results. Gmail access stays in deterministic Python capabilities, and every
Gmail write remains behind the existing approval workflow.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from mailpilot.ai.llm import chat_json, current_model_name, provider_label
from mailpilot.ai.prompts import SYSTEM_AGENT_INTERPRETER
from mailpilot.ai.schemas import AgentInterpretation

from .planner import interpret_request
from .runner import execute_plan

log = logging.getLogger(__name__)


def _fallback_interpretation(request: str, results: list[dict[str, Any]]) -> AgentInterpretation:
    ok = [item for item in results if item.get("status") == "ok"]
    failed = [item for item in results if item.get("status") != "ok"]
    highlights: list[str] = []
    for item in ok:
        data = item.get("data") or {}
        if item["intent"] == "digest":
            highlights.append(
                f"Digest: {data.get('urgent', 0)} urgent, "
                f"{data.get('needs_reply', 0)} needing a reply, "
                f"{data.get('cleanup_pending', 0)} cleanup pending."
            )
        elif item["intent"] == "sync_inbox":
            highlights.append(f"Cached {data.get('scanned', 0)} messages (read-only).")
        elif item["intent"] == "find_messages":
            highlights.append(f"Found {len(data.get('matches', []))} matching message(s).")
        elif item["intent"] == "classify_message":
            highlights.append(
                f"Classified as {data.get('category')} / {data.get('priority')} "
                f"with confidence {float(data.get('confidence') or 0):.2f}."
            )
        elif item["intent"] == "summarize_message":
            highlights.append("Summary ready.")
        elif item["intent"] == "draft_reply":
            highlights.append("Reply suggestion ready (not sent).")
        elif item["intent"] == "cleanup_scan":
            highlights.append(f"Found {data.get('created', 0)} cleanup suggestion(s).")
        elif item["intent"] == "propose_cleanup_action":
            highlights.append(f"Proposal #{data.get('approval_id')} recorded for human approval.")
        else:
            highlights.append(f"{item['intent'].replace('_', ' ')} completed.")
    if failed:
        highlights.append(
            "Some steps need attention: "
            + "; ".join(f"{item['intent']}: {item.get('error')}" for item in failed[:2])
        )
    answer = (
        f"{len(ok)} step(s) completed."
        if ok
        else "I could not complete that request yet. Add more detail or fetch your inbox first."
    )
    return AgentInterpretation(
        answer=answer,
        highlights=highlights,
        suggested_next="Open Review & triage to inspect a message in detail."
        if ok
        else None,
    )


def _model_interpretation(request: str, results: list[dict[str, Any]]) -> AgentInterpretation | None:
    try:
        payload = json.dumps(results, ensure_ascii=False, default=str)[:8000]
        user = f"User request:\n{request}\n\nStructured results:\n{payload}"
        raw = chat_json(SYSTEM_AGENT_INTERPRETER, user)
        return AgentInterpretation(**raw)
    except Exception as exc:  # noqa: BLE001
        log.info("Model interpretation unavailable (%s) — using fallback", type(exc).__name__)
        return None


def handle_request(
    account_id: str,
    user_text: str,
    *,
    account_email: str = "",
    cached_count: int = 0,
) -> dict[str, Any]:
    """Run one full assistant turn. Never raises for model/planning problems."""
    context = {"account_email": account_email, "user_request": user_text}
    plan = interpret_request(user_text, account_email=account_email, cached_count=cached_count)

    results = execute_plan(account_id, plan, context)
    interpretation = _model_interpretation(user_text, results)
    if interpretation is None:
        interpretation = _fallback_interpretation(user_text, results)

    return {
        "request": user_text,
        "plan": plan.model_dump(),
        "results": results,
        "interpretation": interpretation.model_dump(),
        "model": current_model_name(),
        "provider": provider_label(),
    }
