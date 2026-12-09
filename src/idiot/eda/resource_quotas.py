"""Host-owned resource quota contracts for UEIF.

These immutable contracts evaluate host-measured resource usage. They do not
launch, monitor, limit or terminate processes; enforcement belongs to the host.
"""
import hashlib
import json
from dataclasses import dataclass


RESOURCE_QUOTA_SCHEMA_VERSION = "1.0"


def _integer(value, field, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError("{} must be an integer >= {}".format(field, minimum))
    return value


@dataclass(frozen=True)
class ResourceQuota:
    """Finite host-configured ceilings for one execution policy."""

    wall_time_seconds: int
    memory_bytes: int
    disk_bytes: int
    output_bytes: int
    concurrency: int
    cancellation_grace_seconds: int
    schema_version: str = RESOURCE_QUOTA_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != RESOURCE_QUOTA_SCHEMA_VERSION:
            raise ValueError("unsupported resource quota schema_version")
        for name in (
            "wall_time_seconds", "memory_bytes", "disk_bytes",
            "output_bytes", "concurrency",
        ):
            object.__setattr__(self, name, _integer(getattr(self, name), name, 1))
        object.__setattr__(
            self, "cancellation_grace_seconds",
            _integer(self.cancellation_grace_seconds, "cancellation_grace_seconds", 0),
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "wall_time_seconds": self.wall_time_seconds,
            "memory_bytes": self.memory_bytes,
            "disk_bytes": self.disk_bytes,
            "output_bytes": self.output_bytes,
            "concurrency": self.concurrency,
            "cancellation_grace_seconds": self.cancellation_grace_seconds,
        }

    def digest(self):
        """Return a stable SHA-256 digest of the canonical quota configuration."""
        canonical = json.dumps(
            self.as_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("ascii")
        return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True)
class ResourceUsage:
    """Host-measured usage snapshot; active_jobs is projected after admission."""

    elapsed_seconds: int
    memory_bytes: int
    disk_bytes: int
    output_bytes: int
    active_jobs: int
    cancellation_requested: bool = False
    cancellation_elapsed_seconds: object = None

    def __post_init__(self):
        for name in (
            "elapsed_seconds", "memory_bytes", "disk_bytes",
            "output_bytes", "active_jobs",
        ):
            object.__setattr__(self, name, _integer(getattr(self, name), name, 0))
        if not isinstance(self.cancellation_requested, bool):
            raise TypeError("cancellation_requested must be a boolean")
        elapsed = self.cancellation_elapsed_seconds
        if self.cancellation_requested:
            if elapsed is None:
                raise ValueError(
                    "cancellation_elapsed_seconds is required after cancellation is requested"
                )
            object.__setattr__(
                self, "cancellation_elapsed_seconds",
                _integer(elapsed, "cancellation_elapsed_seconds", 0),
            )
        elif elapsed is not None:
            raise ValueError(
                "cancellation_elapsed_seconds requires cancellation_requested=True"
            )

    def as_dict(self):
        return {
            "elapsed_seconds": self.elapsed_seconds,
            "memory_bytes": self.memory_bytes,
            "disk_bytes": self.disk_bytes,
            "output_bytes": self.output_bytes,
            "active_jobs": self.active_jobs,
            "cancellation_requested": self.cancellation_requested,
            "cancellation_elapsed_seconds": self.cancellation_elapsed_seconds,
        }


@dataclass(frozen=True)
class ResourceQuotaDecision:
    """Deterministic quota evaluation for one host usage snapshot."""

    quota_digest: str
    exceeded_limits: tuple
    terminate_execution: bool

    def __post_init__(self):
        if (
            not isinstance(self.quota_digest, str)
            or len(self.quota_digest) != 64
            or any(char not in "0123456789abcdef" for char in self.quota_digest)
        ):
            raise ValueError("quota_digest must be a lowercase SHA-256 digest")
        limits = tuple(self.exceeded_limits)
        allowed = {
            "wall_time_seconds", "memory_bytes", "disk_bytes",
            "output_bytes", "concurrency", "cancellation_grace_seconds",
        }
        if any(item not in allowed for item in limits):
            raise ValueError("unsupported exceeded limit")
        if len(limits) != len(set(limits)):
            raise ValueError("exceeded_limits must not contain duplicates")
        object.__setattr__(self, "exceeded_limits", limits)
        if not isinstance(self.terminate_execution, bool):
            raise TypeError("terminate_execution must be a boolean")
        expected_termination = any(
            item != "concurrency" for item in limits
        )
        if self.terminate_execution != expected_termination:
            raise ValueError("terminate_execution does not match exceeded limits")

    @property
    def within_limits(self):
        return not self.exceeded_limits

    @property
    def admission_allowed(self):
        return "concurrency" not in self.exceeded_limits

    def as_dict(self):
        return {
            "quota_digest": self.quota_digest,
            "within_limits": self.within_limits,
            "admission_allowed": self.admission_allowed,
            "exceeded_limits": list(self.exceeded_limits),
            "terminate_execution": self.terminate_execution,
        }


def evaluate_resource_quota(quota, usage):
    """Compare a host-measured snapshot to its quota; never enforce it directly.

    Equality with a configured ceiling is allowed. active_jobs must include the
    candidate job when evaluating admission. Concurrency excess denies admission
    but does not by itself imply that already-running jobs should be terminated.
    Any exceeded execution-consumption or cancellation-grace limit requests
    host-side termination.
    """
    if not isinstance(quota, ResourceQuota):
        raise TypeError("quota must be a ResourceQuota")
    if not isinstance(usage, ResourceUsage):
        raise TypeError("usage must be a ResourceUsage")

    exceeded = []
    comparisons = (
        ("wall_time_seconds", usage.elapsed_seconds, quota.wall_time_seconds),
        ("memory_bytes", usage.memory_bytes, quota.memory_bytes),
        ("disk_bytes", usage.disk_bytes, quota.disk_bytes),
        ("output_bytes", usage.output_bytes, quota.output_bytes),
        ("concurrency", usage.active_jobs, quota.concurrency),
    )
    for name, actual, limit in comparisons:
        if actual > limit:
            exceeded.append(name)
    if (
        usage.cancellation_requested
        and usage.cancellation_elapsed_seconds > quota.cancellation_grace_seconds
    ):
        exceeded.append("cancellation_grace_seconds")

    exceeded = tuple(exceeded)
    return ResourceQuotaDecision(
        quota_digest=quota.digest(),
        exceeded_limits=exceeded,
        terminate_execution=any(name != "concurrency" for name in exceeded),
    )


__all__ = [
    "RESOURCE_QUOTA_SCHEMA_VERSION",
    "ResourceQuota",
    "ResourceUsage",
    "ResourceQuotaDecision",
    "evaluate_resource_quota",
]
