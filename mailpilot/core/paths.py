"""Runtime data paths. Never hard-code a username. Windows: %LOCALAPPDATA%\\MailPilotLocal."""
from __future__ import annotations
import os
from pathlib import Path

def data_dir() -> Path:
    override = os.getenv("MAILPILOT_DATA_DIR")
    if override:
        p = Path(override).expanduser(); p.mkdir(parents=True, exist_ok=True); return p
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        p = base / "MailPilotLocal"
    else:
        p = Path.home() / ".local" / "share" / "MailPilotLocal"
    p.mkdir(parents=True, exist_ok=True)
    return p

def db_path() -> Path:
    d = data_dir() / "data"; d.mkdir(parents=True, exist_ok=True); return d / "mailpilot.db"
def secrets_dir() -> Path:
    d = data_dir() / "secrets"; d.mkdir(parents=True, exist_ok=True); return d
def oauth_client_path() -> Path:
    """OAuth public client configuration; allow a read-only Docker secret mount."""
    override = os.getenv("MAILPILOT_OAUTH_CLIENT_PATH")
    if override:
        return Path(override).expanduser()
    return secrets_dir() / "google_oauth_client.json"
def token_file_path(account_id: str) -> Path:
    # Fallback only; preferred storage is Windows Credential Manager via keyring.
    return secrets_dir() / f"token_{account_id}.json"
def logs_dir() -> Path:
    d = data_dir() / "logs"; d.mkdir(parents=True, exist_ok=True); return d
def cache_dir() -> Path:
    d = data_dir() / "cache"; d.mkdir(parents=True, exist_ok=True); return d
def exports_dir() -> Path:
    d = data_dir() / "exports"; d.mkdir(parents=True, exist_ok=True); return d
