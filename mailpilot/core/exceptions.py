"""Typed exceptions — never leak tokens or email bodies in messages."""
class MailPilotError(Exception): pass
class AccountNotFoundError(MailPilotError): pass
class AccountIsolationError(MailPilotError): pass
class OAuthNotConfiguredError(MailPilotError): pass
class TokenRefreshError(MailPilotError): pass
class GmailAPIError(MailPilotError):
    def __init__(self, message, code=None):
        super().__init__(message); self.code = code
class OllamaUnavailableError(MailPilotError): pass
class ModelNotInstalledError(MailPilotError): pass
class AIOutputValidationError(MailPilotError): pass
class ApprovalRequiredError(MailPilotError): pass
class PermanentDeleteForbiddenError(MailPilotError): pass
class DuplicateActionError(MailPilotError): pass
class ActionsDisabledError(MailPilotError): pass
