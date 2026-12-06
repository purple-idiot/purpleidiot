"""Explicit, provenance-aware comparison of archived validation benchmarks.

Regression thresholds are caller supplied and expressed in each metric's exact
unit. Repetitions are paired by their recorded order; no aggregation or
statistical inference is performed.
"""
from dataclasses import asdict, dataclass
from .device_model import _finite_number, _non_empty
from .validation_benchmark import ReferenceValidationBenchmarkReport


@dataclass(frozen=True)
class BenchmarkRegressionThreshold:
    """Maximum absolute candidate-minus-baseline change for one exact metric."""

    reference_name: str
    output_name: str
    unit: str
    qubit: int
    maximum_absolute_change: float

    def __post_init__(self):
        object.__setattr__(self, "reference_name", _non_empty("reference_name", self.reference_name))
        object.__setattr__(self, "output_name", _non_empty("output_name", self.output_name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))
        if self.qubit is not None and (
            isinstance(self.qubit, bool) or not isinstance(self.qubit, int) or self.qubit < 0
        ):
            raise ValueError("qubit must be None or a non-negative integer")
        value = _finite_number("maximum_absolute_change", self.maximum_absolute_change)
        if value < 0:
            raise ValueError("maximum_absolute_change must be non-negative")
        object.__setattr__(self, "maximum_absolute_change", value)

    @property
    def metric_key(self):
        return (self.reference_name, self.output_name, self.qubit, self.unit)

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class BenchmarkRegressionValue:
    """Paired per-repetition delta for one mapped metric."""

    repetition: int
    reference_name: str
    output_name: str
    qubit: int
    unit: str
    baseline_value: float
    candidate_value: float
    difference: float
    absolute_change: float
    maximum_absolute_change: float = None
    within_threshold: bool = None

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class BenchmarkRegressionReport:
    """Comparison result; incompatible inputs never produce metric outcomes."""

    baseline_case_id: str
    candidate_case_id: str
    compatible: bool
    issues: tuple
    thresholds: tuple
    comparisons: tuple

    @property
    def threshold_passed(self):
        if not self.compatible or not self.comparisons:
            return None
        outcomes = tuple(item.within_threshold for item in self.comparisons)
        if any(item is None for item in outcomes):
            return None
        return all(outcomes)

    def as_dict(self):
        return {
            "schema_version": "1.0",
            "baseline_case_id": self.baseline_case_id,
            "candidate_case_id": self.candidate_case_id,
            "compatible": self.compatible,
            "issues": list(self.issues),
            "thresholds": [item.as_dict() for item in self.thresholds],
            "comparisons": [item.as_dict() for item in self.comparisons],
            "threshold_passed": self.threshold_passed,
        }


def _metric_key(item):
    return (item.reference_name, item.output_name, item.qubit, item.unit)


def _mapping_signature(report):
    return tuple(
        (
            item.reference_name, item.output_name, item.qubit, item.unit,
            item.absolute_tolerance,
        )
        for item in report.validation_reports[0].comparisons
    )


def compare_validation_benchmarks(baseline, candidate, thresholds):
    """Compare two explicitly paired Q3.9 reports without implicit aggregation.

    Dataset identity/version/source, manifest digest, evidence classification,
    model/device identity, platform, repetitions, mapping and uncertainty
    semantics must agree exactly. Thresholds are keyed by reference/output/
    qubit/unit; omitted thresholds remain unknown rather than passing.
    """
    for name, report in (("baseline", baseline), ("candidate", candidate)):
        if not isinstance(report, ReferenceValidationBenchmarkReport):
            raise TypeError("{} must be a ReferenceValidationBenchmarkReport".format(name))
    thresholds = tuple(thresholds)
    if any(not isinstance(item, BenchmarkRegressionThreshold) for item in thresholds):
        raise TypeError("thresholds must contain BenchmarkRegressionThreshold values")
    threshold_by_key = {}
    for item in thresholds:
        if item.metric_key in threshold_by_key:
            raise ValueError("duplicate regression threshold for {}".format(item.metric_key))
        threshold_by_key[item.metric_key] = item

    issues = []
    identity_fields = (
        "case_id", "dataset_id", "dataset_version", "dataset_source",
        "manifest_digest", "evidence_classification", "model_id",
        "model_version", "device_id", "platform", "repetitions",
    )
    for field in identity_fields:
        if getattr(baseline, field) != getattr(candidate, field):
            issues.append("{}_mismatch".format(field))

    if not baseline.validation_reports or not candidate.validation_reports:
        issues.append("missing_validation_reports")
    elif len(baseline.validation_reports) != baseline.repetitions or len(candidate.validation_reports) != candidate.repetitions:
        issues.append("repetition_report_count_mismatch")
    else:
        base_first = baseline.validation_reports[0]
        cand_first = candidate.validation_reports[0]
        for field in (
            "reference_uncertainty_semantics", "reference_coverage_factor",
            "model_uncertainty_semantics", "model_coverage_factor",
        ):
            if getattr(base_first, field) != getattr(cand_first, field):
                issues.append("{}_mismatch".format(field))
        if _mapping_signature(baseline) != _mapping_signature(candidate):
            issues.append("mapping_definition_mismatch")
        report_identity_fields = (
            "dataset_id", "dataset_version", "dataset_source", "model_id",
            "model_version", "device_id", "platform",
        )
        for index, (base_report, cand_report) in enumerate(zip(
            baseline.validation_reports, candidate.validation_reports
        )):
            for field in report_identity_fields:
                expected = getattr(baseline, field)
                if getattr(base_report, field) != expected or getattr(cand_report, field) != getattr(candidate, field):
                    issues.append("{}_report_identity_mismatch_at_repetition_{}".format(field, index + 1))
            if not base_report.valid or not cand_report.valid:
                issues.append("invalid_validation_report_at_repetition_{}".format(index + 1))
            if (
                base_report.reference_uncertainty_semantics != cand_report.reference_uncertainty_semantics
                or base_report.reference_coverage_factor != cand_report.reference_coverage_factor
                or base_report.model_uncertainty_semantics != cand_report.model_uncertainty_semantics
                or base_report.model_coverage_factor != cand_report.model_coverage_factor
            ):
                issues.append("uncertainty_metadata_mismatch_at_repetition_{}".format(index + 1))
            if tuple(_metric_key(item) for item in base_report.comparisons) != tuple(
                _metric_key(item) for item in cand_report.comparisons
            ):
                issues.append("metric_mapping_mismatch_at_repetition_{}".format(index + 1))

    metric_keys = set()
    if baseline.validation_reports:
        metric_keys = {_metric_key(item) for item in baseline.validation_reports[0].comparisons}
    unknown_thresholds = set(threshold_by_key) - metric_keys
    if unknown_thresholds:
        raise ValueError("thresholds contain unmapped metrics: {}".format(sorted(
            unknown_thresholds, key=repr
        )))

    if issues:
        return BenchmarkRegressionReport(
            baseline.case_id, candidate.case_id, False, tuple(dict.fromkeys(issues)),
            thresholds, (),
        )

    comparisons = []
    for repetition, (base_report, cand_report) in enumerate(zip(
        baseline.validation_reports, candidate.validation_reports
    ), 1):
        base_by_key = {_metric_key(item): item for item in base_report.comparisons}
        cand_by_key = {_metric_key(item): item for item in cand_report.comparisons}
        for key in base_by_key:
            before = base_by_key[key]
            after = cand_by_key[key]
            delta = after.model_value - before.model_value
            threshold = threshold_by_key.get(key)
            absolute = abs(delta)
            limit = None if threshold is None else threshold.maximum_absolute_change
            comparisons.append(BenchmarkRegressionValue(
                repetition, key[0], key[1], key[2], key[3],
                before.model_value, after.model_value, delta, absolute,
                limit, None if limit is None else absolute <= limit,
            ))

    return BenchmarkRegressionReport(
        baseline.case_id, candidate.case_id, True, (), thresholds, tuple(comparisons)
    )
