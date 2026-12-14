"""Central settings — loads .env + defaults.yaml. No secrets are defined here.

The AI layer is provider-agnostic: any model that speaks the OpenAI chat
protocol, the Anthropic Messages protocol, the Gemini generateContent protocol,
or the native Ollama protocol can be used by setting AI_PROVIDER plus the
matching AI_BASE_URL / AI_API_KEY / AI_MODEL values in .env.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import yaml
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULTS_PATH = PROJECT_ROOT / "config" / "defaults.yaml"


def _load_defaults() -> dict:
    if DEFAULTS_PATH.exists():
        return yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
    return {}


DEFAULTS = _load_defaults()

# Environment variables that map to a dot-path in defaults.yaml.
_ENV_MAP = {
    "ollama.base_url": "OLLAMA_BASE_URL",
    "ollama.model": "OLLAMA_MODEL",
    "ollama.timeout_seconds": "OLLAMA_TIMEOUT_SECONDS",
    "ollama.concurrency": "OLLAMA_CONCURRENCY",
    "ai.provider": "AI_PROVIDER",
    "ai.base_url": "AI_BASE_URL",
    "ai.model": "AI_MODEL",
    "ai.timeout_seconds": "AI_TIMEOUT_SECONDS",
    "ai.temperature": "AI_TEMPERATURE",
    "ai.max_tokens": "AI_MAX_TOKENS",
    "ai.json_mode": "AI_JSON_MODE",
    "ai.api_style": "AI_API_STYLE",
    "gmail.scope_phase": "GMAIL_SCOPE_PHASE",
    "gmail.sync_max_messages": "SYNC_MAX_MESSAGES",
    "triage.batch_size": "TRIAGE_BATCH_SIZE",
    "triage.confidence_threshold": "TRIAGE_CONFIDENCE_THRESHOLD",
    "dashboard.host": "MAILPILOT_HOST",
    "dashboard.port": "MAILPILOT_PORT",
}

_INT_KEYS = {
    "ollama.timeout_seconds",
    "ollama.concurrency",
    "ai.timeout_seconds",
    "ai.max_tokens",
    "gmail.sync_max_messages",
    "triage.batch_size",
    "dashboard.port",
}
_FLOAT_KEYS = {"ai.temperature", "triage.confidence_threshold"}
_BOOL_KEYS = {"ai.json_mode"}


_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _running_in_container() -> bool:
    """Detect Docker without importing any application-specific modules."""
    return (
        os.getenv("MAILPILOT_IN_DOCKER", "").strip().lower() in {"1", "true", "yes"}
        or Path("/.dockerenv").exists()
    )


def resolve_ai_base_url(base_url: str, *, in_docker: bool | None = None) -> str:
    """Make host-loopback AI URLs reachable from a Dockerized MailPilot.

    Inside a container, ``localhost`` and ``127.0.0.1`` identify MailPilot's
    container, not the user's PC. Map those addresses to Docker's host gateway
    alias. Explicit Compose service names (for example ``ollama``) and remote
    endpoints are left unchanged. Native installs retain their configured URL.
    """
    value = (base_url or "").strip()
    if not value:
        return value
    if in_docker is None:
        in_docker = _running_in_container()
    if not in_docker:
        return value

    try:
        parsed = urlsplit(value)
        hostname = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return value
    if parsed.scheme.lower() not in {"http", "https"} or hostname not in _LOOPBACK_HOSTS:
        return value

    # Preserve user-info and any explicit port/path/query (the API key should
    # normally be supplied via AI_API_KEY, not embedded in the URL).
    user_info = f"{parsed.netloc.rsplit('@', 1)[0]}@" if "@" in parsed.netloc else ""
    netloc = f"{user_info}host.docker.internal{f':{port}' if port is not None else ''}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def _coerce(key_path: str, value: str):
    if key_path in _INT_KEYS:
        try:
            return int(value)
        except (TypeError, ValueError):
            return value
    if key_path in _FLOAT_KEYS:
        try:
            return float(value)
        except (TypeError, ValueError):
            return value
    if key_path in _BOOL_KEYS:
        return value.strip().lower() in ("1", "true", "yes", "on")
    return value


def get(key_path: str, default=None):
    """Dot-path lookup, e.g. get('ai.model'). Env overrides take precedence."""
    env_key = _ENV_MAP.get(key_path)
    if env_key:
        raw = os.getenv(env_key)
        if raw is not None and raw != "":
            return _coerce(key_path, raw)
    node = DEFAULTS
    for part in key_path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


# --- AI provider selection -------------------------------------------------
# Providers: ollama | openai | openai_compatible | anthropic | gemini | azure
AI_PROVIDER = (get("ai.provider", "ollama") or "ollama").strip().lower()

# Backwards compatibility with the original Ollama-only configuration.
_OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "") if AI_PROVIDER == "ollama" else ""
_OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "") if AI_PROVIDER == "ollama" else ""
_OLLAMA_TIMEOUT = os.getenv("OLLAMA_TIMEOUT_SECONDS", "") if AI_PROVIDER == "ollama" else ""

_PROVIDER_DEFAULTS = {
    "ollama": {"base_url": "http://127.0.0.1:11434", "model": "qwen3:1.7b"},
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "openai_compatible": {"base_url": "https://api.openai.com/v1", "model": ""},
    "anthropic": {"base_url": "https://api.anthropic.com", "model": "claude-sonnet-4-20250514"},
    "gemini": {"base_url": "https://generativelanguage.googleapis.com", "model": "gemini-2.0-flash"},
    "azure": {"base_url": "", "model": ""},
}

_DEFAULTS_FOR_PROVIDER = _PROVIDER_DEFAULTS.get(AI_PROVIDER, _PROVIDER_DEFAULTS["ollama"])


def _to_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_float(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


AI_BASE_URL = resolve_ai_base_url(
    (get("ai.base_url", "") or _OLLAMA_BASE_URL or _DEFAULTS_FOR_PROVIDER["base_url"]).strip()
)
AI_MODEL = (get("ai.model", "") or _OLLAMA_MODEL or _DEFAULTS_FOR_PROVIDER["model"]).strip()
AI_TIMEOUT = _to_int(get("ai.timeout_seconds", 0) or _OLLAMA_TIMEOUT or 300, 300)
AI_TEMPERATURE = _to_float(get("ai.temperature", 0.1), 0.1)
AI_MAX_TOKENS = _to_int(get("ai.max_tokens", 1200), 1200)
AI_JSON_MODE = bool(get("ai.json_mode", True))
AI_API_STYLE = (get("ai.api_style", "openai") or "openai").strip().lower()

# Secrets — read from the environment only, never written to defaults or logs.
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_API_VERSION = os.getenv("AI_API_VERSION", "2024-06-01").strip()
AI_ORG_ID = os.getenv("AI_ORG_ID", "").strip()
AI_EXTRA_HEADERS = os.getenv("AI_EXTRA_HEADERS", "").strip()

# Legacy aliases kept so older imports keep working.
OLLAMA_BASE_URL = AI_BASE_URL if AI_PROVIDER == "ollama" else (os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
OLLAMA_MODEL = AI_MODEL if AI_PROVIDER == "ollama" else (os.getenv("OLLAMA_MODEL", "qwen3:1.7b"))
OLLAMA_TIMEOUT = AI_TIMEOUT

# --- Gmail / dashboard / workflow settings ---------------------------------
GMAIL_SCOPE_PHASE = get("gmail.scope_phase", "readonly")
SYNC_MAX = _to_int(get("gmail.sync_max_messages", 25), 25)
BATCH_SIZE = _to_int(get("triage.batch_size", 15), 15)
CONFIDENCE_THRESHOLD = _to_float(get("triage.confidence_threshold", 0.6), 0.6)
DASH_HOST = get("dashboard.host", "127.0.0.1")
DASH_PORT = _to_int(get("dashboard.port", 8501), 8501)
ACTIONS_ENABLED = get("actions.enabled", False)
MAX_ACTIONS_PER_DAY = _to_int(get("actions.max_per_day", 10), 10)


def mask_secret(value: str | None, visible: int = 4) -> str:
    """Return a safe, masked representation of a secret for UI display."""
    if not value:
        return ""
    if len(value) <= visible * 2:
        return "•" * len(value)
    return f"{value[:visible]}…{value[-visible:]}"


def provider_summary() -> dict:
    """Non-secret provider description used by the Settings and Assistant pages."""
    return {
        "provider": AI_PROVIDER,
        "model": AI_MODEL,
        "base_url": AI_BASE_URL,
        "api_key_configured": bool(AI_API_KEY),
        "api_key_masked": mask_secret(AI_API_KEY),
        "api_style": AI_API_STYLE,
        "timeout_seconds": AI_TIMEOUT,
        "json_mode": AI_JSON_MODE,
    }
