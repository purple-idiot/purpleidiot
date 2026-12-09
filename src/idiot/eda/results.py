"""Normalized verification findings and measurements with native provenance.

Records are host-supplied evidence summaries. They do not execute providers,
reinterpret domain acceptance, or convert physical units implicitly.
"""
import math
from dataclasses import dataclass
from numbers import Real
from typing import Tuple

from .contracts import _canonical_digest, _json_mapping, _text
from .verification import VerificationExecutionRecord


NORMALIZED_RESULTS_SCHEMA_VERSION = "1.0"
_FINDING_SEVERITIES = frozenset(("critical", "high", "medium", "low", "info", "unknown"))


def _source_refs(values):
    if isinstance(values, str):
        raise TypeError("source_refs must be a sequence of source references")
    try:
        refs = tuple(_text(item, "source_ref") for item in values)
    except TypeError as exc:
        raise TypeError("source_refs must be a sequence of source references") from exc
    if not refs:
        raise ValueError("at least one source reference is required")
    if len(refs) != len(set(refs)):
        raise ValueError("source_refs must be unique")
    return refs


def _execution_ref(execution):
    if not isinstance(execution, VerificationExecutionRecord):
        raise TypeError("execution must be a VerificationExecutionRecord")
    if execution.status not in ("executed", "passed", "failed"):
        raise ValueError("normalized results require an executed verification record")
    return {
        "execution_id": execution.execution_id,
        "execution_digest": execution.digest(),
        "check_ref": execution.check_ref.as_dict(),
        "target_revision": execution.target_revision.as_dict(),
    }


@dataclass(frozen=True)
class NormalizedFinding:
    """Provider finding with normalized severity and lossless native context."""

    finding_id: str
    execution: VerificationExecutionRecord
    code: str
    severity: str
    message: str
    source_refs: Tuple[str, ...]
    native_severity: str = ""
    native_code: str = ""
    native_message: str = ""
    native_payload: dict = None
    schema_version: str = NORMALIZED_RESULTS_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "finding_id", _text(self.finding_id, "finding_id"))
        object.__setattr__(self, "code", _text(self.code, "code"))
        object.__setattr__(self, "message", _text(self.message, "message"))
        if self.schema_version != NORMALIZED_RESULTS_SCHEMA_VERSION:
            raise ValueError("unsupported normalized results schema version")
        _execution_ref(self.execution)
        if self.severity not in _FINDING_SEVERITIES:
            raise ValueError("unsupported normalized finding severity")
        for name in ("native_severity", "native_code", "native_message"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))
            object.__setattr__(self, name, value.strip())
        object.__setattr__(self, "source_refs", _source_refs(self.source_refs))
        object.__setattr__(
            self, "native_payload",
            _json_mapping({} if self.native_payload is None else self.native_payload,
                          "native_payload"),
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "finding_id": self.finding_id,
            "execution": _execution_ref(self.execution),
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "source_refs": list(self.source_refs),
            "native_severity": self.native_severity,
            "native_code": self.native_code,
            "native_message": self.native_message,
            "native_payload": self.native_payload,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class VerificationMeasurement:
    """Typed numeric observation retaining its reported unit and native payload."""

    measurement_id: str
    execution: VerificationExecutionRecord
    quantity: str
    value: Real
    unit: str
    source_refs: Tuple[str, ...]
    native_quantity: str = ""
    native_value: object = None
    native_unit: str = ""
    native_payload: dict = None
    schema_version: str = NORMALIZED_RESULTS_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "measurement_id", _text(self.measurement_id, "measurement_id"))
        object.__setattr__(self, "quantity", _text(self.quantity, "quantity"))
        object.__setattr__(self, "unit", _text(self.unit, "unit"))
        if self.schema_version != NORMALIZED_RESULTS_SCHEMA_VERSION:
            raise ValueError("unsupported normalized results schema version")
        _execution_ref(self.execution)
        if isinstance(self.value, bool) or not isinstance(self.value, Real):
            raise TypeError("measurement value must be a finite real number")
        if not math.isfinite(float(self.value)):
            raise ValueError("measurement value must be finite")
        for name in ("native_quantity", "native_unit"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))
            object.__setattr__(self, name, value.strip())
        if self.native_value is not None:
            if isinstance(self.native_value, bool) or not isinstance(
                self.native_value, (str, int, float)
            ):
                raise TypeError("native_value must be a string, number or None")
            if isinstance(self.native_value, float) and not math.isfinite(self.native_value):
                raise ValueError("native_value must be finite")
        object.__setattr__(self, "source_refs", _source_refs(self.source_refs))
        object.__setattr__(
            self, "native_payload",
            _json_mapping({} if self.native_payload is None else self.native_payload,
                          "native_payload"),
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "measurement_id": self.measurement_id,
            "execution": _execution_ref(self.execution),
            "quantity": self.quantity,
            "value": self.value,
            "unit": self.unit,
            "source_refs": list(self.source_refs),
            "native_quantity": self.native_quantity,
            "native_value": self.native_value,
            "native_unit": self.native_unit,
            "native_payload": self.native_payload,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class VerificationResultSet:
    """Deterministic collection of normalized results for one exact execution."""

    result_set_id: str
    execution: VerificationExecutionRecord
    findings: Tuple[NormalizedFinding, ...] = ()
    measurements: Tuple[VerificationMeasurement, ...] = ()
    schema_version: str = NORMALIZED_RESULTS_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "result_set_id", _text(self.result_set_id, "result_set_id"))
        if self.schema_version != NORMALIZED_RESULTS_SCHEMA_VERSION:
            raise ValueError("unsupported normalized results schema version")
        _execution_ref(self.execution)
        findings = tuple(self.findings)
        measurements = tuple(self.measurements)
        if any(not isinstance(item, NormalizedFinding) for item in findings):
            raise TypeError("findings must contain NormalizedFinding values")
        if any(not isinstance(item, VerificationMeasurement) for item in measurements):
            raise TypeError("measurements must contain VerificationMeasurement values")
        execution_digest = self.execution.digest()
        if any(item.execution.digest() != execution_digest for item in findings + measurements):
            raise ValueError("all results must reference the exact same verification execution")
        finding_ids = [item.finding_id for item in findings]
        measurement_ids = [item.measurement_id for item in measurements]
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("finding IDs must be unique within a result set")
        if len(measurement_ids) != len(set(measurement_ids)):
            raise ValueError("measurement IDs must be unique within a result set")
        object.__setattr__(self, "findings", tuple(sorted(findings, key=lambda item: item.finding_id)))
        object.__setattr__(self, "measurements", tuple(sorted(measurements, key=lambda item: item.measurement_id)))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "result_set_id": self.result_set_id,
            "execution": _execution_ref(self.execution),
            "findings": [item.as_dict() for item in self.findings],
            "measurements": [item.as_dict() for item in self.measurements],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


__all__ = [
    "NORMALIZED_RESULTS_SCHEMA_VERSION",
    "NormalizedFinding",
    "VerificationMeasurement",
    "VerificationResultSet",
]
