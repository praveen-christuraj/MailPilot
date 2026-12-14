"""Approval workflow — the ONLY UI/service path to Gmail writes. Dry-run by default."""
from __future__ import annotations
import logging
from datetime import datetime, timezone
from mailpilot.policy.safety import (
    assert_action_allowed, make_idempotency_key, assert_approval_valid, assert_actions_enabled,
)
from mailpilot.policy.permissions import assert_action_scope
from mailpilot.storage.repositories import ApprovalRepository, ActionLogRepository, CleanupRepository
from mailpilot.core.exceptions import DuplicateActionError
from mailpilot.gmail import label_service
from mailpilot.gmail.message_service import get_metadata
from config.settings import ACTIONS_ENABLED, MAX_ACTIONS_PER_DAY, GMAIL_SCOPE_PHASE

log = logging.getLogger(__name__)

def request_approval(account_id: str, target_id: str, action: str, item_type: str = "message") -> int:
    """Create one durable approval per account/target/action; reuse it for dry-run then execution."""
    assert_action_allowed(action)
    key = make_idempotency_key(account_id, target_id, action)
    repo = ApprovalRepository()
    existing = repo.get_by_idempotency_key(key)
    if existing:
        if existing["decision"] == "rejected":
            raise DuplicateActionError("This action was previously rejected for this message; no new approval was created.")
        return int(existing["id"])
    return repo.create(account_id, item_type, target_id, action, key)

def decide_approval(approval_id: int, decision: str, user_note: str = "") -> None:
    if decision not in {"approved", "rejected"}:
        raise ValueError("Approval decision must be 'approved' or 'rejected'.")
    ApprovalRepository().decide(approval_id, decision, user_note)

def execute_approved_action(approval_id: int, dry_run: bool = True) -> dict:
    """Execute an approved trash/archive operation; account, target, scope, and kill-switch are checked."""
    approval = ApprovalRepository().get(approval_id)
    if not approval:
        raise ValueError(f"Approval {approval_id} not found")
    action = approval["requested_action"]
    account_id = approval["account_id"]
    target_id = approval["target_id"]
    assert_action_allowed(action)
    assert_approval_valid(approval, account_id, target_id, action)
    if dry_run:
        ActionLogRepository().log(account_id, target_id, action, True, "dry_run: no Gmail change made")
        return {"dry_run": True, "action": action, "target": target_id, "result": "preview only — no change made"}

    assert_actions_enabled(ACTIONS_ENABLED)
    assert_action_scope(action, GMAIL_SCOPE_PHASE)
    logs = ActionLogRepository().list_for_account(account_id, 500)
    # Conservative daily cap (rather than a batch-run cap; the current UI executes one
    # individually approved item at a time). SQLite timestamps are UTC.
    today_utc = datetime.now(timezone.utc).date().isoformat()
    real_successes_today = sum(
        1 for entry in logs
        if entry["dry_run"] == 0
        and entry["result"] == "success"
        and str(entry["created_at"]).startswith(today_utc)
    )
    if real_successes_today >= MAX_ACTIONS_PER_DAY:
        raise ValueError(f"Daily action limit reached ({MAX_ACTIONS_PER_DAY} per account, UTC). Review the action log before continuing.")
    if any(
        entry["target_id"] == target_id and entry["action"] == action
        and entry["result"] == "success" and entry["dry_run"] == 0
        for entry in logs
    ):
        raise DuplicateActionError("Already executed successfully — blocked.")

    try:
        # Re-fetch metadata immediately before writing to verify the target still exists
        # in this account. Full bodies are never fetched or logged here.
        current = get_metadata(account_id, target_id)
        if current.gmail_message_id != target_id:
            raise ValueError("Current Gmail target does not match the approved message ID.")
        if action == "trash":
            label_service.trash_message(account_id, target_id)
        elif action == "archive":
            label_service.archive_message(account_id, target_id)
        else:
            raise ValueError(f"Executor does not support '{action}' yet (label/draft/send need separate tested flows).")
        ActionLogRepository().log(account_id, target_id, action, False, "success")
        if action == "trash":
            CleanupRepository().set_status(account_id, target_id, "trashed")
        return {"dry_run": False, "action": action, "target": target_id, "result": "success"}
    except Exception as e:
        ActionLogRepository().log(account_id, target_id, action, False, f"failed: {type(e).__name__}", type(e).__name__)
        raise
