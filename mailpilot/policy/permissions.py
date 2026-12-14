"""OAuth scope policy. Phase 1 = readonly only. Never request full-mail scope."""
from mailpilot.core.exceptions import ApprovalRequiredError

READONLY_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
MODIFY_SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]       # label/archive/trash (Phase 4, opt-in)
COMPOSE_SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]     # drafts (Phase 4, opt-in)
SEND_SCOPES = ["https://www.googleapis.com/auth/gmail.send"]           # send (Phase 4, separate approval)
FULL_MAIL_SCOPE = "https://mail.google.com/"  # FORBIDDEN — never request.

PHASE_SCOPES = {
    "readonly": READONLY_SCOPES,
    "modify": READONLY_SCOPES + MODIFY_SCOPES,
    "compose": READONLY_SCOPES + MODIFY_SCOPES + COMPOSE_SCOPES,
    "send": READONLY_SCOPES + MODIFY_SCOPES + COMPOSE_SCOPES + SEND_SCOPES,
}
ACTION_PHASE = {
    "trash": "modify", "archive": "modify", "add_label": "modify", "remove_label": "modify",
    "create_draft": "compose", "send": "send",
}

def scopes_for_phase(phase: str) -> list[str]:
    scopes = PHASE_SCOPES.get(phase, READONLY_SCOPES)
    assert FULL_MAIL_SCOPE not in scopes, "Full-mail scope must never be requested"
    return scopes

def assert_no_full_scope(scopes: list[str]) -> None:
    if FULL_MAIL_SCOPE in scopes:
        raise ValueError("Permanent-delete scope is forbidden and must never be requested.")

def assert_action_scope(action: str, phase: str) -> None:
    """Fail closed if a write action is invoked under an insufficient OAuth scope phase."""
    required = ACTION_PHASE.get(action)
    if required is None:
        raise ApprovalRequiredError(f"No OAuth scope mapping for action '{action}'.")
    phase_order = {"readonly": 0, "modify": 1, "compose": 2, "send": 3}
    if phase not in phase_order or phase_order[phase] < phase_order[required]:
        raise ApprovalRequiredError(f"Action '{action}' requires GMAIL_SCOPE_PHASE={required} or higher; current phase is '{phase}'.")
