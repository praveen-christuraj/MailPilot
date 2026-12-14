"""Gmail service factory — one service object per account. Never reuse across accounts.
Includes retry/backoff for transient API failures and rate-limit (429/5xx) handling."""
from __future__ import annotations
import logging, time
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from mailpilot.gmail.auth import build_credentials, get_client_id_secret
from mailpilot.core.exceptions import GmailAPIError

log = logging.getLogger(__name__)

def build_gmail_service(account_id: str):
    client_id, client_secret = get_client_id_secret()
    creds = build_credentials(account_id, client_id, client_secret)
    return build("gmail", "v1", credentials=creds, cache_discovery=False)

def execute_with_retry(request, max_retries: int = 3, base_delay: float = 1.0):
    """Executes a Gmail API request with exponential backoff on 429/5xx. Re-raises as GmailAPIError."""
    delay = base_delay
    for attempt in range(max_retries + 1):
        try:
            return request.execute()
        except HttpError as e:
            status = getattr(e.resp, "status", None)
            if status in (429, 500, 502, 503, 504) and attempt < max_retries:
                log.warning("Gmail API %s — retry %d/%d in %.1fs", status, attempt + 1, max_retries, delay)
                time.sleep(delay); delay *= 2; continue
            raise GmailAPIError(f"Gmail API error {status}: {e.reason}", code=status) from e
