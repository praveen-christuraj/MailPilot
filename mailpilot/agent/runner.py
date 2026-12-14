"""Execute a validated plan against deterministic capabilities."""
from __future__ import annotations

import logging
from typing import Any

from mailpilot.ai.schemas import AgentPlan
from mailpilot.core.exceptions import AgentIntentError

from .capabilities import HANDLERS
from .intents import get

log = logging.getLogger(__name__)


def execute_plan(
    account_id: str,
    plan: AgentPlan,
    context: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Run each step in order. A failing step never stops later read-only steps."""
    context = context or {}
    results: list[dict[str, Any]] = []
    for step in plan.steps:
        spec = get(step.intent)
        handler = HANDLERS.get(step.intent)
        record: dict[str, Any] = {
            "intent": step.intent,
            "reason": step.reason,
            "read_only": spec.read_only,
            "status": "ok",
            "data": None,
            "error": None,
        }
        if handler is None:
            record["status"] = "error"
            record["error"] = f"No handler registered for intent '{step.intent}'."
            results.append(record)
            continue
        try:
            record["data"] = handler(account_id, step.parameters or {}, context)
        except AgentIntentError as exc:
            record["status"] = "needs_input"
            record["error"] = str(exc)
        except Exception as exc:  # noqa: BLE001 - keep the assistant responsive
            log.warning("Agent step '%s' failed: %s", step.intent, type(exc).__name__)
            record["status"] = "error"
            record["error"] = f"{type(exc).__name__}: {exc}"
        results.append(record)
    return results
