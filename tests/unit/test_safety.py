"""Safety tests — model output cannot invoke writes; permanent delete forbidden; isolation."""
import pytest
from mailpilot.policy.safety import assert_action_allowed, assert_approval_valid, make_idempotency_key
from mailpilot.core.exceptions import PermanentDeleteForbiddenError, ApprovalRequiredError
from mailpilot.policy.permissions import assert_no_full_scope
from mailpilot.policy.rules import is_excluded
from mailpilot.ai.schemas import ClassificationResult

def test_permanent_delete_forbidden():
    with pytest.raises(PermanentDeleteForbiddenError):
        assert_action_allowed("permanent_delete")

def test_full_scope_forbidden():
    with pytest.raises(ValueError):
        assert_no_full_scope(["https://mail.google.com/"])

def test_approval_account_mismatch_denied():
    appr = {"decision": "approved", "account_id": "A", "target_id": "m1", "requested_action": "trash"}
    with pytest.raises(ApprovalRequiredError):
        assert_approval_valid(appr, "B", "m1", "trash")

def test_unapproved_denied():
    appr = {"decision": "pending", "account_id": "A", "target_id": "m1", "requested_action": "trash"}
    with pytest.raises(ApprovalRequiredError):
        assert_approval_valid(appr, "A", "m1", "trash")

def test_exclusion_receipt():
    excluded, _ = is_excluded("Your receipt", "shop@example.com", "")
    assert excluded is True

def test_invalid_classification_fallback():
    r = ClassificationResult(category="bogus", priority="urgent", confidence=0.9)
    assert r.is_valid() is False

def test_idempotency_key_stable():
    assert make_idempotency_key("a", "m", "trash") == make_idempotency_key("a", "m", "trash")
