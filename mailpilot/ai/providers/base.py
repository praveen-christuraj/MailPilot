"""Provider contract shared by every AI backend.

A provider only turns a (system, user) prompt into text. It never sees Gmail
credentials and never decides what MailPilot is allowed to do — that stays in
the deterministic policy/workflow layer.
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from config.settings import (
    AI_API_KEY,
    AI_BASE_URL,
    AI_JSON_MODE,
    AI_MAX_TOKENS,
    AI_MODEL,
    AI_TEMPERATURE,
    AI_TIMEOUT,
)


@dataclass
class ChatResult:
    text: str
    model: str
    provider: str
    usage: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] | None = None


class AIProvider(ABC):
    """Minimal chat-completion contract implemented by every backend."""

    name: str = "base"
    native_json_mode: bool = True

    def __init__(
        self,
        base_url: str = "",
        model: str = "",
        api_key: str = "",
        timeout: int = AI_TIMEOUT,
        temperature: float = AI_TEMPERATURE,
        max_tokens: int = AI_MAX_TOKENS,
        json_mode: bool = AI_JSON_MODE,
        **_: Any,
    ) -> None:
        self.base_url = (base_url or AI_BASE_URL).rstrip("/")
        self.model = (model or AI_MODEL).strip()
        self.api_key = api_key or AI_API_KEY
        self.timeout = int(timeout or AI_TIMEOUT)
        self.temperature = float(temperature)
        self.max_tokens = int(max_tokens)
        self.json_mode = bool(json_mode)

    @abstractmethod
    def chat(self, system: str, user: str, timeout: int | None = None) -> ChatResult:
        """Send one chat completion and return the assistant text."""

    @abstractmethod
    def health(self) -> dict[str, Any]:
        """Return {available, models, model_installed, error} without raising."""

    def describe(self) -> str:
        return f"{self.name}:{self.model}"


def parse_json_text(text: str) -> dict[str, Any]:
    """Parse model JSON, tolerating markdown fences and surrounding commentary."""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def build_provider(name: str, **overrides: Any) -> AIProvider:
    """Instantiate a provider by name. Kept here to avoid a circular import."""
    from .anthropic import AnthropicProvider
    from .factory import PROVIDER_REGISTRY  # noqa: F401  (ensures registry import)
    from .gemini import GeminiProvider
    from .ollama import OllamaProvider
    from .openai_compatible import OpenAICompatibleProvider

    registry = {
        "ollama": OllamaProvider,
        "openai": OpenAICompatibleProvider,
        "openai_compatible": OpenAICompatibleProvider,
        "azure": OpenAICompatibleProvider,
        "anthropic": AnthropicProvider,
        "gemini": GeminiProvider,
    }
    try:
        cls = registry[name]
    except KeyError as exc:
        raise ValueError(
            f"Unknown AI_PROVIDER '{name}'. Supported: {', '.join(sorted(registry))}."
        ) from exc
    return cls(**overrides)
