"""Explicit UEIF API compatibility negotiation and deprecation policy.

Version negotiation is metadata-only: it never loads, imports, installs, or invokes
an adapter. Stable API versions use MAJOR.MINOR.PATCH without prerelease suffixes.
"""
import re
from dataclasses import dataclass


UEIF_API_VERSION = "1.0.0"
_VERSION_RE = re.compile(r"^(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)$")


@dataclass(frozen=True, order=True)
class ApiVersion:
    """A stable semantic API version."""

    major: int
    minor: int
    patch: int

    def __post_init__(self):
        for name in ("major", "minor", "patch"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("{} must be a non-negative integer".format(name))

    @classmethod
    def parse(cls, value):
        """Parse a strict MAJOR.MINOR.PATCH version string."""
        if isinstance(value, cls):
            return value
        if not isinstance(value, str):
            raise TypeError("API version must be a string or ApiVersion")
        match = _VERSION_RE.fullmatch(value.strip())
        if match is None:
            raise ValueError("API version must use MAJOR.MINOR.PATCH")
        return cls(*(int(part) for part in match.groups()))

    def __str__(self):
        return "{}.{}.{}".format(self.major, self.minor, self.patch)


@dataclass(frozen=True)
class ApiCompatibilityResult:
    """Deterministic result of checking one host version against an adapter range."""

    host_version: ApiVersion
    minimum_version: ApiVersion
    maximum_version: ApiVersion
    compatible: bool
    reason: str

    def as_dict(self):
        return {
            "host_version": str(self.host_version),
            "minimum_version": str(self.minimum_version),
            "maximum_version": str(self.maximum_version),
            "compatible": self.compatible,
            "reason": self.reason,
        }


def negotiate_api_compatibility(host_version, minimum_version, maximum_version):
    """Check whether a host API version is within an adapter's inclusive range.

    Ranges must be ordered and confined to one major API line. The host must use
    that same major line. No adapter code is executed by this function.
    """
    host = ApiVersion.parse(host_version)
    minimum = ApiVersion.parse(minimum_version)
    maximum = ApiVersion.parse(maximum_version)
    if minimum > maximum:
        raise ValueError("minimum_version must not exceed maximum_version")
    if minimum.major != maximum.major:
        raise ValueError("adapter compatibility range must stay within one major version")
    if host.major != minimum.major:
        return ApiCompatibilityResult(
            host, minimum, maximum, False,
            "host and adapter compatibility range use different major API versions",
        )
    if host < minimum:
        return ApiCompatibilityResult(
            host, minimum, maximum, False, "host API version is below adapter minimum",
        )
    if host > maximum:
        return ApiCompatibilityResult(
            host, minimum, maximum, False, "host API version exceeds adapter maximum",
        )
    return ApiCompatibilityResult(
        host, minimum, maximum, True, "host API version is within adapter range",
    )


@dataclass(frozen=True)
class DeprecationNotice:
    """A machine-readable deprecation schedule for a public symbol or behavior."""

    symbol: str
    deprecated_in: ApiVersion
    removal_in: ApiVersion
    replacement: str = ""

    def __post_init__(self):
        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        object.__setattr__(self, "symbol", self.symbol.strip())
        deprecated = ApiVersion.parse(self.deprecated_in)
        removal = ApiVersion.parse(self.removal_in)
        if removal <= deprecated:
            raise ValueError("removal_in must be later than deprecated_in")
        if removal.major != deprecated.major:
            raise ValueError("deprecation schedule must stay within one major version")
        object.__setattr__(self, "deprecated_in", deprecated)
        object.__setattr__(self, "removal_in", removal)
        if not isinstance(self.replacement, str):
            raise TypeError("replacement must be a string")
        object.__setattr__(self, "replacement", self.replacement.strip())


@dataclass(frozen=True)
class DeprecationState:
    """The lifecycle state of a deprecation notice at one API version."""

    symbol: str
    current_version: ApiVersion
    status: str
    deprecated_in: ApiVersion
    removal_in: ApiVersion
    replacement: str

    def as_dict(self):
        return {
            "symbol": self.symbol,
            "current_version": str(self.current_version),
            "status": self.status,
            "deprecated_in": str(self.deprecated_in),
            "removal_in": str(self.removal_in),
            "replacement": self.replacement,
        }


def evaluate_deprecation(notice, current_version):
    """Return active, deprecated, or removal_due without changing the symbol."""
    if not isinstance(notice, DeprecationNotice):
        raise TypeError("notice must be a DeprecationNotice")
    current = ApiVersion.parse(current_version)
    if current < notice.deprecated_in:
        status = "active"
    elif current < notice.removal_in:
        status = "deprecated"
    else:
        status = "removal_due"
    return DeprecationState(
        notice.symbol, current, status, notice.deprecated_in,
        notice.removal_in, notice.replacement,
    )


__all__ = [
    "UEIF_API_VERSION",
    "ApiVersion",
    "ApiCompatibilityResult",
    "negotiate_api_compatibility",
    "DeprecationNotice",
    "DeprecationState",
    "evaluate_deprecation",
]
