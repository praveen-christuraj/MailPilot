"""Deterministic safety enforcement — code, not prompts, decides what is allowed."""
from __future__ import annotations
import hashlib
from mailpilot.core.exceptions import PermanentDeleteForbiddenError, ApprovalRequiredError, DuplicateActionError, ActionsDisabledError

FORBIDDEN_ACTIONS = {"permanent_delete", "delete", "empty_trash", "delete_all"}
ALLOWED_WRITE_ACTIONS = {"trash", "archive", "add_label", "remove_label", "create_draft", "send"}

def assert_action_allowed(action: str) -> None:
    if action in FORBIDDEN_ACTIONS or action == "permanent_delete":
        raise PermanentDeleteForbiddenError(f"Action '{action}' is permanently forbidden. Use Trash + manual empty in Gmail only.")
    if action not in ALLOWED_WRITE_ACTIONS:
        raise ApprovalRequiredError(f"Unknown write action '{action}' — denied by policy.")

def make_idempotency_key(account_id: str, target_id: str, action: str) -> str:
    return hashlib.sha256(f"{account_id}:{target_id}:{action}".encode()).hexdigest()[:32]

def assert_approval_valid(approval: dict, account_id: str, target_id: str, action: str) -> None:
    """Approval must exist, be approved, and match account+target+action exactly."""
    if not approval:
        raise ApprovalRequiredError("No approval record found — write denied.")
    if approval["decision"] != "approved":
        raise ApprovalRequiredError(f"Approval decision is '{approval['decision']}' — write denied.")
    if approval["account_id"] != account_id:
        raise ApprovalRequiredError("Approval belongs to a different account — write denied (isolation).")
    if approval["target_id"] != target_id:
        raise ApprovalRequiredError("Approval target mismatch — write denied.")
    if approval["requested_action"] != action:
        raise ApprovalRequiredError("Approval action mismatch — write denied.")

def assert_not_already_executed(existing_log_result: str | None) -> None:
    if existing_log_result == "success":
        raise DuplicateActionError("This action already succeeded — duplicate execution blocked (idempotency).")

def assert_actions_enabled(enabled: bool) -> None:
    if not enabled:
        raise ActionsDisabledError("Global actions kill-switch is OFF. Enable in Settings after testing approval workflow.")
