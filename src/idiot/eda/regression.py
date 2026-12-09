"""Named-baseline comparison for revision-bound verification result sets.

Comparisons are structural evidence summaries. They never execute tools,
reinterpret engineering acceptance, or convert measurements between units.
"""
from dataclasses import dataclass
from typing import Tuple

from .contracts import _canonical_digest, _text
from .results import VerificationResultSet


REGRESSION_COMPARISON_SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class VerificationBaseline:
    """A human/host-named immutable baseline result set."""

    baseline_id: str
    name: str
    result_set: VerificationResultSet
    schema_version: str = REGRESSION_COMPARISON_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "baseline_id", _text(self.baseline_id, "baseline_id"))
        object.__setattr__(self, "name", _text(self.name, "name"))
        if self.schema_version != REGRESSION_COMPARISON_SCHEMA_VERSION:
            raise ValueError("unsupported regression comparison schema version")
        if not isinstance(self.result_set, VerificationResultSet):
            raise TypeError("result_set must be a VerificationResultSet")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "baseline_id": self.baseline_id,
            "name": self.name,
            "result_set": self.result_set.as_dict(),
            "result_set_digest": self.result_set.digest(),
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class RegressionComparison:
    """Deterministic comparison of one named baseline with a candidate revision."""

    comparison_id: str
    baseline: VerificationBaseline
    candidate: VerificationResultSet
    findings: Tuple[dict, ...]
    measurements: Tuple[dict, ...]
    schema_version: str = REGRESSION_COMPARISON_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "comparison_id", _text(self.comparison_id, "comparison_id"))
        if self.schema_version != REGRESSION_COMPARISON_SCHEMA_VERSION:
            raise ValueError("unsupported regression comparison schema version")
        if not isinstance(self.baseline, VerificationBaseline):
            raise TypeError("baseline must be a VerificationBaseline")
        if not isinstance(self.candidate, VerificationResultSet):
            raise TypeError("candidate must be a VerificationResultSet")
        _validate_pair(self.baseline.result_set, self.candidate)
        findings = tuple(dict(item) for item in self.findings)
        measurements = tuple(dict(item) for item in self.measurements)
        object.__setattr__(self, "findings", tuple(sorted(findings, key=lambda x: x["finding_id"])))
        object.__setattr__(self, "measurements", tuple(sorted(measurements, key=lambda x: x["measurement_id"])))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "comparison_id": self.comparison_id,
            "baseline": {
                "baseline_id": self.baseline.baseline_id,
                "name": self.baseline.name,
                "digest": self.baseline.digest(),
            },
            "candidate": {
                "result_set_id": self.candidate.result_set_id,
                "digest": self.candidate.digest(),
            },
            "baseline_revision": self.baseline.result_set.execution.target_revision.as_dict(),
            "candidate_revision": self.candidate.execution.target_revision.as_dict(),
            "check_digest": self.baseline.result_set.execution.check_ref.digest(),
            "findings": list(self.findings),
            "measurements": list(self.measurements),
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


def _validate_pair(baseline, candidate):
    left = baseline.execution
    right = candidate.execution
    if left.check_ref.digest() != right.check_ref.digest():
        raise ValueError("baseline and candidate must use the exact same verification check")
    a = left.target_revision
    b = right.target_revision
    if (a.project_id, a.domain, a.object_kind, a.object_id) != (
        b.project_id, b.domain, b.object_kind, b.object_id
    ):
        raise ValueError("baseline and candidate must refer to the same project, domain and design object")
    if a.identity == b.identity or a.digest() == b.digest():
        raise ValueError("candidate must identify a distinct immutable design revision")


def _result_digest_without_execution(item):
    payload = item.as_dict()
    payload.pop("execution", None)
    return _canonical_digest(payload)


def compare_verification_results(comparison_id, baseline, candidate):
    """Compare stable finding/measurement IDs without inferring domain meaning."""
    if not isinstance(baseline, VerificationBaseline):
        raise TypeError("baseline must be a VerificationBaseline")
    if not isinstance(candidate, VerificationResultSet):
        raise TypeError("candidate must be a VerificationResultSet")
    _validate_pair(baseline.result_set, candidate)

    old_findings = {item.finding_id: item for item in baseline.result_set.findings}
    new_findings = {item.finding_id: item for item in candidate.findings}
    finding_rows = []
    for finding_id in sorted(set(old_findings) | set(new_findings)):
        old = old_findings.get(finding_id)
        new = new_findings.get(finding_id)
        if old is None:
            status = "added"
        elif new is None:
            status = "resolved"
        elif _result_digest_without_execution(old) == _result_digest_without_execution(new):
            status = "unchanged"
        else:
            status = "changed"
        finding_rows.append({
            "finding_id": finding_id,
            "status": status,
            "baseline_digest": old.digest() if old else None,
            "candidate_digest": new.digest() if new else None,
            "baseline_severity": old.severity if old else None,
            "candidate_severity": new.severity if new else None,
            "baseline_code": old.code if old else None,
            "candidate_code": new.code if new else None,
        })

    old_measurements = {item.measurement_id: item for item in baseline.result_set.measurements}
    new_measurements = {item.measurement_id: item for item in candidate.measurements}
    measurement_rows = []
    for measurement_id in sorted(set(old_measurements) | set(new_measurements)):
        old = old_measurements.get(measurement_id)
        new = new_measurements.get(measurement_id)
        if old is None:
            status, delta = "added", None
        elif new is None:
            status, delta = "removed", None
        elif old.quantity != new.quantity or old.unit != new.unit:
            status, delta = "incomparable", None
        else:
            delta = new.value - old.value
            status = "unchanged" if _result_digest_without_execution(old) == _result_digest_without_execution(new) else "changed"
        measurement_rows.append({
            "measurement_id": measurement_id,
            "status": status,
            "quantity": new.quantity if new else old.quantity,
            "unit": new.unit if new else old.unit,
            "baseline_value": old.value if old else None,
            "candidate_value": new.value if new else None,
            "delta": delta,
            "baseline_digest": old.digest() if old else None,
            "candidate_digest": new.digest() if new else None,
        })

    return RegressionComparison(
        comparison_id=comparison_id,
        baseline=baseline,
        candidate=candidate,
        findings=tuple(finding_rows),
        measurements=tuple(measurement_rows),
    )


__all__ = [
    "REGRESSION_COMPARISON_SCHEMA_VERSION",
    "VerificationBaseline",
    "RegressionComparison",
    "compare_verification_results",
]
