"""Q9.5 digital-twin correlation and characterization release evidence.

This layer composes existing device, reference-data, model-validation,
statistical and Q9.4 benchmark contracts. It never infers physical validity.
"""
import hashlib
import json
from dataclasses import dataclass

from .device_model import DeviceDigitalTwin
from .platform_model import PlatformModelCapabilities, PlatformModelResult
from .reference_manifest import ReferenceDatasetManifest
from .reference_validation import (
    ReferenceOutputMapping,
    validate_platform_model_against_reference,
)
from .characterization_benchmark import CharacterizationBenchmarkManifest

CHARACTERIZATION_RELEASE_SCHEMA_VERSION = "1.0"
_MEASURED_CLASSIFICATIONS = ("user_measurement", "hardware_observation")


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("characterization evidence must contain finite JSON values") from exc


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


@dataclass(frozen=True)
class DigitalTwinCorrelationValue:
    reference_name: str
    output_name: str
    qubit: object
    unit: str
    reference_value: float
    model_value: float
    absolute_error: float
    relative_error_percent: object
    reference_uncertainty: object
    model_uncertainty: object
    error_to_reference_uncertainty_ratio: object
    absolute_tolerance: object
    within_tolerance: object

    def as_dict(self):
        return dict(self.__dict__)


@dataclass(frozen=True)
class DigitalTwinCorrelationReport:
    device_id: str
    platform: str
    model_id: str
    model_version: str
    dataset_id: str
    dataset_version: str
    dataset_source: str
    dataset_manifest_digest: str
    evidence_classification: str
    reference_uncertainty_semantics: str
    reference_coverage_factor: object
    model_uncertainty_semantics: str
    model_coverage_factor: object
    calibration_revision_id: object
    comparisons: tuple
    issues: tuple = ()

    @property
    def valid(self):
        return not self.issues

    @property
    def tolerance_passed(self):
        if not self.comparisons or any(item.within_tolerance is None for item in self.comparisons):
            return None
        return all(item.within_tolerance for item in self.comparisons)

    def as_dict(self):
        return {
            "schema_version": CHARACTERIZATION_RELEASE_SCHEMA_VERSION,
            "device_id": self.device_id, "platform": self.platform,
            "model_id": self.model_id, "model_version": self.model_version,
            "dataset_id": self.dataset_id, "dataset_version": self.dataset_version,
            "dataset_source": self.dataset_source,
            "dataset_manifest_digest": self.dataset_manifest_digest,
            "evidence_classification": self.evidence_classification,
            "reference_uncertainty_semantics": self.reference_uncertainty_semantics,
            "reference_coverage_factor": self.reference_coverage_factor,
            "model_uncertainty_semantics": self.model_uncertainty_semantics,
            "model_coverage_factor": self.model_coverage_factor,
            "calibration_revision_id": self.calibration_revision_id,
            "comparisons": [item.as_dict() for item in self.comparisons],
            "issues": list(self.issues),
            "valid": self.valid,
            "tolerance_passed": self.tolerance_passed,
        }


class DigitalTwinCorrelationAnalyzer:
    """Correlate one explicit model result with one classified reference manifest."""

    def correlate(self, capabilities, device, result, reference_manifest,
                  mappings, calibration_revision_id=None):
        if not isinstance(capabilities, PlatformModelCapabilities):
            raise TypeError("capabilities must be PlatformModelCapabilities")
        if not isinstance(device, DeviceDigitalTwin):
            raise TypeError("device must be DeviceDigitalTwin")
        if not isinstance(result, PlatformModelResult):
            raise TypeError("result must be PlatformModelResult")
        if not isinstance(reference_manifest, ReferenceDatasetManifest):
            raise TypeError("reference_manifest must be ReferenceDatasetManifest")
        if not isinstance(mappings, (tuple, list)) or any(
                not isinstance(item, ReferenceOutputMapping) for item in mappings):
            raise TypeError("mappings must contain ReferenceOutputMapping values")
        if calibration_revision_id is not None:
            _text(calibration_revision_id, "calibration_revision_id")

        issues = []
        if result.device_id != device.device_id:
            issues.append("model_result_device_mismatch")
        if result.platform != device.platform:
            issues.append("model_result_platform_mismatch")
        if capabilities.model_id != result.model_id or capabilities.version != result.model_version:
            issues.append("model_result_identity_mismatch")
        if capabilities.platform != device.platform:
            issues.append("model_capability_platform_mismatch")
        if reference_manifest.dataset.platform != device.platform:
            issues.append("reference_dataset_platform_mismatch")
        if reference_manifest.evidence_classification not in _MEASURED_CLASSIFICATIONS:
            issues.append("evidence_classification_not_measured")

        base = validate_platform_model_against_reference(
            capabilities, device, result, reference_manifest.dataset, tuple(mappings))
        issues.extend(base.issues)
        values = []
        for item in base.comparisons:
            error = item.absolute_difference
            relative = None if item.reference_value == 0 else (
                error / abs(item.reference_value) * 100.0)
            ratio = None
            if item.reference_uncertainty is not None and item.reference_uncertainty > 0:
                ratio = error / item.reference_uncertainty
            values.append(DigitalTwinCorrelationValue(
                reference_name=item.reference_name, output_name=item.output_name,
                qubit=item.qubit, unit=item.unit,
                reference_value=item.reference_value, model_value=item.model_value,
                absolute_error=error, relative_error_percent=relative,
                reference_uncertainty=item.reference_uncertainty,
                model_uncertainty=item.model_uncertainty,
                error_to_reference_uncertainty_ratio=ratio,
                absolute_tolerance=item.absolute_tolerance,
                within_tolerance=item.within_tolerance))
        return DigitalTwinCorrelationReport(
            device_id=device.device_id, platform=device.platform,
            model_id=result.model_id, model_version=result.model_version,
            dataset_id=reference_manifest.dataset.dataset_id,
            dataset_version=reference_manifest.dataset.version,
            dataset_source=reference_manifest.dataset.source,
            dataset_manifest_digest=reference_manifest.content_digest,
            evidence_classification=reference_manifest.evidence_classification,
            reference_uncertainty_semantics=base.reference_uncertainty_semantics,
            reference_coverage_factor=base.reference_coverage_factor,
            model_uncertainty_semantics=base.model_uncertainty_semantics,
            model_coverage_factor=base.model_coverage_factor,
            calibration_revision_id=calibration_revision_id,
            comparisons=tuple(values), issues=tuple(dict.fromkeys(issues)))


class CharacterizationEvidenceBundle:
    """Portable immutable-by-interface archive of correlation and benchmark evidence."""

    def __init__(self, correlation_report, benchmark_manifest,
                 calibration_revision_id=None, content_digest=None):
        if not isinstance(correlation_report, DigitalTwinCorrelationReport):
            raise TypeError("correlation_report must be a DigitalTwinCorrelationReport")
        if not isinstance(benchmark_manifest, CharacterizationBenchmarkManifest):
            raise TypeError("benchmark_manifest must be a CharacterizationBenchmarkManifest")
        if calibration_revision_id is not None:
            _text(calibration_revision_id, "calibration_revision_id")
        if (correlation_report.calibration_revision_id is not None
                and calibration_revision_id != correlation_report.calibration_revision_id):
            raise ValueError("bundle calibration revision does not match correlation report")
        self._correlation_json = _canonical(correlation_report.as_dict())
        self._benchmark_json = _canonical(benchmark_manifest.as_dict())
        self._calibration_revision_id = calibration_revision_id
        computed = _digest(self._payload())
        if content_digest is not None and content_digest != computed:
            raise ValueError("characterization evidence bundle digest mismatch")
        self._content_digest = computed

    def _payload(self):
        return {
            "schema_version": CHARACTERIZATION_RELEASE_SCHEMA_VERSION,
            "correlation_report": json.loads(self._correlation_json),
            "benchmark_manifest": json.loads(self._benchmark_json),
            "calibration_revision_id": self._calibration_revision_id,
        }

    @property
    def content_digest(self):
        return self._content_digest

    def as_dict(self):
        payload = self._payload()
        payload["content_digest"] = self._content_digest
        return payload

    def to_json(self):
        return _canonical(self.as_dict())

    @classmethod
    def from_dict(cls, payload):
        expected = {"schema_version", "correlation_report", "benchmark_manifest",
                    "calibration_revision_id", "content_digest"}
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("characterization bundle fields do not match schema")
        if payload["schema_version"] != CHARACTERIZATION_RELEASE_SCHEMA_VERSION:
            raise ValueError("unsupported characterization bundle schema version")
        correlation = payload["correlation_report"]
        benchmark = payload["benchmark_manifest"]
        if not isinstance(correlation, dict) or not isinstance(benchmark, dict):
            raise ValueError("bundle correlation and benchmark values must be objects")
        if correlation.get("schema_version") != CHARACTERIZATION_RELEASE_SCHEMA_VERSION:
            raise ValueError("unsupported correlation report schema version")
        required_correlation = {
            "device_id", "dataset_id", "dataset_manifest_digest",
            "evidence_classification", "calibration_revision_id",
            "comparisons", "issues", "valid", "tolerance_passed",
        }
        if not required_correlation.issubset(correlation):
            raise ValueError("correlation report is missing required fields")
        if correlation.get("calibration_revision_id") != payload["calibration_revision_id"]:
            raise ValueError("bundle calibration revision does not match correlation report")
        verified_benchmark = CharacterizationBenchmarkManifest.from_dict(benchmark)
        if correlation.get("dataset_manifest_digest") is None:
            raise ValueError("correlation report is missing dataset manifest digest")
        obj = cls.__new__(cls)
        obj._correlation_json = _canonical(correlation)
        obj._benchmark_json = _canonical(verified_benchmark.as_dict())
        obj._calibration_revision_id = payload["calibration_revision_id"]
        computed = _digest(obj._payload())
        if computed != payload["content_digest"]:
            raise ValueError("characterization evidence bundle digest mismatch")
        obj._content_digest = computed
        return obj

    @classmethod
    def from_json(cls, value):
        if not isinstance(value, str):
            raise TypeError("characterization bundle JSON must be text")
        try:
            payload = json.loads(value, object_pairs_hook=_unique_pairs,
                                 parse_constant=lambda item: (_ for _ in ()).throw(ValueError(item)))
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid characterization bundle JSON") from exc
        return cls.from_dict(payload)

    def verify(self):
        return self._content_digest == _digest(self._payload())


@dataclass(frozen=True)
class CharacterizationReleaseReport:
    decision: str
    issues: tuple
    evidence_bundle_digest: str
    evidence_classification: str
    device_id: str
    dataset_id: str
    calibration_revision_id: object

    def as_dict(self):
        return {
            "schema_version": CHARACTERIZATION_RELEASE_SCHEMA_VERSION,
            "decision": self.decision, "issues": list(self.issues),
            "evidence_bundle_digest": self.evidence_bundle_digest,
            "evidence_classification": self.evidence_classification,
            "device_id": self.device_id, "dataset_id": self.dataset_id,
            "calibration_revision_id": self.calibration_revision_id,
        }


class CharacterizationReleaseGate:
    """Fail-closed release gate over measured correlation and reproducible runs."""

    def evaluate(self, correlation_report, benchmark_manifest,
                 calibration_revision_id=None):
        if not isinstance(correlation_report, DigitalTwinCorrelationReport):
            raise TypeError("correlation_report must be a DigitalTwinCorrelationReport")
        if not isinstance(benchmark_manifest, CharacterizationBenchmarkManifest):
            raise TypeError("benchmark_manifest must be a CharacterizationBenchmarkManifest")
        if calibration_revision_id is None:
            calibration_revision_id = correlation_report.calibration_revision_id
        bundle = CharacterizationEvidenceBundle(
            correlation_report, benchmark_manifest, calibration_revision_id)
        issues = list(correlation_report.issues)
        if correlation_report.evidence_classification not in _MEASURED_CLASSIFICATIONS:
            issues.append("release_requires_measured_evidence")
        if not correlation_report.valid:
            issues.append("correlation_contract_invalid")
        if correlation_report.tolerance_passed is None:
            issues.append("explicit_tolerance_required_for_every_comparison")
        elif correlation_report.tolerance_passed is False:
            issues.append("one_or_more_comparisons_outside_tolerance")
        benchmark_runs = benchmark_manifest.runs
        run_classes = {item.evidence_classification for item in benchmark_runs}
        if run_classes != {correlation_report.evidence_classification}:
            issues.append("benchmark_evidence_classification_mismatch")
        if any(item.environment["device_id"] != correlation_report.device_id
               for item in benchmark_runs):
            issues.append("benchmark_device_mismatch")
        if (correlation_report.calibration_revision_id is not None
                and any(item.calibration_revision_id != correlation_report.calibration_revision_id
                        for item in benchmark_runs)):
            issues.append("benchmark_calibration_revision_mismatch")
        if not benchmark_manifest.verify():
            issues.append("benchmark_manifest_integrity_failure")
        unique_issues = tuple(dict.fromkeys(issues))
        return CharacterizationReleaseReport(
            decision="passed" if not unique_issues else "blocked",
            issues=unique_issues, evidence_bundle_digest=bundle.content_digest,
            evidence_classification=correlation_report.evidence_classification,
            device_id=correlation_report.device_id,
            dataset_id=correlation_report.dataset_id,
            calibration_revision_id=calibration_revision_id), bundle


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result
