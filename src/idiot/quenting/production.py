"""Yield and production-readiness evidence analysis."""
import math
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DieOutcome:
    die_id: str
    passed: bool
    failure_codes: tuple = ()

    def __post_init__(self):
        if not isinstance(self.die_id, str) or not self.die_id.strip():
            raise ValueError("die_id must be a non-empty string")
        if not isinstance(self.passed, bool):
            raise TypeError("passed must be boolean")
        if isinstance(self.failure_codes, (str, bytes)):
            raise TypeError("failure_codes must be a sequence of code strings")
        codes = tuple(self.failure_codes)
        if any(not isinstance(code, str) or not code.strip() for code in codes):
            raise ValueError("failure codes must be non-empty strings")
        object.__setattr__(self, "failure_codes", codes)
        if self.passed and self.failure_codes:
            raise ValueError("passing die cannot contain failure codes")


@dataclass(frozen=True)
class YieldReport:
    total: int
    passed: int
    failed: int
    yield_fraction: float
    confidence_low_95: float
    confidence_high_95: float
    failure_codes: dict

    def as_dict(self):
        return {
            "total": self.total, "passed": self.passed, "failed": self.failed,
            "yield_fraction": self.yield_fraction,
            "confidence_interval_95": [self.confidence_low_95, self.confidence_high_95],
            "failure_codes": dict(self.failure_codes),
        }


class YieldAnalyzer:
    """Computes observed yield and Wilson score confidence bounds."""
    def analyze(self, outcomes):
        outcomes = tuple(outcomes)
        if not outcomes:
            raise ValueError("at least one die outcome is required")
        if any(not isinstance(item, DieOutcome) for item in outcomes):
            raise TypeError("outcomes must contain DieOutcome records")
        ids = [item.die_id for item in outcomes]
        if len(ids) != len(set(ids)):
            raise ValueError("die identifiers must be unique")
        total = len(outcomes)
        passed = sum(1 for item in outcomes if item.passed)
        failed = total - passed
        p = passed / total
        z = 1.959963984540054
        denominator = 1.0 + z * z / total
        center = (p + z * z / (2.0 * total)) / denominator
        margin = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total) / denominator
        failure_codes = {}
        for item in outcomes:
            for code in item.failure_codes:
                failure_codes[code] = failure_codes.get(code, 0) + 1
        return YieldReport(total, passed, failed, p, max(0.0, center - margin),
                           min(1.0, center + margin), failure_codes)


@dataclass(frozen=True)
class ProductionEvidence:
    process_flow_reviewed: bool = False
    physical_characterization_complete: bool = False
    reliability_assessment_complete: bool = False
    quality_system_reviewed: bool = False
    foundry_process_qualified: bool = False
    independent_approval: bool = False

    def __post_init__(self):
        for name in (
            "process_flow_reviewed", "physical_characterization_complete",
            "reliability_assessment_complete", "quality_system_reviewed",
            "foundry_process_qualified", "independent_approval",
        ):
            if not isinstance(getattr(self, name), bool):
                raise TypeError("{} must be boolean".format(name))


@dataclass(frozen=True)
class ProductionReadinessReport:
    ready: bool
    checks: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "ready": self.ready,
            "checks": [{"name": name, "passed": passed} for name, passed in self.checks],
            "warnings": list(self.warnings),
        }


class ProductionReadiness:
    """Evidence checklist only; never certifies or authorizes manufacturing."""
    REQUIRED = (
        "process_flow_reviewed",
        "physical_characterization_complete",
        "reliability_assessment_complete",
        "quality_system_reviewed",
        "foundry_process_qualified",
        "independent_approval",
    )

    def evaluate(self, evidence):
        if not isinstance(evidence, ProductionEvidence):
            raise TypeError("evidence must be ProductionEvidence")
        checks = tuple((name, bool(getattr(evidence, name))) for name in self.REQUIRED)
        return ProductionReadinessReport(
            all(passed for _, passed in checks), checks,
            ("This checklist summarizes supplied evidence; it is not certification or production authorization.",),
        )


@dataclass(frozen=True)
class ReliabilityObservation:
    device_id: str
    exposure_hours: float
    failures: int
    condition: str

    def __post_init__(self):
        if not isinstance(self.device_id, str) or not self.device_id.strip():
            raise ValueError("device_id must be a non-empty string")
        if not isinstance(self.condition, str) or not self.condition.strip():
            raise ValueError("condition must be a non-empty string")
        if (isinstance(self.exposure_hours, bool) or
                not isinstance(self.exposure_hours, (int, float)) or
                not math.isfinite(self.exposure_hours) or self.exposure_hours <= 0):
            raise ValueError("exposure_hours must be finite and positive")
        if isinstance(self.failures, bool) or not isinstance(self.failures, int) or self.failures < 0:
            raise ValueError("failures must be a non-negative integer")


@dataclass(frozen=True)
class ReliabilityReport:
    sample_count: int
    total_exposure_hours: float
    failures: int
    observed_mtbf_hours: Optional[float]
    failure_rate_per_hour: float
    failure_conditions: dict

    def as_dict(self):
        return {
            "sample_count": self.sample_count,
            "total_exposure_hours": self.total_exposure_hours,
            "failures": self.failures,
            "observed_mtbf_hours": self.observed_mtbf_hours,
            "failure_rate_per_hour": self.failure_rate_per_hour,
            "failure_conditions": dict(self.failure_conditions),
        }


class ReliabilityAnalyzer:
    """Summarizes supplied exposure/failure observations; not a qualification test."""
    def analyze(self, observations):
        observations = tuple(observations)
        if not observations:
            raise ValueError("at least one reliability observation is required")
        if any(not isinstance(item, ReliabilityObservation) for item in observations):
            raise TypeError("observations must contain ReliabilityObservation records")
        exposure = sum(item.exposure_hours for item in observations)
        failures = sum(item.failures for item in observations)
        failure_rate = failures / exposure
        mtbf = exposure / failures if failures else None
        conditions = {}
        for item in observations:
            if item.failures:
                conditions[item.condition] = conditions.get(item.condition, 0) + item.failures
        return ReliabilityReport(
            len(observations), exposure, failures, mtbf, failure_rate, conditions
        )
