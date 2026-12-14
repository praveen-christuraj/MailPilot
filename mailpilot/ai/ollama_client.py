"""Ollama localhost client. Enforces localhost-only; no cloud fallback ever."""
from __future__ import annotations
import json, logging
import requests
from urllib.parse import urlparse
from mailpilot.core.exceptions import OllamaUnavailableError, ModelNotInstalledError
from config.settings import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT

log = logging.getLogger(__name__)

# Local-only hosts: native localhost + Docker equivalents (compose service name + Windows host gateway).
# Anything else (public/cloud) is rejected — no cloud AI fallback by policy.
ALLOWED_HOSTS = ("127.0.0.1", "localhost", "::1", "ollama", "host.docker.internal")

def _assert_localhost(url: str) -> None:
    host = (urlparse(url).hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise ValueError(f"Ollama URL must be local only (got host '{host}'). Cloud AI fallback is disabled by policy.")

def health_check() -> dict:
    """Returns {available, models, model_installed, error}. Never raises for offline Ollama."""
    _assert_localhost(OLLAMA_BASE_URL)
    try:
        r = requests.get(f"{OLLAMA_BASE_URL.rstrip('/')}/api/tags", timeout=5)
        r.raise_for_status()
        models = [m.get("name", "") for m in r.json().get("models", [])]
        installed = any(OLLAMA_MODEL in m or m.startswith(OLLAMA_MODEL.split(":")[0]) for m in models)
        return {"available": True, "models": models, "model_installed": installed, "error": None}
    except Exception as e:
        return {"available": False, "models": [], "model_installed": False, "error": f"{type(e).__name__}: {e}"}

def chat_json(system: str, user: str, timeout: int = OLLAMA_TIMEOUT) -> dict:
    """Single inference at a time (concurrency=1). Returns parsed JSON dict or raises."""
    _assert_localhost(OLLAMA_BASE_URL)
    try:
        r = requests.post(f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat", timeout=timeout, json={
            "model": OLLAMA_MODEL, "format": "json", "stream": False,
            "options": {"temperature": 0.1, "num_predict": 800},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
    except requests.exceptions.ConnectionError as e:
        raise OllamaUnavailableError(f"Ollama not reachable at {OLLAMA_BASE_URL}. Is Ollama running?") from e
    except requests.exceptions.Timeout as e:
        raise OllamaUnavailableError(f"Ollama timed out after {timeout}s.") from e
    content = r.json().get("message", {}).get("content", "")
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        raise OllamaUnavailableError(f"Model returned invalid JSON: {e}") from e

def ensure_model_installed() -> None:
    h = health_check()
    if not h["available"]:
        raise OllamaUnavailableError(f"Ollama unavailable: {h['error']}")
    if not h["model_installed"]:
        raise ModelNotInstalledError(f"Model '{OLLAMA_MODEL}' not installed. Run: ollama pull {OLLAMA_MODEL}  (installed: {h['models']})")
