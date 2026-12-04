class PurpleIdiotError(Exception):
    pass


class DuplicateModuleError(PurpleIdiotError):
    pass


class DuplicateProviderError(PurpleIdiotError):
    pass


class ModuleNotFoundError(PurpleIdiotError, KeyError):
    pass


class MissingModuleDependencyError(PurpleIdiotError):
    pass


class CircularModuleDependencyError(PurpleIdiotError):
    pass


class ProviderNotFoundError(PurpleIdiotError, KeyError):
    pass


class ProviderNotConfiguredError(PurpleIdiotError):
    pass


class ProviderCapabilityError(PurpleIdiotError):
    pass


class ProviderRouteError(ProviderNotConfiguredError):
    pass


class ProviderRequestError(PurpleIdiotError):
    pass


class ProviderCircuitOpenError(ProviderRequestError):
    """Raised when a configured provider circuit is open or its probe is busy."""



class StructuredOutputError(PurpleIdiotError):
    pass


class StructuredOutputValidationError(StructuredOutputError, ValueError):
    pass


class ToolCallingProtocolError(ProviderRequestError):
    pass


class AgentError(PurpleIdiotError):
    pass


class AgentProtocolError(AgentError):
    pass


class AgentToolError(AgentError):
    pass


class AgentStepLimitError(AgentError):
    pass


class RuntimeErrorBase(PurpleIdiotError):
    pass


class RuntimeStateError(RuntimeErrorBase):
    pass


class RuntimeStartError(RuntimeErrorBase):
    def __init__(self, message, cleanup_errors=()):
        self.cleanup_errors = tuple(cleanup_errors)
        super().__init__(message)


class RuntimeShutdownError(RuntimeErrorBase):
    def __init__(self, errors):
        self.errors = tuple(errors)
        super().__init__("{} runtime shutdown operation(s) failed".format(len(self.errors)))


class ProviderFailureError(ProviderRequestError):
    """Base class for provider failures with a stable classification."""

    failure_kind = "unknown"

    def __init__(self, message, *, status_code=None):
        self.status_code = status_code
        super().__init__(message)

class ProviderAuthenticationError(ProviderFailureError):
    """A provider failure in the authentication category."""

    failure_kind = "authentication"
class ProviderInvalidRequestError(ProviderFailureError):
    """A provider failure in the invalidrequest category."""

    failure_kind = "invalid_request"
class ProviderRateLimitError(ProviderFailureError):
    """A provider failure in the ratelimit category."""

    failure_kind = "rate_limited"
class ProviderTimeoutError(ProviderFailureError):
    """A provider failure in the timeout category."""

    failure_kind = "timeout"
class ProviderTransportError(ProviderFailureError):
    """A provider failure in the transport category."""

    failure_kind = "transport"
class ProviderUnavailableError(ProviderFailureError):
    """A provider failure in the unavailable category."""

    failure_kind = "unavailable"
class ProviderMalformedResponseError(ProviderFailureError):
    """A provider failure in the malformedresponse category."""

    failure_kind = "malformed_response"

def provider_http_error(status_code, subject="AI provider"):
    """Create a safe typed failure from an HTTP status without exposing its body."""
    message = "{} returned HTTP {}".format(subject, status_code)
    error_type = ProviderInvalidRequestError
    if status_code in (401, 403):
        error_type = ProviderAuthenticationError
    elif status_code == 429:
        error_type = ProviderRateLimitError
    elif status_code in (408, 504):
        error_type = ProviderTimeoutError
    elif 500 <= status_code <= 599:
        error_type = ProviderUnavailableError
    return error_type(message, status_code=status_code)

def provider_connection_error(error, subject="AI provider"):
    """Classify transport failures without exposing low-level exception details."""
    import socket
    reason = getattr(error, "reason", None)
    if isinstance(error, (TimeoutError, socket.timeout)) or isinstance(reason, (TimeoutError, socket.timeout)):
        return ProviderTimeoutError("{} request timed out".format(subject))
    return ProviderTransportError("{} connection failed".format(subject))


class AssetStorageError(PurpleIdiotError):
    """Base class for media asset storage failures."""


class AssetStorageKeyError(AssetStorageError, ValueError):
    """Raised when a storage key is invalid or escapes its configured scope."""


class AssetStorageNotFoundError(AssetStorageError):
    """Raised when a requested stored asset object does not exist."""


class AssetStorageAlreadyExistsError(AssetStorageError):
    """Raised when a storage object key collides with an existing object."""


class RenderError(PurpleIdiotError):
    """Base class for rendering workflow failures."""


class RenderSubmissionError(RenderError):
    """Raised when a render request cannot be safely submitted."""

    def __init__(self, message, issues=()):
        self.issues = tuple(issues)
        super().__init__(message)


class RenderLifecycleError(RenderError):
    """Raised when a render backend violates the normalized job lifecycle."""


class RenderJobNotFoundError(RenderError):
    """Raised when a render job ID is not registered with the coordinator."""


class FRSBackendNotConfiguredError(PurpleIdiotError):
    """Raised when no FRS execution backend has been configured."""


class FRSStateError(PurpleIdiotError):
    """Raised when an FRS operation is invalid for the current state."""
