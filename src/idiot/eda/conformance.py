"""Reusable, opt-in conformance checks for host-supplied UEIF adapters.

The evaluator calls adapter methods. Run it only with a test/sandbox adapter and
non-production request: it is not a sandbox and cannot enforce wall-clock limits.
"""
from dataclasses import dataclass
from typing import Tuple

from .contracts import EDARequest, ToolCapabilities
from .jobs import JOB_STATES, normalize_adapter_error
from .registry import EDAAdapter


@dataclass(frozen=True)
class AdapterConformanceCheck:
    """One deterministic result from an adapter conformance evaluation."""

    name: str
    status: str
    message: str = ""
    error_code: str = ""

    def __post_init__(self):
        if self.status not in ("passed", "failed", "skipped"):
            raise ValueError("status must be passed, failed or skipped")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if not isinstance(self.message, str) or not isinstance(self.error_code, str):
            raise TypeError("message and error_code must be strings")


@dataclass(frozen=True)
class AdapterConformanceReport:
    """Immutable summary of one opt-in adapter conformance evaluation."""

    adapter_id: str
    checks: Tuple[AdapterConformanceCheck, ...]

    def __post_init__(self):
        object.__setattr__(self, "checks", tuple(self.checks))
        if not self.adapter_id:
            raise ValueError("adapter_id must not be empty")
        if any(not isinstance(item, AdapterConformanceCheck) for item in self.checks):
            raise TypeError("checks must contain AdapterConformanceCheck values")

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(
            item.status in ("passed", "skipped") for item in self.checks
        ) and any(item.status == "passed" for item in self.checks)

    @property
    def failed_checks(self) -> Tuple[str, ...]:
        return tuple(item.name for item in self.checks if item.status == "failed")

    def as_dict(self):
        return {
            "adapter_id": self.adapter_id,
            "passed": self.passed,
            "failed_checks": list(self.failed_checks),
            "checks": [
                {
                    "name": item.name,
                    "status": item.status,
                    "message": item.message,
                    "error_code": item.error_code,
                }
                for item in self.checks
            ],
        }


def _failure(name, error):
    code, message = normalize_adapter_error(error)
    return AdapterConformanceCheck(name, "failed", message, code)


def check_adapter_conformance(adapter, request: EDARequest) -> AdapterConformanceReport:
    """Exercise one adapter using a caller-supplied, non-production request.

    The check validates protocol/capability declarations and then exercises
    validate, submit, status and cancel. Provider calls are synchronous and may
    have side effects. Use a disposable adapter and sandbox fixture only.

    A TimeoutError raised by an adapter is reported as a failed check. This
    function does not interrupt a hung call or enforce a wall-clock timeout;
    that requires host/process isolation outside this in-process SDK.
    """
    checks = []
    adapter_id = "unknown"
    capabilities = getattr(adapter, "capabilities", None)

    if not isinstance(adapter, EDAAdapter):
        checks.append(AdapterConformanceCheck(
            "protocol", "failed",
            "Adapter does not implement the UEIF adapter protocol.",
            "invalid_adapter_protocol",
        ))
        return AdapterConformanceReport(adapter_id, tuple(checks))

    if not isinstance(capabilities, ToolCapabilities):
        checks.append(AdapterConformanceCheck(
            "capabilities", "failed",
            "Adapter capabilities must be ToolCapabilities.",
            "invalid_capabilities",
        ))
        return AdapterConformanceReport(adapter_id, tuple(checks))

    adapter_id = capabilities.adapter_id
    checks.append(AdapterConformanceCheck("protocol", "passed"))
    checks.append(AdapterConformanceCheck("capabilities", "passed"))

    if not isinstance(request, EDARequest):
        checks.append(AdapterConformanceCheck(
            "request", "failed", "request must be an EDARequest.", "invalid_request"
        ))
        for name in ("validate", "submit", "status", "cancel"):
            checks.append(AdapterConformanceCheck(name, "skipped", "Prerequisite failed."))
        return AdapterConformanceReport(adapter_id, tuple(checks))

    try:
        adapter.validate(request)
        checks.append(AdapterConformanceCheck("validate", "passed"))
    except Exception as error:
        checks.append(_failure("validate", error))
        for name in ("submit", "status", "cancel"):
            checks.append(AdapterConformanceCheck(name, "skipped", "Validation failed."))
        return AdapterConformanceReport(adapter_id, tuple(checks))

    try:
        provider_job_id = adapter.submit(request)
        if not isinstance(provider_job_id, str) or not provider_job_id.strip():
            raise ValueError("adapter returned an empty or non-string provider job ID")
        provider_job_id = provider_job_id.strip()
        checks.append(AdapterConformanceCheck("submit", "passed"))
    except Exception as error:
        checks.append(_failure("submit", error))
        for name in ("status", "cancel"):
            checks.append(AdapterConformanceCheck(name, "skipped", "Submission failed."))
        return AdapterConformanceReport(adapter_id, tuple(checks))

    try:
        state = adapter.status(provider_job_id)
        if not isinstance(state, str) or state not in JOB_STATES:
            raise ValueError("adapter returned an unsupported canonical job state")
        checks.append(AdapterConformanceCheck("status", "passed"))
    except Exception as error:
        checks.append(_failure("status", error))

    try:
        accepted = adapter.cancel(provider_job_id)
        if not isinstance(accepted, bool):
            raise ValueError("adapter cancellation response must be boolean")
        checks.append(AdapterConformanceCheck("cancel", "passed"))
    except Exception as error:
        checks.append(_failure("cancel", error))

    return AdapterConformanceReport(adapter_id, tuple(checks))


__all__ = [
    "AdapterConformanceCheck",
    "AdapterConformanceReport",
    "check_adapter_conformance",
]
