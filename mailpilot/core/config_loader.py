"""Loads non-secret app settings from SQLite (app_settings) with defaults fallback."""
from __future__ import annotations
import json, logging
from mailpilot.storage.database import get_connection

log = logging.getLogger(__name__)

def get_setting(key: str, default=None):
    try:
        conn = get_connection()
        row = conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
        conn.close()
        if row: return json.loads(row["value"])
    except Exception as e:
        log.warning("get_setting failed for %s: %s", key, type(e).__name__)
    return default

def set_setting(key: str, value) -> None:
    conn = get_connection()
    conn.execute("INSERT INTO app_settings(key,value,updated_at) VALUES(?,?,datetime('now')) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')", (key, json.dumps(value)))
    conn.commit(); conn.close()

def setup_logging() -> None:
    import logging.handlers
    from mailpilot.core.paths import logs_dir
    log_file = logs_dir() / "mailpilot.log"
    handler = logging.handlers.RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger("mailpilot"); root.setLevel(logging.INFO)
    if not root.handlers: root.addHandler(handler)
    # Never log bodies/tokens: callers must not pass them. This module never does.
