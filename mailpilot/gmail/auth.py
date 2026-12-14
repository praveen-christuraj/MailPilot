"""Google OAuth 2.0 Desktop flow. Per-account credentials. Refresh tokens in Windows Credential Manager (keyring)."""
from __future__ import annotations
import json, logging
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from mailpilot.core.paths import oauth_client_path, token_file_path
from mailpilot.core.exceptions import OAuthNotConfiguredError, TokenRefreshError
from mailpilot.policy.permissions import scopes_for_phase, assert_no_full_scope
from config.settings import GMAIL_SCOPE_PHASE

log = logging.getLogger(__name__)
SERVICE = "mailpilot-local"

def get_scopes() -> list[str]:
    scopes = scopes_for_phase(GMAIL_SCOPE_PHASE)
    assert_no_full_scope(scopes)
    return scopes

def _store_refresh_token(account_id: str, refresh_token: str) -> None:
    """Prefer keyring; fall back to restricted token file in runtime dir (never in repo)."""
    try:
        import keyring
        keyring.set_password(SERVICE, account_id, refresh_token)
        log.info("Refresh token stored in Credential Manager for account %s", account_id)
        return
    except Exception as e:
        log.warning("keyring unavailable (%s) — using token file fallback", type(e).__name__)
    p = token_file_path(account_id)
    p.write_text(json.dumps({"refresh_token": refresh_token}), encoding="utf-8")
    try:
        p.chmod(0o600)  # best effort on POSIX/Docker; Windows ACLs remain user-profile scoped
    except OSError:
        pass

def _load_refresh_token(account_id: str) -> str | None:
    try:
        import keyring
        tok = keyring.get_password(SERVICE, account_id)
        if tok: return tok
    except Exception:
        pass
    p = token_file_path(account_id)
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8")).get("refresh_token")
        except Exception: return None
    return None

def delete_stored_credentials(account_id: str) -> None:
    try:
        import keyring; keyring.delete_password(SERVICE, account_id)
    except Exception: pass
    p = token_file_path(account_id)
    if p.exists(): p.unlink()

def run_oauth_flow() -> str:
    """Runs Desktop OAuth (opens browser). Returns refresh token. Caller must have placed client JSON first.
    Native mode only — in Docker use the manual code flow (get_authorization_url + exchange_code)."""
    client_path = oauth_client_path()
    if not client_path.exists():
        raise OAuthNotConfiguredError(f"OAuth client not found at {client_path}. See docs/OAUTH_SETUP.md — download Desktop client JSON and place it there.")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), scopes=get_scopes())
    flow.run_local_server(port=0, prompt="consent")
    creds = flow.credentials
    if not creds.refresh_token:
        raise TokenRefreshError("No refresh token returned. Ensure you approved offline access (prompt=consent).")
    return creds.refresh_token

# --- Manual code flow (Docker-friendly) ---
# In Docker the app cannot open the user's browser or receive a localhost redirect.
# Instead: show the auth URL → user opens it on the host → Google redirects to
# http://localhost:8765/?code=... (browser shows "can't connect" — expected) → user pastes
# the full URL (or just the code) back into the app → exchange for tokens here.
MANUAL_REDIRECT_URI = "http://localhost:8765/"

def start_manual_oauth() -> tuple[str, str | None]:
    """Returns (auth_url, code_verifier) for the manual flow. Does not open any browser."""
    client_path = oauth_client_path()
    if not client_path.exists():
        raise OAuthNotConfiguredError(f"OAuth client not found at {client_path}. See docs/OAUTH_SETUP.md.")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), scopes=get_scopes(), redirect_uri=MANUAL_REDIRECT_URI)
    url, _state = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
    return url, getattr(flow, "code_verifier", None)

def get_authorization_url() -> str:
    """Returns the Google auth URL for the manual flow. Does not open any browser."""
    url, _ = start_manual_oauth()
    return url

def exchange_code_for_refresh_token(pasted: str, code_verifier: str | None = None) -> str:
    """Exchanges a pasted redirect URL (or bare code) for a refresh token."""
    from urllib.parse import urlparse, parse_qs
    code = (pasted or "").strip()
    if code.startswith("http"):
        qs = parse_qs(urlparse(code).query)
        if "code" in qs: code = qs["code"][0]
        elif "error" in qs: raise TokenRefreshError(f"Google OAuth error: {qs['error'][0]}")
    if not code:
        raise TokenRefreshError("No code found. Paste the full redirect URL from the browser address bar.")
    client_path = oauth_client_path()
    if not client_path.exists():
        raise OAuthNotConfiguredError(f"OAuth client not found at {client_path}. See docs/OAUTH_SETUP.md.")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), scopes=get_scopes(), redirect_uri=MANUAL_REDIRECT_URI)
    if code_verifier:
        flow.code_verifier = code_verifier
    flow.fetch_token(code=code)
    creds = flow.credentials
    if not creds.refresh_token:
        raise TokenRefreshError("No refresh token returned. Ensure you approved offline access (prompt=consent).")
    return creds.refresh_token

def is_docker() -> bool:
    import os
    return os.getenv("MAILPILOT_IN_DOCKER", "").lower() in ("1", "true", "yes") or os.path.exists("/.dockerenv")

def build_credentials(account_id: str, client_id: str, client_secret: str) -> Credentials:
    """Builds fresh Credentials from stored refresh token (per-account; never shared)."""
    refresh = _load_refresh_token(account_id)
    if not refresh:
        raise TokenRefreshError(f"No stored credentials for account {account_id}. Please connect the account first.")
    creds = Credentials(
        token=None,
        refresh_token=refresh,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=get_scopes(),
    )
    try:
        creds.refresh(Request())
    except Exception as e:
        raise TokenRefreshError(f"Token refresh failed for account {account_id}: {type(e).__name__}") from e
    return creds

def get_client_id_secret() -> tuple[str, str]:
    client_path = oauth_client_path()
    if not client_path.exists():
        raise OAuthNotConfiguredError(f"OAuth client not found at {client_path}. See docs/OAUTH_SETUP.md.")
    data = json.loads(client_path.read_text(encoding="utf-8"))
    info = data.get("installed", data.get("web", {}))
    return info.get("client_id", ""), info.get("client_secret", "")
