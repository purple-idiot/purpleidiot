"""Bounded EDA job lifecycle and provider-neutral orchestration.

The service coordinates explicitly registered adapters. Persistence is supplied
through a JobStore; MemoryJobStore is an ephemeral reference implementation only.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol, runtime_checkable

from .contracts import EDARequest, _digest, _text
from .registry import AdapterRegistry


JOB_STATES = frozenset((
    "queued", "running", "succeeded", "failed",
    "cancel_requested", "cancelled", "unknown",
))
TERMINAL_JOB_STATES = frozenset(("succeeded", "failed", "cancelled", "unknown"))
_TRANSITIONS = {
    "queued": frozenset((
        "queued", "running", "succeeded", "failed",
        "cancel_requested", "cancelled", "unknown",
    )),
    "running": frozenset((
        "running", "succeeded", "failed",
        "cancel_requested", "cancelled", "unknown",
    )),
    "cancel_requested": frozenset((
        "cancel_requested", "succeeded", "failed", "cancelled", "unknown",
    )),
    "succeeded": frozenset(("succeeded",)),
    "failed": frozenset(("failed",)),
    "cancelled": frozenset(("cancelled",)),
    "unknown": frozenset(("unknown",)),
}
_ERROR_CODE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_MAX_ERROR_MESSAGE = 512


def _now():
    return datetime.now(timezone.utc).isoformat()


def normalize_adapter_error(error):
    """Convert an adapter exception into a stable code and bounded safe message."""
    candidate = getattr(error, "code", None)
    if isinstance(candidate, str) and _ERROR_CODE.fullmatch(candidate):
        code = candidate
    else:
        code = "adapter_error"
    try:
        raw = str(error)
    except Exception:
        raw = ""
    message = " ".join(
        "".join(character if character.isprintable() else " " for character in raw).split()
    )
    if not message:
        message = error.__class__.__name__ or "Adapter operation failed"
    # Adapter exception text can accidentally contain credentials or signed tokens.
    message = re.sub(
        r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|authorization)\b(\s*[:=]\s*|\s+)(?:Bearer\s+)?[^\s,;]+",
        r"\1=[REDACTED]", message,
    )
    message = re.sub(
        r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*", "Bearer [REDACTED]", message,
    )
    message = re.sub(r"(https?://[^\s?]+)\?[^\s]+", r"\1?[REDACTED]", message)
    return code, message[:_MAX_ERROR_MESSAGE]


@dataclass(frozen=True)
class EDAJob:
    """Immutable orchestration record bound to one request and adapter."""

    job_id: str
    request_id: str
    request_digest: str
    adapter_id: str
    state: str
    created_at: str
    updated_at: str
    provider_job_id: str = ""
    error_code: str = ""
    error_message: str = ""
    result_digest: str = ""

    def __post_init__(self):
        for name in (
            "job_id", "request_id", "adapter_id", "created_at", "updated_at"
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        _digest(self.request_digest, "request_digest")
        if self.state not in JOB_STATES:
            raise ValueError("unsupported job state")
        for name in ("provider_job_id", "error_code", "error_message"):
            value = getattr(self, name)
            normalized = "" if value is None or value == "" else _text(value, name)
            object.__setattr__(self, name, normalized)
        _digest(self.result_digest, "result_digest", optional=True)
        if self.state == "failed" and not self.error_code:
            raise ValueError("failed jobs require an error_code")
        if len(self.error_message) > _MAX_ERROR_MESSAGE:
            raise ValueError("error_message exceeds the maximum length")

    @property
    def terminal(self):
        return self.state in TERMINAL_JOB_STATES

    def as_dict(self):
        return {
            "job_id": self.job_id,
            "request_id": self.request_id,
            "request_digest": self.request_digest,
            "adapter_id": self.adapter_id,
            "state": self.state,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "provider_job_id": self.provider_job_id,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "result_digest": self.result_digest,
        }


def transition_job(
    job,
    new_state,
    updated_at=None,
    provider_job_id=None,
    error_code=None,
    error_message=None,
    result_digest=None,
):
    """Return a validated next job record or reject an illegal state transition."""
    if not isinstance(job, EDAJob):
        raise TypeError("job must be an EDAJob")
    if new_state not in JOB_STATES:
        raise ValueError("unsupported job state")
    if new_state not in _TRANSITIONS[job.state]:
        raise ValueError(
            "invalid job transition: {} -> {}".format(job.state, new_state)
        )
    next_error_code = job.error_code if error_code is None else error_code
    next_error_message = job.error_message if error_message is None else error_message
    next_result_digest = job.result_digest if result_digest is None else result_digest
    next_provider_job_id = (
        job.provider_job_id if provider_job_id is None else provider_job_id
    )
    if new_state != "failed" and error_code is None and job.state != "failed":
        next_error_code = ""
        next_error_message = ""
    return EDAJob(
        job_id=job.job_id,
        request_id=job.request_id,
        request_digest=job.request_digest,
        adapter_id=job.adapter_id,
        state=new_state,
        created_at=job.created_at,
        updated_at=updated_at or _now(),
        provider_job_id=next_provider_job_id,
        error_code=next_error_code,
        error_message=next_error_message,
        result_digest=next_result_digest,
    )


@runtime_checkable
class JobStore(Protocol):
    """Host-provided job persistence boundary."""

    def create(self, job: EDAJob):
        ...

    def get(self, job_id: str) -> EDAJob:
        ...

    def update(self, job: EDAJob):
        ...


class MemoryJobStore:
    """Ephemeral in-memory JobStore for tests, demos and single-process hosts.

    This store is not durable and must not be presented as persistent job history.
    """

    def __init__(self):
        self._jobs = {}

    def create(self, job):
        if not isinstance(job, EDAJob):
            raise TypeError("job must be an EDAJob")
        if job.job_id in self._jobs:
            raise ValueError("job_id is already stored")
        self._jobs[job.job_id] = job
        return job

    def get(self, job_id):
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job_id must be a non-empty string")
        return self._jobs[job_id.strip()]

    def update(self, job):
        if not isinstance(job, EDAJob):
            raise TypeError("job must be an EDAJob")
        existing = self._jobs.get(job.job_id)
        if existing is None:
            raise KeyError(job.job_id)
        if (
            existing.request_id != job.request_id
            or existing.request_digest != job.request_digest
            or existing.adapter_id != job.adapter_id
            or existing.created_at != job.created_at
        ):
            raise ValueError("job identity fields cannot be changed")
        self._jobs[job.job_id] = job
        return job


class EDAService:
    """Submit, poll and cancel jobs through explicitly registered adapters."""

    def __init__(self, registry, job_store, clock=None):
        if not isinstance(registry, AdapterRegistry):
            raise TypeError("registry must be an AdapterRegistry")
        if not isinstance(job_store, JobStore):
            raise TypeError("job_store must implement create, get and update")
        self.registry = registry
        self.job_store = job_store
        self.clock = clock or _now

    def _timestamp(self):
        return _text(self.clock(), "clock timestamp")

    def submit(self, request, adapter_id, job_id):
        """Validate and submit a request to one explicitly selected adapter.

        Request validation failures are raised before a job is created. Provider
        submission failures are captured as terminal failed job records.
        """
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        adapter = self.registry.get(adapter_id)
        capabilities = adapter.capabilities
        if request.operation not in capabilities.operations:
            raise ValueError("adapter does not declare the requested operation")
        if capabilities.input_formats:
            unsupported = [
                item.media_type for item in request.input_artifacts
                if item.media_type not in capabilities.input_formats
            ]
            if unsupported:
                raise ValueError("adapter does not declare support for input format")
        adapter.validate(request)
        timestamp = self._timestamp()
        job = EDAJob(
            job_id=job_id,
            request_id=request.request_id,
            request_digest=request.digest(),
            adapter_id=capabilities.adapter_id,
            state="queued",
            created_at=timestamp,
            updated_at=timestamp,
        )
        self.job_store.create(job)
        try:
            provider_job_id = adapter.submit(request)
            if not isinstance(provider_job_id, str) or not provider_job_id.strip():
                raise ValueError("adapter returned an empty provider job ID")
            job = transition_job(
                job, "queued", updated_at=self._timestamp(),
                provider_job_id=provider_job_id.strip(),
            )
        except Exception as error:
            code, message = normalize_adapter_error(error)
            job = transition_job(
                job, "failed", updated_at=self._timestamp(),
                error_code=code, error_message=message,
            )
        return self.job_store.update(job)

    def get_job(self, job_id):
        return self.job_store.get(job_id)

    def refresh(self, job_id):
        """Poll provider state and persist one legal canonical state transition."""
        job = self.job_store.get(job_id)
        if job.terminal or job.state == "cancel_requested" and not job.provider_job_id:
            return job
        adapter = self.registry.get(job.adapter_id)
        try:
            provider_state = adapter.status(job.provider_job_id)
            if not isinstance(provider_state, str) or provider_state not in JOB_STATES:
                raise ValueError("adapter returned an unsupported job state")
            if job.state == "cancel_requested" and provider_state in ("queued", "running"):
                return job
            if provider_state == "failed":
                updated = transition_job(
                    job, "failed", updated_at=self._timestamp(),
                    error_code="provider_failed",
                    error_message="Provider reported a failed job.",
                )
            else:
                updated = transition_job(
                    job, provider_state, updated_at=self._timestamp()
                )
        except Exception as error:
            code, message = normalize_adapter_error(error)
            updated = transition_job(
                job, "failed", updated_at=self._timestamp(),
                error_code=code, error_message=message,
            )
        return self.job_store.update(updated)

    def cancel(self, job_id):
        """Request provider cancellation without treating acceptance as completion."""
        job = self.job_store.get(job_id)
        if job.terminal or job.state == "cancel_requested":
            return job
        adapter = self.registry.get(job.adapter_id)
        try:
            accepted = adapter.cancel(job.provider_job_id)
            if not isinstance(accepted, bool):
                raise ValueError("adapter returned an invalid cancellation response")
            if not accepted:
                return job
            updated = transition_job(
                job, "cancel_requested", updated_at=self._timestamp()
            )
        except Exception as error:
            code, message = normalize_adapter_error(error)
            updated = transition_job(
                job, "failed", updated_at=self._timestamp(),
                error_code=code, error_message=message,
            )
        return self.job_store.update(updated)


__all__ = [
    "JOB_STATES",
    "TERMINAL_JOB_STATES",
    "EDAJob",
    "transition_job",
    "normalize_adapter_error",
    "JobStore",
    "MemoryJobStore",
    "EDAService",
]
