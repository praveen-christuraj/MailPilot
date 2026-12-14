"""OpenAI-compatible chat provider.

Works with OpenAI, Azure OpenAI, DeepSeek, Groq, Mistral, Together, OpenRouter,
Fireworks, LM Studio, vLLM, LocalAI, llama.cpp server, and Ollama's /v1
compatibility endpoint — anything exposing `POST {base_url}/chat/completions`.
"""
from __future__ import annotations

import logging
from typing import Any

import requests

from config.settings import (
    AI_API_STYLE,
    AI_API_VERSION,
    AI_EXTRA_HEADERS,
    AI_ORG_ID,
    AI_PROVIDER,
)
from mailpilot.core.exceptions import AIConnectionError, AIModelNotFoundError, AIResponseError

from .base import AIProvider, ChatResult

log = logging.getLogger(__name__)


def _parse_extra_headers(raw: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in (raw or "").replace(";", "\n").splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if key:
            headers[key] = value.strip()
    return headers


class OpenAICompatibleProvider(AIProvider):
    name = "openai"
    native_json_mode = True

    def __init__(self, api_style: str = "", api_version: str = "", org_id: str = "",
                 extra_headers: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.name = AI_PROVIDER if AI_PROVIDER in {"openai", "openai_compatible", "azure"} else "openai"
        self.api_style = (api_style or AI_API_STYLE or "openai").lower()
        self.api_version = api_version or AI_API_VERSION
        self.org_id = org_id or AI_ORG_ID
        self.extra_headers = _parse_extra_headers(extra_headers or AI_EXTRA_HEADERS)
        if self.api_style == "azure" and not self.api_key:
            raise AIConnectionError("Azure OpenAI requires AI_API_KEY.")

    # --- request helpers ---------------------------------------------------
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if self.api_style == "azure":
            headers["api-key"] = self.api_key
        elif self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if self.org_id:
            headers["OpenAI-Organization"] = self.org_id
        return headers

    def _chat_url(self) -> str:
        if self.api_style == "azure":
            base = self.base_url.rstrip("/")
            if "/openai/deployments/" in base:
                return f"{base}/chat/completions?api-version={self.api_version}"
            return (
                f"{base}/openai/deployments/{self.model}/chat/completions"
                f"?api-version={self.api_version}"
            )
        return f"{self.base_url}/chat/completions"

    def _models_url(self) -> str:
        base = self.base_url.rstrip("/")
        if self.api_style == "azure":
            return f"{base}/openai/models?api-version={self.api_version}"
        return f"{base}/models"

    def _payload(self, system: str, user: str, max_tokens: int, json_mode: bool) -> dict:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if json_mode and self.json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _post_chat(self, payload: dict, timeout: int) -> dict:
        try:
            response = requests.post(
                self._chat_url(), headers=self._headers(), json=payload, timeout=timeout
            )
        except requests.exceptions.ConnectionError as exc:
            raise AIConnectionError(
                f"Could not reach the model endpoint at {self.base_url}."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise AIConnectionError(f"Model endpoint timed out after {timeout}s.") from exc
        if response.status_code == 404:
            raise AIModelNotFoundError(
                f"Model or endpoint not found (404) at {self._chat_url().split('?')[0]}."
            )
        if response.status_code == 401:
            raise AIConnectionError("The model endpoint rejected the API key (401).")
        if response.status_code == 429:
            raise AIResponseError("The model endpoint returned rate limit (429). Try again shortly.")
        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as exc:
            detail = ""
            try:
                detail = response.json().get("error", {}).get("message", "")
            except Exception:
                detail = response.text[:200]
            raise AIResponseError(f"Model endpoint error {response.status_code}: {detail}") from exc
        try:
            return response.json()
        except ValueError as exc:
            raise AIResponseError("Model endpoint returned a non-JSON response.") from exc

    def chat(self, system: str, user: str, timeout: int | None = None) -> ChatResult:
        if not self.model:
            raise AIResponseError("AI_MODEL is not configured for the OpenAI-compatible provider.")
        payload = self._payload(system, user, self.max_tokens, json_mode=True)
        try:
            data = self._post_chat(payload, int(timeout or self.timeout))
        except AIResponseError as exc:
            # Some gateways do not implement response_format; retry without it.
            if "response_format" not in payload:
                raise
            log.info("Retrying without response_format after: %s", type(exc).__name__)
            payload = self._payload(system, user, self.max_tokens, json_mode=False)
            data = self._post_chat(payload, int(timeout or self.timeout))
        choices = data.get("choices") or []
        if not choices:
            raise AIResponseError("Model endpoint returned no choices.")
        message = choices[0].get("message", {}) or {}
        text = message.get("content", "") or ""
        if not text:
            raise AIResponseError("Model endpoint returned an empty response.")
        usage = data.get("usage", {}) or {}
        return ChatResult(
            text=text,
            model=data.get("model") or self.model,
            provider=self.name,
            usage={
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "total_tokens": usage.get("total_tokens"),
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
        if not self.model:
            base["error"] = "AI_MODEL is not configured."
            return base
        try:
            response = requests.get(self._models_url(), headers=self._headers(), timeout=8)
            if response.status_code == 200:
                data = response.json()
                models = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
                base["models"] = models
                base["available"] = True
                base["model_installed"] = self.model in models or any(
                    m.startswith(self.model) for m in models
                )
                if not base["model_installed"]:
                    base["error"] = f"Model '{self.model}' is not listed by the endpoint."
                return base
            if response.status_code == 401:
                base["error"] = "API key rejected (401)."
                return base
            # Some compatible servers hide /models; probe with a tiny completion.
            probe = self._post_chat(
                self._payload("You are a health check.", "Reply with the single word OK.", 8, False),
                timeout=20,
            )
            base["available"] = True
            base["model_installed"] = True
            base["error"] = None
            if probe:
                return base
            base["error"] = "Model endpoint did not answer the health probe."
            return base
        except (AIConnectionError, AIResponseError, AIModelNotFoundError) as exc:
            base["error"] = str(exc)
            return base
        except Exception as exc:  # noqa: BLE001 - health must never raise
            base["error"] = f"{type(exc).__name__}: {exc}"
            return base
