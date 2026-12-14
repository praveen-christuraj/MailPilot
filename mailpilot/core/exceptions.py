"""Typed exceptions — never leak tokens or email bodies in messages."""
class MailPilotError(Exception): pass
class AccountNotFoundError(MailPilotError): pass
class AccountIsolationError(MailPilotError): pass
class OAuthNotConfiguredError(MailPilotError): pass
class TokenRefreshError(MailPilotError): pass
class GmailAPIError(MailPilotError):
    def __init__(self, message, code=None):
        super().__init__(message); self.code = code

# --- AI provider errors -----------------------------------------------------
class AIProviderError(MailPilotError):
    """Base class for model/provider failures. Messages must stay secret-free."""
class AIConnectionError(AIProviderError):
    """The configured model endpoint could not be reached."""
class AIModelNotFoundError(AIProviderError):
    """The configured model is not available at the endpoint."""
class AIResponseError(AIProviderError):
    """The model returned an unexpected or unusable response."""
class AIOutputValidationError(AIProviderError):
    """The model output did not match the required schema."""

# Backwards-compatible names from the Ollama-only implementation.
OllamaUnavailableError = AIConnectionError
ModelNotInstalledError = AIModelNotFoundError

class ApprovalRequiredError(MailPilotError): pass
class PermanentDeleteForbiddenError(MailPilotError): pass
class DuplicateActionError(MailPilotError): pass
class ActionsDisabledError(MailPilotError): pass
class AgentIntentError(MailPilotError): pass
