import math
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Mapping, Tuple

from ..exceptions import (
    ProviderAuthenticationError, ProviderCapabilityError, ProviderCircuitOpenError, ProviderInvalidRequestError,
    ProviderMalformedResponseError, ProviderNotConfiguredError, ProviderRateLimitError,
    ProviderRouteError, ProviderTimeoutError, ProviderTransportError,
    ProviderUnavailableError, StructuredOutputValidationError, ToolCallingProtocolError,
)


class ProviderOperation(str, Enum):
    TEXT = "text"
    STRUCTURED = "structured"
    TOOL_CALLING = "tool_calling"


class ProviderFailureKind(str, Enum):
    AUTHENTICATION = "authentication"
    INVALID_REQUEST = "invalid_request"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    TRANSPORT = "transport"
    UNAVAILABLE = "unavailable"
    MALFORMED_RESPONSE = "malformed_response"
    CAPABILITY = "capability"
    VALIDATION = "validation"
    TOOL_PROTOCOL = "tool_protocol"
    CONFIGURATION = "configuration"
    CIRCUIT_OPEN = "circuit_open"
    UNKNOWN = "unknown"


_DEFAULT_RETRYABLE_FAILURES = (
    ProviderFailureKind.TIMEOUT,
    ProviderFailureKind.TRANSPORT,
    ProviderFailureKind.RATE_LIMITED,
    ProviderFailureKind.UNAVAILABLE,
)


@dataclass(frozen=True)
class RetryPolicy:
    """Immutable, bounded retry configuration; execution is handled by AIService."""

    max_attempts: int = 1
    retryable_failures: Tuple[ProviderFailureKind, ...] = _DEFAULT_RETRYABLE_FAILURES
    base_delay_seconds: float = 0.25
    max_delay_seconds: float = 4.0
    multiplier: float = 2.0
    jitter_ratio: float = 0.0

    def __post_init__(self):
        if (
            isinstance(self.max_attempts, bool)
            or not isinstance(self.max_attempts, int)
            or not 1 <= self.max_attempts <= 10
        ):
            raise ValueError("max_attempts must be an integer between 1 and 10")
        failures = tuple(self.retryable_failures)
        normalized = []
        for failure in failures:
            try:
                normalized.append(
                    failure
                    if isinstance(failure, ProviderFailureKind)
                    else ProviderFailureKind(failure)
                )
            except (TypeError, ValueError) as exc:
                raise ValueError("retryable_failures contains an unknown failure kind") from exc
        if len(set(normalized)) != len(normalized):
            raise ValueError("retryable_failures must not contain duplicates")
        for name, value in (
            ("base_delay_seconds", self.base_delay_seconds),
            ("max_delay_seconds", self.max_delay_seconds),
            ("multiplier", self.multiplier),
            ("jitter_ratio", self.jitter_ratio),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise TypeError("{} must be a finite number".format(name))
        if self.base_delay_seconds < 0:
            raise ValueError("base_delay_seconds must be non-negative")
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds must be at least base_delay_seconds")
        if self.multiplier < 1:
            raise ValueError("multiplier must be at least 1")
        if not 0 <= self.jitter_ratio <= 1:
            raise ValueError("jitter_ratio must be between 0 and 1")
        object.__setattr__(self, "retryable_failures", tuple(normalized))


@dataclass(frozen=True)
class CircuitBreakerPolicy:
    """Opt-in per-provider/operation breaker with one half-open probe at a time."""

    failure_threshold: int = 5
    reset_timeout_seconds: float = 30.0
    failure_kinds: Tuple[ProviderFailureKind, ...] = _DEFAULT_RETRYABLE_FAILURES

    def __post_init__(self):
        if isinstance(self.failure_threshold, bool) or not isinstance(self.failure_threshold, int) or not 1 <= self.failure_threshold <= 1000:
            raise ValueError("failure_threshold must be an integer between 1 and 1000")
        if isinstance(self.reset_timeout_seconds, bool) or not isinstance(self.reset_timeout_seconds, (int, float)) or not math.isfinite(self.reset_timeout_seconds):
            raise TypeError("reset_timeout_seconds must be a finite number")
        if self.reset_timeout_seconds <= 0:
            raise ValueError("reset_timeout_seconds must be greater than zero")
        if isinstance(self.failure_kinds, (str, bytes)):
            raise TypeError("failure_kinds must be a sequence of failure kinds")
        normalized = []
        for failure in tuple(self.failure_kinds):
            try:
                normalized.append(failure if isinstance(failure, ProviderFailureKind) else ProviderFailureKind(failure))
            except (TypeError, ValueError) as exc:
                raise ValueError("failure_kinds contains an unknown failure kind") from exc
        if len(set(normalized)) != len(normalized):
            raise ValueError("failure_kinds must not contain duplicates")
        object.__setattr__(self, "failure_kinds", tuple(normalized))


@dataclass(frozen=True)
class ProviderLifecycleEvent:
    """Safe lifecycle signal; deliberately contains no request or response content."""

    event_type: str
    operation: ProviderOperation
    provider_name: str = None
    attempt: int = None
    duration_seconds: float = None
    failure_kind: ProviderFailureKind = None


@dataclass(frozen=True)
class ProviderRoute:
    operation: ProviderOperation
    provider_names: Tuple[str, ...]
    fallback_enabled: bool = False
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    circuit_breaker: CircuitBreakerPolicy = None

    def __post_init__(self):
        try:
            operation = (
                self.operation
                if isinstance(self.operation, ProviderOperation)
                else ProviderOperation(self.operation)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("operation must be text, structured, or tool_calling") from exc
        if not isinstance(self.retry_policy, RetryPolicy):
            raise TypeError("retry_policy must be a RetryPolicy")
        if self.circuit_breaker is not None and not isinstance(self.circuit_breaker, CircuitBreakerPolicy):
            raise TypeError("circuit_breaker must be a CircuitBreakerPolicy or None")
        if isinstance(self.provider_names, str):
            raise TypeError("provider_names must be a sequence of provider names")
        names = tuple(self.provider_names)
        if not names or any(
            not isinstance(name, str) or not name.strip() or name != name.strip()
            for name in names
        ):
            raise ValueError("provider_names must contain non-empty, trimmed provider names")
        if len(set(names)) != len(names):
            raise ValueError("provider_names must be unique within a route")
        if not isinstance(self.fallback_enabled, bool):
            raise TypeError("fallback_enabled must be a boolean")
        if self.fallback_enabled and len(names) < 2:
            raise ValueError("fallback_enabled requires at least two provider candidates")
        if self.fallback_enabled and self.retry_policy.max_attempts < 2:
            raise ValueError("fallback_enabled requires at least two total attempts")
        if self.fallback_enabled and self.retry_policy.max_attempts > len(names):
            raise ValueError("fallback route attempts cannot exceed the candidate count")
        if not self.fallback_enabled and len(names) != 1:
            raise ValueError("multiple provider candidates require fallback_enabled=True")
        object.__setattr__(self, "operation", operation)
        object.__setattr__(self, "provider_names", names)


class ProviderRouter:
    """Immutable operation-to-route map; no provider selection or calls occur here."""

    def __init__(self, routes):
        if isinstance(routes, (str, bytes)):
            raise TypeError("routes must be a sequence of ProviderRoute instances")
        route_items = tuple(routes)
        if not route_items or any(not isinstance(route, ProviderRoute) for route in route_items):
            raise TypeError("routes must be a non-empty sequence of ProviderRoute instances")
        route_map = {}
        for route in route_items:
            if route.operation in route_map:
                raise ValueError(
                    "only one route may be configured for operation '{}'".format(
                        route.operation.value
                    )
                )
            route_map[route.operation] = route
        self._routes: Mapping[ProviderOperation, ProviderRoute] = MappingProxyType(route_map)

    @property
    def operations(self):
        return tuple(operation.value for operation in self._routes)

    @property
    def routes(self):
        return tuple(self._routes.values())

    def get_route(self, operation):
        try:
            normalized = (
                operation
                if isinstance(operation, ProviderOperation)
                else ProviderOperation(operation)
            )
        except (TypeError, ValueError) as exc:
            raise ProviderRouteError("unknown provider operation {!r}".format(operation)) from exc
        try:
            return self._routes[normalized]
        except KeyError as exc:
            raise ProviderRouteError(
                "no provider route is configured for '{}'".format(normalized.value)
            ) from exc


def classify_provider_failure(error):
    """Normalize known provider/service errors; unknown errors are never retryable by implication."""
    if isinstance(error, ToolCallingProtocolError):
        return ProviderFailureKind.TOOL_PROTOCOL
    if isinstance(error, StructuredOutputValidationError):
        return ProviderFailureKind.VALIDATION
    if isinstance(error, ProviderAuthenticationError):
        return ProviderFailureKind.AUTHENTICATION
    if isinstance(error, ProviderInvalidRequestError):
        return ProviderFailureKind.INVALID_REQUEST
    if isinstance(error, ProviderRateLimitError):
        return ProviderFailureKind.RATE_LIMITED
    if isinstance(error, ProviderTimeoutError):
        return ProviderFailureKind.TIMEOUT
    if isinstance(error, ProviderTransportError):
        return ProviderFailureKind.TRANSPORT
    if isinstance(error, ProviderUnavailableError):
        return ProviderFailureKind.UNAVAILABLE
    if isinstance(error, ProviderMalformedResponseError):
        return ProviderFailureKind.MALFORMED_RESPONSE
    if isinstance(error, ProviderCapabilityError):
        return ProviderFailureKind.CAPABILITY
    if isinstance(error, ProviderNotConfiguredError):
        return ProviderFailureKind.CONFIGURATION
    if isinstance(error, ProviderCircuitOpenError):
        return ProviderFailureKind.CIRCUIT_OPEN
    return ProviderFailureKind.UNKNOWN
