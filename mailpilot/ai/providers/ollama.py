"""Native Ollama API provider (local models, including Docker service name)."""
from __future__ import annotations

import logging
from typing import Any

import requests

from mailpilot.core.exceptions import AIConnectionError, AIModelNotFoundError, AIResponseError

from .base import AIProvider, ChatResult, parse_json_text  # noqa: F401  (re-exported)

log = logging.getLogger(__name__)

# Local-only hosts. Ollama is the one provider that is expected to be local.
ALLOWED_HOSTS = ("127.0.0.1", "localhost", "::1", "ollama", "host.docker.internal")


def _assert_localhost(url: str) -> None:
    from urllib.parse import urlparse

    host = (urlparse(url).hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise ValueError(
            f"Ollama URL must be local only (got host '{host}'). "
            "For other model URLs use AI_PROVIDER=openai_compatible or the provider-specific API adapter."
        )


class OllamaProvider(AIProvider):
    name = "ollama"
    native_json_mode = True

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        _assert_localhost(self.base_url)

    def _post(self, path: str, payload: dict, timeout: int) -> requests.Response:
        try:
            response = requests.post(
                f"{self.base_url}{path}", json=payload, timeout=timeout
            )
            response.raise_for_status()
            return response
        except requests.exceptions.ConnectionError as exc:
            raise AIConnectionError(
                f"Ollama not reachable at {self.base_url}. Is the Ollama service running?"
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise AIConnectionError(f"Ollama timed out after {timeout}s.") from exc
        except requests.exceptions.HTTPError as exc:
            status = getattr(exc.response, "status_code", None)
            if status == 404:
                raise AIModelNotFoundError(
                    f"Model '{self.model}' was not found by Ollama (404). Pull it first."
                ) from exc
            raise AIResponseError(f"Ollama returned HTTP {status}.") from exc

    def chat(self, system: str, user: str, timeout: int | None = None) -> ChatResult:
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "options": {"temperature": self.temperature, "num_predict": self.max_tokens},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if self.json_mode:
            payload["format"] = "json"
        response = self._post("/api/chat", payload, int(timeout or self.timeout))
        data = response.json()
        message = data.get("message", {})
        text = message.get("content", "") if isinstance(message, dict) else ""
        if not text:
            raise AIResponseError("Ollama returned an empty response.")
        return ChatResult(
            text=text,
            model=self.model,
            provider=self.name,
            usage={
                "prompt_eval_count": data.get("prompt_eval_count"),
                "eval_count": data.get("eval_count"),
                "done_reason": data.get("done_reason"),
            },
            raw=data,
        )

    def health(self) -> dict[str, Any]:
        try:
            _assert_localhost(self.base_url)
        except ValueError as exc:
            return {
                "available": False,
                "models": [],
                "model_installed": False,
                "error": str(exc),
                "provider": self.name,
                "model": self.model,
                "base_url": self.base_url,
            }
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            models = [m.get("name", "") for m in response.json().get("models", [])]
            installed = any(
                self.model in m or m.startswith(self.model.split(":")[0]) for m in models
            )
            return {
                "available": True,
                "models": models,
                "model_installed": installed,
                "error": None,
                "provider": self.name,
                "model": self.model,
                "base_url": self.base_url,
            }
        except Exception as exc:  # noqa: BLE001 - health must never raise
            return {
                "available": False,
                "models": [],
                "model_installed": False,
                "error": f"{type(exc).__name__}: {exc}",
                "provider": self.name,
                "model": self.model,
                "base_url": self.base_url,
            }
