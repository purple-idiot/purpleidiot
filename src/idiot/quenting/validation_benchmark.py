"""Repeatable, provenance-aware platform-model validation benchmark suites.

Runs only explicitly supplied plugin/device/dataset cases. Timings are
observational; passing comparisons do not establish physical accuracy.
"""
from dataclasses import dataclass
import time

from .device_model import _non_empty
from .device_model import DeviceDigitalTwin
from .platform_model import (
    PlatformModelPlugin,
    PlatformModelValidationReport,
    validate_platform_model_inputs,
)
from .reference_data import ReferenceDataset
from .reference_manifest import ReferenceDatasetManifest
from .reference_validation import (
    ReferenceOutputMapping,
    ReferenceValidationReport,
    validate_platform_model_against_reference,
)


@dataclass(frozen=True)
class ReferenceValidationBenchmarkCase:
    """One explicit model/device/reference comparison repeated a fixed number of times."""

    case_id: str
    plugin: object
    device: DeviceDigitalTwin
    manifest: ReferenceDatasetManifest
    mappings: tuple
    repetitions: int = 1

    def __post_init__(self):
        object.__setattr__(self, "case_id", _non_empty("case_id", self.case_id))
        if not isinstance(self.plugin, PlatformModelPlugin):
            raise TypeError("plugin must implement capabilities, validate(device), and evaluate(device)")
        if not isinstance(self.device, DeviceDigitalTwin):
            raise TypeError("device must be a DeviceDigitalTwin")
        if not isinstance(self.manifest, ReferenceDatasetManifest):
            raise TypeError("manifest must be a ReferenceDatasetManifest")
        mappings = tuple(self.mappings)
        if not mappings or any(not isinstance(item, ReferenceOutputMapping) for item in mappings):
            raise ValueError("mappings must contain ReferenceOutputMapping values")
        object.__setattr__(self, "mappings", mappings)
        if (isinstance(self.repetitions, bool) or not isinstance(self.repetitions, int)
                or self.repetitions < 1):
            raise ValueError("repetitions must be a positive integer")

    def run(self):
        """Validate compatibility once, then evaluate and compare each repetition."""
        capabilities = self.plugin.capabilities
        input_report = validate_platform_model_inputs(capabilities, self.device)
        if not input_report.valid:
            raise ValueError("benchmark case {} has incompatible inputs: {}".format(
                self.case_id, ", ".join(input_report.issues)
            ))
        plugin_report = self.plugin.validate(self.device)
        if not isinstance(plugin_report, PlatformModelValidationReport):
            raise TypeError("plugin.validate(device) must return PlatformModelValidationReport")
        if (plugin_report.model_id != capabilities.model_id
                or plugin_report.device_id != self.device.device_id):
            raise ValueError("plugin validation report identity does not match benchmark case")
        if not plugin_report.valid:
            raise ValueError("plugin rejected benchmark device: {}".format(
                ", ".join(plugin_report.issues)
            ))

        reports = []
        durations = []
        for _ in range(self.repetitions):
            started = time.perf_counter()
            result = self.plugin.evaluate(self.device)
            elapsed = time.perf_counter() - started
            report = validate_platform_model_against_reference(
                capabilities=capabilities,
                device=self.device,
                result=result,
                dataset=self.manifest.dataset,
                mappings=self.mappings,
            )
            reports.append(report)
            durations.append(elapsed)

        return ReferenceValidationBenchmarkReport(
            case_id=self.case_id,
            dataset_id=self.manifest.dataset.dataset_id,
            dataset_version=self.manifest.dataset.version,
            dataset_source=self.manifest.dataset.source,
            manifest_digest=self.manifest.content_digest,
            evidence_classification=self.manifest.evidence_classification,
            model_id=capabilities.model_id,
            model_version=capabilities.version,
            device_id=self.device.device_id,
            platform=self.device.platform,
            repetitions=self.repetitions,
            durations_seconds=tuple(durations),
            validation_reports=tuple(reports),
        )


@dataclass(frozen=True)
class ReferenceValidationBenchmarkReport:
    """Machine-readable results and provenance for one benchmark case."""

    case_id: str
    dataset_id: str
    dataset_version: str
    dataset_source: str
    manifest_digest: str
    evidence_classification: str
    model_id: str
    model_version: str
    device_id: str
    platform: str
    repetitions: int
    durations_seconds: tuple
    validation_reports: tuple

    @property
    def all_contracts_valid(self):
        return all(report.valid for report in self.validation_reports)

    @property
    def tolerance_passed(self):
        """None unless every run has a fully specified tolerance result."""
        outcomes = tuple(report.tolerance_passed for report in self.validation_reports)
        if not outcomes or any(item is None for item in outcomes):
            return None
        return all(outcomes)

    def as_dict(self):
        return {
            "case_id": self.case_id,
            "dataset_id": self.dataset_id,
            "dataset_version": self.dataset_version,
            "dataset_source": self.dataset_source,
            "manifest_digest": self.manifest_digest,
            "evidence_classification": self.evidence_classification,
            "model_id": self.model_id,
            "model_version": self.model_version,
            "device_id": self.device_id,
            "platform": self.platform,
            "repetitions": self.repetitions,
            "durations_seconds": list(self.durations_seconds),
            "all_contracts_valid": self.all_contracts_valid,
            "tolerance_passed": self.tolerance_passed,
            "validation_reports": [report.as_dict() for report in self.validation_reports],
        }


@dataclass(frozen=True)
class ReferenceValidationBenchmarkSuite:
    """Ordered collection of uniquely named, explicitly selected benchmark cases."""

    cases: tuple

    def __post_init__(self):
        cases = tuple(self.cases)
        if not cases or any(not isinstance(item, ReferenceValidationBenchmarkCase) for item in cases):
            raise ValueError("cases must contain ReferenceValidationBenchmarkCase values")
        identifiers = [item.case_id for item in cases]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("benchmark case IDs must be unique")
        object.__setattr__(self, "cases", cases)

    def run(self):
        """Execute cases in declared order; never discovers or selects plugins."""
        return ReferenceValidationBenchmarkSuiteReport(
            results=tuple(case.run() for case in self.cases)
        )


@dataclass(frozen=True)
class ReferenceValidationBenchmarkSuiteReport:
    """Aggregate machine-readable benchmark output."""

    results: tuple

    @property
    def case_count(self):
        return len(self.results)

    @property
    def all_contracts_valid(self):
        return bool(self.results) and all(item.all_contracts_valid for item in self.results)

    @property
    def tolerance_passed(self):
        outcomes = tuple(item.tolerance_passed for item in self.results)
        if not outcomes or any(item is None for item in outcomes):
            return None
        return all(outcomes)

    def as_dict(self):
        return {
            "schema_version": "1.0",
            "case_count": self.case_count,
            "all_contracts_valid": self.all_contracts_valid,
            "tolerance_passed": self.tolerance_passed,
            "results": [item.as_dict() for item in self.results],
        }
