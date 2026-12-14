"""Reply-draft save workflow. Requires approval + compose scope + kill-switch. Never auto-sends."""
from __future__ import annotations
from mailpilot.policy.safety import assert_approval_valid, assert_actions_enabled
from mailpilot.policy.permissions import assert_action_scope
from mailpilot.storage.repositories import ApprovalRepository, ActionLogRepository
from mailpilot.gmail import label_service
from config.settings import ACTIONS_ENABLED, GMAIL_SCOPE_PHASE

def build_rfc822(to_addr: str, subject: str, body: str) -> str:
    """Build a safe plain-text RFC822 draft without permitting header-line injection."""
    from email.message import EmailMessage

    recipient = (to_addr or "").strip()
    if not recipient:
        raise ValueError("A recipient is required to save a Gmail draft.")
    if any(character in recipient or character in (subject or "") for character in ("\\r", "\\n")):
        raise ValueError("Recipient and subject must not contain line breaks.")
    subj = (subject or "").strip()
    if not subj.lower().startswith("re:"):
        subj = f"Re: {subj}" if subj else "Re:"
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subj
    message.set_content(body or "")
    return message.as_string()

def save_draft_with_approval(approval_id: int, to_addr: str, subject: str, body: str, dry_run: bool = True) -> dict:
    approval = ApprovalRepository().get(approval_id)
    if not approval:
        raise ValueError(f"Approval {approval_id} not found")
    if approval["requested_action"] != "create_draft":
        raise ValueError("This approval does not authorize creating a draft.")
    assert_approval_valid(approval, approval["account_id"], approval["target_id"], "create_draft")
    account_id = approval["account_id"]
    target_id = approval["target_id"]
    if dry_run:
        ActionLogRepository().log(account_id, target_id, "create_draft", True, "dry_run: draft not saved to Gmail")
        return {"dry_run": True, "result": "preview only — draft NOT saved to Gmail"}
    assert_actions_enabled(ACTIONS_ENABLED)
    assert_action_scope("create_draft", GMAIL_SCOPE_PHASE)
    logs = ActionLogRepository().list_for_account(account_id, 500)
    if any(e["target_id"] == target_id and e["action"] == "create_draft" and e["dry_run"] == 0 and e["result"] == "success" for e in logs):
        raise ValueError("A draft was already created for this approved message; duplicate blocked.")
    try:
        raw = build_rfc822(to_addr, subject, body)
        result = label_service.create_draft(account_id, raw)
        ActionLogRepository().log(account_id, target_id, "create_draft", False, "success")
        return {"dry_run": False, "gmail_draft_id": result.get("id"), "result": "saved to Gmail Drafts (not sent)"}
    except Exception as e:
        ActionLogRepository().log(account_id, target_id, "create_draft", False, f"failed: {type(e).__name__}", type(e).__name__)
        raise
