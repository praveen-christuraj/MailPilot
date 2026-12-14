"""Anthropic Messages API provider (Claude models)."""
from __future__ import annotations

import logging
from typing import Any

import requests

from mailpilot.core.exceptions import AIConnectionError, AIModelNotFoundError, AIResponseError

from .base import AIProvider, ChatResult

log = logging.getLogger(__name__)

ANTHROPIC_VERSION = "2023-06-01"


class AnthropicProvider(AIProvider):
    name = "anthropic"
    native_json_mode = False  # Claude is asked for JSON in the prompt, not via a mode flag

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        if not self.api_key:
            raise AIConnectionError("Anthropic provider requires AI_API_KEY.")

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }

    def _messages_url(self) -> str:
        return f"{self.base_url}/v1/messages"

    def _models_url(self) -> str:
        return f"{self.base_url}/v1/models?limit=1"

    def _post(self, payload: dict, timeout: int) -> dict:
        try:
            response = requests.post(
                self._messages_url(), headers=self._headers(), json=payload, timeout=timeout
            )
        except requests.exceptions.ConnectionError as exc:
            raise AIConnectionError(
                f"Could not reach Anthropic at {self.base_url}."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise AIConnectionError(f"Anthropic timed out after {timeout}s.") from exc
        if response.status_code == 404:
            raise AIModelNotFoundError(f"Model '{self.model}' was not found (404).")
        if response.status_code == 401:
            raise AIConnectionError("Anthropic rejected the API key (401).")
        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as exc:
            try:
                detail = response.json().get("error", {}).get("message", "")
            except Exception:
                detail = response.text[:200]
            raise AIResponseError(f"Anthropic error {response.status_code}: {detail}") from exc
        try:
            return response.json()
        except ValueError as exc:
            raise AIResponseError("Anthropic returned a non-JSON response.") from exc

    def chat(self, system: str, user: str, timeout: int | None = None) -> ChatResult:
        if not self.model:
            raise AIResponseError("AI_MODEL is not configured for the Anthropic provider.")
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        data = self._post(payload, int(timeout or self.timeout))
        blocks = data.get("content", []) or []
        text = "".join(
            block.get("text", "") for block in blocks if block.get("type") == "text"
        ).strip()
        if not text:
            raise AIResponseError("Anthropic returned an empty response.")
        usage = data.get("usage", {}) or {}
        return ChatResult(
            text=text,
            model=data.get("model") or self.model,
            provider=self.name,
            usage={
                "input_tokens": usage.get("input_tokens"),
                "output_tokens": usage.get("output_tokens"),
            },
            raw=data,
        )

    def health(self) -> dict[str, Any]:
        base = {
            "provider": self.name,
            "model": self.model,
            "base_url": self.base_url,
            "models": [],
            "model_installed": False,
            "available": False,
            "error": None,
        }
        if not self.api_key:
            base["error"] = "AI_API_KEY is not configured."
            return base
        try:
            response = requests.get(self._models_url(), headers=self._headers(), timeout=8)
            if response.status_code == 200:
                data = response.json()
                models = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
                base["models"] = models
                base["available"] = True
                base["model_installed"] = any(
                    self.model == m or m.startswith(self.model) for m in models
                )
                if not base["model_installed"]:
                    base["error"] = f"Model '{self.model}' is not listed by Anthropic."
                return base
            if response.status_code in (404, 405):
                # Endpoint may not expose /models; probe a tiny completion instead.
                probe = self._post(
                    {
                        "model": self.model,
                        "max_tokens": 8,
                        "messages": [{"role": "user", "content": "Reply with the single word OK."}],
                    },
                    timeout=20,
                )
                base["available"] = bool(probe)
                base["model_installed"] = bool(probe)
                return base
            base["error"] = f"Anthropic returned HTTP {response.status_code}."
            return base
        except (AIConnectionError, AIResponseError, AIModelNotFoundError) as exc:
            base["error"] = str(exc)
            return base
        except Exception as exc:  # noqa: BLE001 - health must never raise
            base["error"] = f"{type(exc).__name__}: {exc}"
            return base
