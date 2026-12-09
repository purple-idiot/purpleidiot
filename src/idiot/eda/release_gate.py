"""Evidence-based acceptance gate for the UEIF adapter ecosystem."""
import json
import re
from dataclasses import dataclass
from typing import Tuple

from .adapter_distribution import AdapterDistributionManifest
from .adapter_wire import AdapterWireHandshake, evaluate_handshake_compatibility
from .conformance import AdapterConformanceReport


_DEFAULT_PYTHON_MATRIX = ("3.9", "3.10", "3.11", "3.12", "3.13")
_VERSION_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_DIGEST_RE = re.compile(r"^[a-f0-9]{64}$")


def _required_matrix(values, label):
    result = tuple(values)
    if not result or any(not isinstance(item, str) or not _VERSION_RE.fullmatch(item) for item in result):
        raise ValueError("{} must contain Python major.minor versions".format(label))
    if len(result) != len(set(result)):
        raise ValueError("{} must not contain duplicates".format(label))
    return result


def _freeze_results(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a mapping of Python versions to booleans".format(label))
    items = []
    for version, passed in value.items():
        if not isinstance(version, str) or not _VERSION_RE.fullmatch(version):
            raise ValueError("{} contains an invalid Python version".format(label))
        if not isinstance(passed, bool):
            raise TypeError("{} values must be booleans".format(label))
        items.append((version, passed))
    return tuple(sorted(items))


@dataclass(frozen=True)
class AdapterReleaseCandidate:
    """Trusted, host-assembled evidence for one adapter distribution release."""

    adapter_id: str
    handshake: AdapterWireHandshake
    conformance_report: AdapterConformanceReport
    distribution_manifest: AdapterDistributionManifest
    distribution_plan: dict
    security_review_ref: str
    license_review_ref: str
    ci_run_id: str
    python_ci_results: tuple
    mps_ci_results: tuple

    def __post_init__(self):
        if not isinstance(self.adapter_id, str) or not self.adapter_id.strip():
            raise ValueError("adapter_id must be a non-empty string")
        if not isinstance(self.handshake, AdapterWireHandshake):
            raise TypeError("handshake must be AdapterWireHandshake")
        if not isinstance(self.conformance_report, AdapterConformanceReport):
            raise TypeError("conformance_report must be AdapterConformanceReport")
        if not isinstance(self.distribution_manifest, AdapterDistributionManifest):
            raise TypeError("distribution_manifest must be AdapterDistributionManifest")
        if not isinstance(self.distribution_plan, dict):
            raise TypeError("distribution_plan must be a mapping")
        try:
            frozen_plan = json.loads(json.dumps(
                self.distribution_plan, sort_keys=True, separators=(",", ":"), allow_nan=False
            ))
        except (TypeError, ValueError) as exc:
            raise ValueError("distribution_plan must contain finite JSON values") from exc
        object.__setattr__(self, "distribution_plan", frozen_plan)
        for name in ("security_review_ref", "license_review_ref", "ci_run_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty evidence reference".format(name))
        object.__setattr__(
            self, "python_ci_results", _freeze_results(self.python_ci_results, "python_ci_results")
        )
        object.__setattr__(
            self, "mps_ci_results", _freeze_results(self.mps_ci_results, "mps_ci_results")
        )


@dataclass(frozen=True)
class ReleaseGateCheck:
    """One deterministic acceptance decision."""

    name: str
    passed: bool
    reason: str

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("check name must be non-empty")
        if not isinstance(self.passed, bool):
            raise TypeError("check passed must be boolean")
        if not isinstance(self.reason, str):
            raise TypeError("check reason must be a string")

    def as_dict(self):
        return {"name": self.name, "passed": self.passed, "reason": self.reason}


@dataclass(frozen=True)
class AdapterReleaseGateReport:
    """Release-evidence report; acceptance is not tool qualification."""

    adapter_id: str
    checks: Tuple[ReleaseGateCheck, ...]

    def __post_init__(self):
        object.__setattr__(self, "checks", tuple(self.checks))
        if any(not isinstance(item, ReleaseGateCheck) for item in self.checks):
            raise TypeError("checks must contain ReleaseGateCheck values")

    @property
    def accepted(self):
        return bool(self.checks) and all(item.passed for item in self.checks)

    @property
    def failed_checks(self):
        return tuple(item.name for item in self.checks if not item.passed)

    def as_dict(self):
        return {
            "adapter_id": self.adapter_id,
            "accepted": self.accepted,
            "failed_checks": list(self.failed_checks),
            "checks": [item.as_dict() for item in self.checks],
            "qualification": "not_assessed",
        }


def evaluate_adapter_release_gate(
    candidate,
    host_api_version="1.0.0",
    required_python_versions=_DEFAULT_PYTHON_MATRIX,
    required_mps_versions=_DEFAULT_PYTHON_MATRIX,
):
    """Evaluate declared compatibility, conformance, distribution and CI evidence.

    Evidence references and CI booleans are supplied by a trusted release
    coordinator; this function does not query GitHub or verify external review
    systems. It performs no installation, import, adapter execution or discovery.
    """
    if not isinstance(candidate, AdapterReleaseCandidate):
        raise TypeError("candidate must be an AdapterReleaseCandidate")
    required_python = _required_matrix(required_python_versions, "required_python_versions")
    required_mps = _required_matrix(required_mps_versions, "required_mps_versions")
    checks = []
    manifest = candidate.distribution_manifest
    handshake = candidate.handshake
    report = candidate.conformance_report
    plan = candidate.distribution_plan

    identity_ok = (
        candidate.adapter_id == handshake.adapter_id
        and candidate.adapter_id == manifest.adapter_id
        and candidate.adapter_id == report.adapter_id
    )
    checks.append(ReleaseGateCheck(
        "adapter_identity",
        identity_ok,
        "candidate, handshake, distribution manifest and conformance report IDs must match",
    ))

    try:
        compatibility = evaluate_handshake_compatibility(handshake, host_api_version)
        compatible = compatibility.compatible
        compatibility_reason = compatibility.reason
    except (TypeError, ValueError) as exc:
        compatible = False
        compatibility_reason = str(exc)
    checks.append(ReleaseGateCheck(
        "ueif_api_compatibility", compatible, compatibility_reason
    ))

    checks.append(ReleaseGateCheck(
        "adapter_conformance",
        report.passed,
        "Q6.2 conformance report must pass all non-skipped checks",
    ))

    plan_ok = (
        plan.get("adapter_id") == manifest.adapter_id == handshake.adapter_id
        and plan.get("distribution_name") == manifest.distribution_name
        and plan.get("distribution_version") == manifest.distribution_version
        and plan.get("wheel_filename") == manifest.wheel_filename
        and plan.get("sha256") == manifest.sha256
        and isinstance(plan.get("plan_id"), str)
        and bool(_DIGEST_RE.fullmatch(plan.get("plan_id", "")))
        and plan.get("action") == "install_or_update"
        and plan.get("requires_administrator") is True
        and plan.get("network_access") is False
        and plan.get("dependency_resolution") is False
        and plan.get("ueif_api_version") == str(host_api_version)
    )
    checks.append(ReleaseGateCheck(
        "pinned_distribution_plan",
        plan_ok,
        "distribution plan must pin the reviewed manifest, wheel digest, host API and explicit offline admin workflow",
    ))

    checks.append(ReleaseGateCheck(
        "security_review_reference",
        bool(candidate.security_review_ref.strip()),
        "a trusted security review reference is required",
    ))
    checks.append(ReleaseGateCheck(
        "license_review_reference",
        bool(candidate.license_review_ref.strip()),
        "a trusted license/provenance review reference is required",
    ))

    python_results = dict(candidate.python_ci_results)
    missing_python = [version for version in required_python if python_results.get(version) is not True]
    checks.append(ReleaseGateCheck(
        "python_ci_matrix",
        not missing_python,
        "all required Python build/test jobs must pass; missing or failed: {}".format(
            ", ".join(missing_python) if missing_python else "none"
        ),
    ))

    mps_results = dict(candidate.mps_ci_results)
    missing_mps = [version for version in required_mps if mps_results.get(version) is not True]
    checks.append(ReleaseGateCheck(
        "mps_optional_extra_matrix",
        not missing_mps,
        "all required MPS optional-extra jobs must pass; missing or failed: {}".format(
            ", ".join(missing_mps) if missing_mps else "none"
        ),
    ))

    checks.append(ReleaseGateCheck(
        "ci_run_reference",
        bool(candidate.ci_run_id.strip()),
        "a CI run reference must be recorded; external run authenticity is not queried here",
    ))
    return AdapterReleaseGateReport(candidate.adapter_id, tuple(checks))


__all__ = [
    "AdapterReleaseCandidate", "ReleaseGateCheck",
    "AdapterReleaseGateReport", "evaluate_adapter_release_gate",
]
