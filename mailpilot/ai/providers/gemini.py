"""Google Gemini generateContent provider."""
from __future__ import annotations

import logging
from typing import Any

import requests

from mailpilot.core.exceptions import AIConnectionError, AIModelNotFoundError, AIResponseError

from .base import AIProvider, ChatResult

log = logging.getLogger(__name__)


class GeminiProvider(AIProvider):
    name = "gemini"
    native_json_mode = True

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        if not self.api_key:
            raise AIConnectionError("Gemini provider requires AI_API_KEY.")

    def _generate_url(self) -> str:
        return (
            f"{self.base_url}/v1beta/models/{self.model}:generateContent"
            f"?key={self.api_key}"
        )

    def _models_url(self) -> str:
        return f"{self.base_url}/v1beta/models?key={self.api_key}"

    def _post(self, payload: dict, timeout: int) -> dict:
        try:
            response = requests.post(
                self._generate_url(), json=payload, timeout=timeout
            )
        except requests.exceptions.ConnectionError as exc:
            raise AIConnectionError(
                f"Could not reach the Gemini endpoint at {self.base_url}."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise AIConnectionError(f"Gemini timed out after {timeout}s.") from exc
        if response.status_code == 404:
            raise AIModelNotFoundError(f"Model '{self.model}' was not found (404).")
        if response.status_code == 401:
            raise AIConnectionError("Gemini rejected the API key (401).")
        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as exc:
            try:
                detail = response.json().get("error", {}).get("message", "")
            except Exception:
                detail = response.text[:200]
            raise AIResponseError(f"Gemini error {response.status_code}: {detail}") from exc
        try:
            return response.json()
        except ValueError as exc:
            raise AIResponseError("Gemini returned a non-JSON response.") from exc

    def chat(self, system: str, user: str, timeout: int | None = None) -> ChatResult:
        if not self.model:
            raise AIResponseError("AI_MODEL is not configured for the Gemini provider.")
        generation: dict[str, Any] = {
            "temperature": self.temperature,
            "maxOutputTokens": self.max_tokens,
        }
        if self.json_mode:
            generation["responseMimeType"] = "application/json"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": generation,
        }
        data = self._post(payload, int(timeout or self.timeout))
        candidates = data.get("candidates", []) or []
        if not candidates:
            raise AIResponseError("Gemini returned no candidates (possibly blocked content).")
        parts = (candidates[0].get("content", {}).get("parts", [])) or []
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            raise AIResponseError("Gemini returned an empty response.")
        usage = data.get("usageMetadata", {}) or {}
        return ChatResult(
            text=text,
            model=self.model,
            provider=self.name,
            usage={
                "prompt_token_count": usage.get("promptTokenCount"),
                "candidates_token_count": usage.get("candidatesTokenCount"),
                "total_token_count": usage.get("totalTokenCount"),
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
            response = requests.get(self._models_url(), timeout=8)
            if response.status_code == 200:
                data = response.json()
                models = [
                    m.get("name", "").replace("models/", "")
                    for m in data.get("models", [])
                    if m.get("name")
                ]
                base["models"] = models
                base["available"] = True
                base["model_installed"] = any(
                    self.model == m or m.startswith(self.model) for m in models
                )
                if not base["model_installed"]:
                    base["error"] = f"Model '{self.model}' is not listed by Gemini."
                return base
            if response.status_code in (404, 405):
                probe = self._post(
                    {
                        "contents": [{"role": "user", "parts": [{"text": "Reply with the single word OK."}]}],
                        "generationConfig": {"maxOutputTokens": 8},
                    },
                    timeout=20,
                )
                base["available"] = bool(probe)
                base["model_installed"] = bool(probe)
                return base
            base["error"] = f"Gemini returned HTTP {response.status_code}."
            return base
        except (AIConnectionError, AIResponseError, AIModelNotFoundError) as exc:
            base["error"] = str(exc)
            return base
        except Exception as exc:  # noqa: BLE001 - health must never raise
            base["error"] = f"{type(exc).__name__}: {exc}"
            return base
