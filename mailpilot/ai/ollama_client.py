"""Backward-compatible shim.

The implementation moved to the provider-agnostic layer:
`mailpilot.ai.llm` plus `mailpilot.ai.providers`. Import from there in new code.
"""
from __future__ import annotations

from mailpilot.ai.llm import (
    chat_json,
    current_model_name,
    ensure_model_installed,
    health_check,
    provider_label,
    test_connection,
)
from config.settings import AI_BASE_URL, AI_MODEL, AI_PROVIDER, AI_TIMEOUT

# Legacy names used by older pages/scripts.
OLLAMA_BASE_URL = AI_BASE_URL
OLLAMA_MODEL = AI_MODEL
OLLAMA_TIMEOUT = AI_TIMEOUT

__all__ = [
    "AI_PROVIDER",
    "OLLAMA_BASE_URL",
    "OLLAMA_MODEL",
    "OLLAMA_TIMEOUT",
    "chat_json",
    "current_model_name",
    "ensure_model_installed",
    "health_check",
    "provider_label",
    "test_connection",
]
