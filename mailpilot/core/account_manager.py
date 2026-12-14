"""Account manager — multi-account lifecycle, display names, disconnect."""
from __future__ import annotations
from mailpilot.storage.repositories import AccountRepository
from mailpilot.gmail.auth import delete_stored_credentials

class AccountManager:
    def __init__(self):
        self.repo = AccountRepository()
    def list_accounts(self): return self.repo.list_all()
    def get(self, account_id: str): return self.repo.get(account_id)
    def register(self, email: str, display_name: str):
        existing = self.repo.get_by_email(email)
        if existing:
            self.repo.update_display_name(existing.id, display_name)
            return self.repo.get(existing.id)
        return self.repo.create(email, display_name)
    def set_status(self, account_id: str, status: str, error: str = None):
        self.repo.update_status(account_id, status, error)
    def disconnect(self, account_id: str) -> None:
        """Remove credential reference + mark disconnected. Local cached rows are kept until user clears data."""
        delete_stored_credentials(account_id)
        self.repo.update_status(account_id, "disconnected")
    def remove(self, account_id: str) -> None:
        delete_stored_credentials(account_id)
        self.repo.delete(account_id)
