"""Provider registry + cached factory."""
from __future__ import annotations

import threading

from config.settings import AI_PROVIDER
from mailpilot.core.exceptions import AIProviderError

from .base import AIProvider, build_provider

PROVIDER_REGISTRY = {
    "ollama": "Ollama (local, native API)",
    "openai": "OpenAI (or any OpenAI-compatible cloud endpoint)",
    "openai_compatible": "OpenAI-compatible endpoint (DeepSeek, Groq, Mistral, LM Studio, vLLM, …)",
    "azure": "Azure OpenAI deployment",
    "anthropic": "Anthropic Claude (Messages API)",
    "gemini": "Google Gemini (generateContent API)",
}

_lock = threading.Lock()
_cached: AIProvider | None = None


def get_provider(force: bool = False) -> AIProvider:
    """Return a process-wide provider instance for the configured AI_PROVIDER."""
    global _cached
    with _lock:
        if _cached is None or force:
            try:
                _cached = build_provider(AI_PROVIDER)
            except ValueError:
                raise
            except Exception as exc:  # normalise construction failures
                raise AIProviderError(
                    f"Could not initialise the '{AI_PROVIDER}' AI provider: {type(exc).__name__}"
                ) from exc
        return _cached


def reset_provider() -> None:
    global _cached
    with _lock:
        _cached = None


def provider_catalog() -> list[dict[str, str]]:
    return [{"id": key, "label": label} for key, label in PROVIDER_REGISTRY.items()]
