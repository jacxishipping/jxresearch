"""Custom exception hierarchy for JX Research Engine."""


class JXResearchError(Exception):
    """Base exception for all domain errors."""


class SecurityViolationError(JXResearchError):
    """Raised when SSRF, URL policy, or untrusted input boundary is violated."""


class ApprovalRequiredError(JXResearchError):
    """Raised when an operation requires explicit human approval before proceeding."""


class ProviderUnavailableError(JXResearchError):
    """Raised when an AI or collection provider fails or is unconfigured."""


class BudgetExceededError(JXResearchError):
    """Raised when a campaign or agent exceeds its token, crawl, or cost budget."""


class ValidationError(JXResearchError):
    """Raised on domain validation failures."""
