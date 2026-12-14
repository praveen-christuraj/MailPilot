"""Central settings — loads .env + defaults.yaml. No secrets here."""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv
import yaml

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULTS_PATH = PROJECT_ROOT / "config" / "defaults.yaml"

def _load_defaults() -> dict:
    if DEFAULTS_PATH.exists():
        return yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
    return {}

DEFAULTS = _load_defaults()

def get(key_path: str, default=None):
    """Dot-path lookup, e.g. get('ollama.model'). Env overrides take precedence."""
    env_map = {
        "ollama.base_url": "OLLAMA_BASE_URL",
        "ollama.model": "OLLAMA_MODEL",
        "ollama.timeout_seconds": "OLLAMA_TIMEOUT_SECONDS",
        "ai.provider": "AI_PROVIDER",
        "gmail.scope_phase": "GMAIL_SCOPE_PHASE",
        "gmail.sync_max_messages": "SYNC_MAX_MESSAGES",
        "triage.batch_size": "TRIAGE_BATCH_SIZE",
        "dashboard.host": "MAILPILOT_HOST",
        "dashboard.port": "MAILPILOT_PORT",
    }
    env_key = env_map.get(key_path)
    if env_key and os.getenv(env_key):
        v = os.getenv(env_key)
        if key_path in ("ollama.timeout_seconds", "gmail.sync_max_messages", "triage.batch_size", "dashboard.port"):
            try: return int(v)
            except ValueError: return v
        if key_path == "ai.cloud_fallback":
            return v.lower() in ("1", "true", "yes")
        return v
    node = DEFAULTS
    for part in key_path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node

OLLAMA_BASE_URL = get("ollama.base_url", "http://127.0.0.1:11434")
OLLAMA_MODEL = get("ollama.model", "qwen3:1.7b")
OLLAMA_TIMEOUT = get("ollama.timeout_seconds", 120)
GMAIL_SCOPE_PHASE = get("gmail.scope_phase", "readonly")
SYNC_MAX = get("gmail.sync_max_messages", 25)
BATCH_SIZE = get("triage.batch_size", 15)
CONFIDENCE_THRESHOLD = get("triage.confidence_threshold", 0.6)
DASH_HOST = get("dashboard.host", "127.0.0.1")
DASH_PORT = get("dashboard.port", 8501)
ACTIONS_ENABLED = get("actions.enabled", False)
MAX_ACTIONS_PER_DAY = get("actions.max_per_day", 10)
