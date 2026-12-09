"""Dependency-light idempotency, retry and interrupted-job recovery contracts.

The host owns durable transactions, dispatch, scheduling and provider polling.
This module makes decisions from explicit inputs and performs no external work.
"""
import hashlib
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol, runtime_checkable

from .contracts import _digest, _text
from .jobs import EDAJob, TERMINAL_JOB_STATES, normalize_adapter_error, transition_job


RECOVERY_SCHEMA_VERSION = "1.0"
_IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,255}$")
_ERROR_CODE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_IDEMPOTENCY_STATES = frozenset((
    "reserved", "dispatched", "indeterminate", "completed", "failed",
))
_PROVIDER_STATES = frozenset((
    "queued", "running", "cancel_requested", "succeeded", "failed", "cancelled", "unknown",
))


def _parse_timestamp(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty ISO-8601 timestamp".format(field))
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return parsed.astimezone(timezone.utc)


def _key_digest(value):
    if not isinstance(value, str) or not _IDEMPOTENCY_KEY.fullmatch(value):
        raise ValueError("idempotency_key must be 1–256 safe ASCII characters")
    return hashlib.sha256(value.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class IdempotencyRecord:
    """Immutable binding from a key digest and request digest to one job."""

    key_digest: str
    request_digest: str
    adapter_id: str
    job_id: str
    created_at: str
    state: str = "reserved"
    schema_version: str = RECOVERY_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != RECOVERY_SCHEMA_VERSION:
            raise ValueError("unsupported recovery schema_version")
        if not isinstance(self.key_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", self.key_digest):
            raise ValueError("key_digest must be a lowercase SHA-256 digest")
        _digest(self.request_digest, "request_digest")
        object.__setattr__(self, "adapter_id", _text(self.adapter_id, "adapter_id"))
        object.__setattr__(self, "job_id", _text(self.job_id, "job_id"))
        _parse_timestamp(self.created_at, "created_at")
        if self.state not in _IDEMPOTENCY_STATES:
            raise ValueError("unsupported idempotency state")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "key_digest": self.key_digest,
            "request_digest": self.request_digest,
            "adapter_id": self.adapter_id,
            "job_id": self.job_id,
            "created_at": self.created_at,
            "state": self.state,
        }


@dataclass(frozen=True)
class IdempotencyDecision:
    """Result of an atomic claim; only 'execute' authorizes first dispatch."""

    record: IdempotencyRecord
    action: str

    def __post_init__(self):
        if not isinstance(self.record, IdempotencyRecord):
            raise TypeError("record must be an IdempotencyRecord")
        if self.action not in ("execute", "reuse_existing", "reconcile_existing"):
            raise ValueError("unsupported idempotency action")


class IdempotencyConflictError(ValueError):
    """Raised when a key is reused for a different request payload."""


class IdempotencyCapacityError(RuntimeError):
    """Raised when a bounded ledger is full; existing claims are never evicted."""


@runtime_checkable
class IdempotencyStore(Protocol):
    """Host store contract; claim must be atomic across concurrent workers."""

    def claim(self, idempotency_key, request_digest, adapter_id, job_id, created_at):
        ...

    def update_state(self, idempotency_key, job_id, new_state):
        ...

    def get(self, idempotency_key):
        ...


class MemoryIdempotencyStore:
    """Thread-safe but ephemeral reference store; not durable across restarts."""

    def __init__(self, max_records=10000):
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= 100000:
            raise ValueError("max_records must be an integer from 1 to 100000")
        self.max_records = max_records
        self._records = {}
        self._lock = threading.RLock()

    def claim(self, idempotency_key, request_digest, adapter_id, job_id, created_at):
        key = _key_digest(idempotency_key)
        _digest(request_digest, "request_digest")
        _text(adapter_id, "adapter_id")
        _text(job_id, "job_id")
        _parse_timestamp(created_at, "created_at")
        with self._lock:
            existing = self._records.get(key)
            if existing is not None:
                if (
                    existing.request_digest != request_digest
                    or existing.adapter_id != adapter_id
                ):
                    raise IdempotencyConflictError(
                        "idempotency key is already bound to a different request or adapter"
                    )
                action = (
                    "reuse_existing"
                    if existing.state in ("completed", "failed")
                    else "reconcile_existing"
                )
                return IdempotencyDecision(existing, action)
            if len(self._records) >= self.max_records:
                raise IdempotencyCapacityError(
                    "idempotency ledger is full; existing claims are retained"
                )
            record = IdempotencyRecord(
                key_digest=key, request_digest=request_digest,
                adapter_id=adapter_id, job_id=job_id, created_at=created_at,
            )
            self._records[key] = record
            return IdempotencyDecision(record, "execute")

    def update_state(self, idempotency_key, job_id, new_state):
        key = _key_digest(idempotency_key)
        if new_state not in _IDEMPOTENCY_STATES:
            raise ValueError("unsupported idempotency state")
        with self._lock:
            existing = self._records.get(key)
            if existing is None:
                raise KeyError("idempotency key is not reserved")
            if existing.job_id != job_id:
                raise ValueError("job_id does not match the idempotency record")
            allowed = {
                "reserved": {"dispatched", "indeterminate", "completed", "failed"},
                "dispatched": {"indeterminate", "completed", "failed"},
                "indeterminate": {"completed", "failed"},
                "completed": set(),
                "failed": set(),
            }
            if new_state == existing.state:
                return existing
            if new_state not in allowed[existing.state]:
                raise ValueError(
                    "invalid idempotency transition: {} -> {}".format(
                        existing.state, new_state
                    )
                )
            updated = IdempotencyRecord(
                key_digest=existing.key_digest,
                request_digest=existing.request_digest,
                adapter_id=existing.adapter_id,
                job_id=existing.job_id, created_at=existing.created_at,
                state=new_state,
            )
            self._records[key] = updated
            return updated

    def get(self, idempotency_key):
        key = _key_digest(idempotency_key)
        with self._lock:
            return self._records[key]


@dataclass(frozen=True)
class RetryPolicy:
    """Explicit retry allowlist and finite exponential-backoff ceiling."""

    max_attempts: int
    retryable_error_codes: tuple
    initial_backoff_seconds: int = 1
    backoff_multiplier: int = 2
    max_backoff_seconds: int = 60
    schema_version: str = RECOVERY_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != RECOVERY_SCHEMA_VERSION:
            raise ValueError("unsupported recovery schema_version")
        if isinstance(self.max_attempts, bool) or not isinstance(self.max_attempts, int) or not 1 <= self.max_attempts <= 20:
            raise ValueError("max_attempts must be an integer from 1 to 20")
        for name, minimum, maximum in (
            ("initial_backoff_seconds", 0, 3600),
            ("backoff_multiplier", 1, 10),
            ("max_backoff_seconds", 0, 3600),
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
                raise ValueError("{} is outside its allowed range".format(name))
        if self.max_backoff_seconds < self.initial_backoff_seconds:
            raise ValueError("max_backoff_seconds cannot be below initial_backoff_seconds")
        codes = self.retryable_error_codes
        if isinstance(codes, str) or not isinstance(codes, (tuple, list)):
            raise TypeError("retryable_error_codes must be a sequence")
        normalized = tuple(codes)
        if len(normalized) > 32:
            raise ValueError("retryable_error_codes must contain at most 32 unique codes")
        if any(not isinstance(code, str) or not _ERROR_CODE.fullmatch(code) for code in normalized):
            raise ValueError("retryable_error_codes contains an invalid code")
        if len(normalized) != len(set(normalized)):
            raise ValueError("retryable_error_codes must contain unique codes")
        object.__setattr__(self, "retryable_error_codes", normalized)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "max_attempts": self.max_attempts,
            "retryable_error_codes": list(self.retryable_error_codes),
            "initial_backoff_seconds": self.initial_backoff_seconds,
            "backoff_multiplier": self.backoff_multiplier,
            "max_backoff_seconds": self.max_backoff_seconds,
        }


@dataclass(frozen=True)
class RetryDecision:
    """Pure decision for one failed attempt; no timer or retry is started."""

    attempt_number: int
    allowed: bool
    reason_code: str
    delay_seconds: int
    next_attempt_at: str = ""

    def __post_init__(self):
        if isinstance(self.attempt_number, bool) or not isinstance(self.attempt_number, int) or self.attempt_number < 1:
            raise ValueError("attempt_number must be a positive integer")
        if not isinstance(self.allowed, bool):
            raise TypeError("allowed must be a boolean")
        if not isinstance(self.reason_code, str) or not _ERROR_CODE.fullmatch(self.reason_code):
            raise ValueError("reason_code must be a stable error code")
        if isinstance(self.delay_seconds, bool) or not isinstance(self.delay_seconds, int) or self.delay_seconds < 0:
            raise ValueError("delay_seconds must be a non-negative integer")
        if self.allowed:
            _parse_timestamp(self.next_attempt_at, "next_attempt_at")
        elif self.delay_seconds != 0 or self.next_attempt_at:
            raise ValueError("denied retry decisions cannot schedule another attempt")


def evaluate_retry(policy, error_code, attempt_number, now):
    """Evaluate one failed attempt using only explicit policy and host time.

    max_attempts counts the initial attempt. The returned delay is capped and
    deterministic; scheduling and actual execution remain host responsibilities.
    """
    if not isinstance(policy, RetryPolicy):
        raise TypeError("policy must be a RetryPolicy")
    if not isinstance(error_code, str) or not _ERROR_CODE.fullmatch(error_code):
        raise ValueError("error_code must be a stable error code")
    if isinstance(attempt_number, bool) or not isinstance(attempt_number, int) or not 1 <= attempt_number <= policy.max_attempts:
        raise ValueError("attempt_number must be between 1 and max_attempts")
    current = _parse_timestamp(now, "now")
    if error_code not in policy.retryable_error_codes:
        return RetryDecision(attempt_number, False, "error_not_retryable", 0)
    if attempt_number >= policy.max_attempts:
        return RetryDecision(attempt_number, False, "attempt_limit_reached", 0)
    delay = min(
        policy.initial_backoff_seconds * (
            policy.backoff_multiplier ** (attempt_number - 1)
        ),
        policy.max_backoff_seconds,
    )
    next_time = (current + timedelta(seconds=delay)).isoformat()
    return RetryDecision(
        attempt_number, True, "retry_permitted", delay, next_time
    )


@dataclass(frozen=True)
class ProviderJobObservation:
    """Explicit host-collected provider state, bound to exact job identities."""

    job_id: str
    provider_job_id: str
    provider_state: str
    observed_at: str
    result_digest: str = ""
    error_code: str = ""
    error_message: str = ""

    def __post_init__(self):
        object.__setattr__(self, "job_id", _text(self.job_id, "job_id"))
        object.__setattr__(self, "provider_job_id", _text(self.provider_job_id, "provider_job_id"))
        if self.provider_state not in _PROVIDER_STATES:
            raise ValueError("unsupported provider_state")
        _parse_timestamp(self.observed_at, "observed_at")
        _digest(self.result_digest, "result_digest", optional=True)
        if self.provider_state == "succeeded" and not self.result_digest:
            raise ValueError("succeeded provider observations require result_digest")
        if self.provider_state == "failed":
            if not isinstance(self.error_code, str) or not _ERROR_CODE.fullmatch(self.error_code):
                raise ValueError("failed provider observations require a stable error_code")
            _, safe_message = normalize_adapter_error(
                RuntimeError(self.error_message or "Provider reported a failed job.")
            )
            object.__setattr__(self, "error_message", safe_message)
        elif self.error_code or self.error_message:
            raise ValueError("error fields are only valid for failed provider observations")


@dataclass(frozen=True)
class RecoveryDecision:
    """Reconciliation outcome and resulting canonical job snapshot."""

    action: str
    reason_code: str
    job: EDAJob

    def __post_init__(self):
        if self.action not in (
            "already_terminal", "manual_review", "resume_polling",
            "accept_result", "accept_failure", "accept_cancellation",
            "mark_unknown", "await_cancellation",
        ):
            raise ValueError("unsupported recovery action")
        if not isinstance(self.reason_code, str) or not _ERROR_CODE.fullmatch(self.reason_code):
            raise ValueError("reason_code must be a stable error code")
        if not isinstance(self.job, EDAJob):
            raise TypeError("job must be an EDAJob")


def reconcile_interrupted_job(
    job, observation, now, max_observation_age_seconds=300,
):
    """Reconcile a nonterminal job from a fresh, identity-bound host observation.

    This function never polls, probes, resubmits or persists. Stale, future,
    absent or regressive observations leave the job unchanged for host review.
    """
    if not isinstance(job, EDAJob):
        raise TypeError("job must be an EDAJob")
    current = _parse_timestamp(now, "now")
    if (
        isinstance(max_observation_age_seconds, bool)
        or not isinstance(max_observation_age_seconds, int)
        or max_observation_age_seconds < 0
    ):
        raise ValueError("max_observation_age_seconds must be a non-negative integer")
    if job.terminal:
        return RecoveryDecision("already_terminal", "job_already_terminal", job)
    if observation is None:
        return RecoveryDecision("manual_review", "provider_observation_missing", job)
    if not isinstance(observation, ProviderJobObservation):
        raise TypeError("observation must be a ProviderJobObservation or None")
    if observation.job_id != job.job_id:
        raise ValueError("provider observation job_id does not match")
    if not job.provider_job_id or observation.provider_job_id != job.provider_job_id:
        raise ValueError("provider observation provider_job_id does not match")
    observed = _parse_timestamp(observation.observed_at, "observed_at")
    age = (current - observed).total_seconds()
    if age < 0:
        return RecoveryDecision("manual_review", "provider_observation_future", job)
    if age > max_observation_age_seconds:
        return RecoveryDecision("manual_review", "provider_observation_stale", job)
    state = observation.provider_state
    if job.state == "cancel_requested" and state in ("queued", "running"):
        return RecoveryDecision("await_cancellation", "cancellation_not_confirmed", job)
    if state == "cancel_requested":
        try:
            updated = transition_job(job, "cancel_requested", updated_at=now)
        except ValueError:
            return RecoveryDecision("manual_review", "provider_state_regression", job)
        return RecoveryDecision("await_cancellation", "cancellation_not_confirmed", updated)
    try:
        if state == "failed":
            updated = transition_job(
                job, "failed", updated_at=now,
                error_code=observation.error_code,
                error_message=observation.error_message,
            )
            action = "accept_failure"
        elif state == "succeeded":
            updated = transition_job(
                job, "succeeded", updated_at=now,
                result_digest=observation.result_digest,
            )
            action = "accept_result"
        elif state == "cancelled":
            updated = transition_job(job, "cancelled", updated_at=now)
            action = "accept_cancellation"
        elif state == "unknown":
            updated = transition_job(job, "unknown", updated_at=now)
            action = "mark_unknown"
        else:
            updated = transition_job(job, state, updated_at=now)
            action = "resume_polling"
    except ValueError:
        return RecoveryDecision("manual_review", "provider_state_regression", job)
    return RecoveryDecision(action, "provider_observation_accepted", updated)


__all__ = [
    "RECOVERY_SCHEMA_VERSION", "IdempotencyRecord", "IdempotencyDecision",
    "IdempotencyConflictError", "IdempotencyCapacityError",
    "IdempotencyStore", "MemoryIdempotencyStore",
    "RetryPolicy", "RetryDecision", "evaluate_retry", "ProviderJobObservation",
    "RecoveryDecision", "reconcile_interrupted_job",
]
