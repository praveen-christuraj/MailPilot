"""Unified model facade — the only module the rest of MailPilot should use.

Callers never touch a provider directly. Swap AI_PROVIDER / AI_BASE_URL /
AI_API_KEY / AI_MODEL in .env and the whole app follows, from local Ollama to
any cloud model.
"""
from __future__ import annotations

import logging
import time
from typing import Any
from urllib.parse import urlsplit

from config.settings import AI_BASE_URL, AI_MODEL, AI_PROVIDER, provider_summary
from mailpilot.core.exceptions import (
    AIConnectionError,
    AIOutputValidationError,
    AIProviderError,
    AIModelNotFoundError,
)

from .providers import get_provider, parse_json_text

log = logging.getLogger(__name__)


def _provider():
    try:
        return get_provider()
    except AIProviderError as exc:
        raise AIConnectionError(str(exc)) from exc


def chat_text(system: str, user: str, timeout: int | None = None) -> str:
    """Return raw model text for a single-turn chat completion."""
    result = _provider().chat(system, user, timeout=timeout)
    return result.text


def chat_json(system: str, user: str, timeout: int | None = None) -> dict[str, Any]:
    """Return parsed JSON object from the model, with a strict error contract."""
    text = chat_text(system, user, timeout=timeout)
    try:
        data = parse_json_text(text)
    except Exception as exc:
        raise AIOutputValidationError(
            f"Model did not return valid JSON ({type(exc).__name__})."
        ) from exc
    if not isinstance(data, dict):
        raise AIOutputValidationError("Model returned JSON that is not an object.")
    return data


def current_model_name() -> str:
    try:
        return _provider().model or AI_MODEL
    except AIProviderError:
        return AI_MODEL


def provider_label() -> str:
    try:
        provider = _provider()
        return f"{provider.name}:{provider.model}"
    except AIProviderError:
        return f"{AI_PROVIDER}:{AI_MODEL}"


def health_check() -> dict[str, Any]:
    """Backward-compatible health shape plus provider metadata. Never raises."""
    base: dict[str, Any] = {
        "available": False,
        "models": [],
        "model_installed": False,
        "error": None,
        "provider": AI_PROVIDER,
        "model": AI_MODEL,
    }
    try:
        provider = _provider()
    except Exception as exc:  # noqa: BLE001 - health must never raise
        base["error"] = str(exc)
        return base
    try:
        report = provider.health()
    except Exception as exc:  # noqa: BLE001
        base["error"] = f"{type(exc).__name__}: {exc}"
        return base
    base.update(report)
    base["provider"] = report.get("provider", provider.name)
    base["model"] = report.get("model", provider.model)
    return base


def test_connection() -> dict[str, Any]:
    """One tiny completion used by Settings → Test connection. Never raises."""
    started = time.monotonic()
    try:
        provider = _provider()
        result = provider.chat(
            "You are a connectivity check.", "Reply with exactly the word OK.", timeout=30
        )
        return {
            "ok": bool(result.text.strip()),
            "provider": result.provider,
            "model": result.model,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "usage": result.usage,
            "error": None,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "provider": AI_PROVIDER,
            "model": AI_MODEL,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "usage": {},
            "error": str(exc),
        }


def ollama_install_command() -> str:
    """Return the pull command for the configured Ollama server, when applicable."""
    if AI_PROVIDER != "ollama" or not AI_MODEL:
        return ""
    try:
        from mailpilot.gmail.auth import is_docker

        if is_docker() and urlsplit(AI_BASE_URL).hostname == "ollama":
            return f"docker compose --profile bundled-ai exec ollama ollama pull {AI_MODEL}"
    except Exception:  # noqa: BLE001 - this helper is only for setup guidance
        pass
    return f"ollama pull {AI_MODEL}"


def ensure_model_installed() -> None:
    """Backward-compatible guard used before analysis. Raises on failure."""
    report = health_check()
    if not report["available"]:
        raise AIConnectionError(f"AI provider unavailable: {report['error']}")
    if not report["model_installed"]:
        raise AIModelNotFoundError(
            f"Model '{report['model']}' is not available from provider "
            f"'{report['provider']}'."
        )


def describe_configuration() -> dict[str, Any]:
    return provider_summary()
