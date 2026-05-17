"""Custom exception hierarchy for the Fence application."""


class FenceError(Exception):
    """Base exception for the application."""

    user_visible: bool = False
    error_code: str = "ErrorCodeUnknown"


class FacilityNotFoundError(FenceError):
    """Raised when a facility ID is not found in the registry."""

    user_visible: bool = True
    error_code: str = "ErrorCodeFacilityNotFound"


class ValidationError(FenceError):
    """Raised when request validation fails."""

    user_visible: bool = True
    error_code: str = "VALIDATION_ERROR"


class CalculationError(FenceError):
    """Raised when a calculation strategy fails."""

    user_visible: bool = False
    error_code: str = "ErrorCodeCalculationFailed"


class RepositoryError(FenceError):
    """Raised when a repository operation fails."""

    user_visible: bool = False
    error_code: str = "ErrorCodeRepositoryFailed"


class AnchorError(FenceError):
    """Raised when on-chain anchoring fails."""

    user_visible: bool = False
    error_code: str = "ErrorCodeAnchorFailed"