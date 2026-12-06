"""Explicit suite-level orchestration for archived benchmark regression reports.

Case pairings and metric thresholds are supplied by the caller. No case
matching, ordering inference, aggregation or statistical inference is done.
"""
from dataclasses import dataclass

from .device_model import _non_empty
from .validation_benchmark import (
    ReferenceValidationBenchmarkReport,
    ReferenceValidationBenchmarkSuiteReport,
)
from .benchmark_regression import (
    BenchmarkRegressionReport,
    BenchmarkRegressionThreshold,
    compare_validation_benchmarks,
)


@dataclass(frozen=True)
class BenchmarkSuiteRegressionPairing:
    """One explicit baseline/candidate case pair and its metric thresholds."""

    baseline_case_id: str
    candidate_case_id: str
    thresholds: tuple = ()

    def __post_init__(self):
        object.__setattr__(
            self, "baseline_case_id",
            _non_empty("baseline_case_id", self.baseline_case_id),
        )
        object.__setattr__(
            self, "candidate_case_id",
            _non_empty("candidate_case_id", self.candidate_case_id),
        )
        thresholds = tuple(self.thresholds)
        if any(not isinstance(item, BenchmarkRegressionThreshold) for item in thresholds):
            raise TypeError("thresholds must contain BenchmarkRegressionThreshold values")
        object.__setattr__(self, "thresholds", thresholds)

    def as_dict(self):
        return {
            "baseline_case_id": self.baseline_case_id,
            "candidate_case_id": self.candidate_case_id,
            "thresholds": [item.as_dict() for item in self.thresholds],
        }


@dataclass(frozen=True)
class BenchmarkSuiteRegressionPairResult:
    """Result for one caller-declared suite pairing."""

    pairing: BenchmarkSuiteRegressionPairing
    comparison: BenchmarkRegressionReport

    def as_dict(self):
        return {
            "pairing": self.pairing.as_dict(),
            "comparison": self.comparison.as_dict(),
        }


@dataclass(frozen=True)
class BenchmarkSuiteRegressionReport:
    """Ordered suite comparison with explicit coverage and unresolved issues."""

    baseline_case_ids: tuple
    candidate_case_ids: tuple
    pair_results: tuple
    issues: tuple

    @property
    def compatible(self):
        return not self.issues and bool(self.pair_results) and all(
            item.comparison.compatible for item in self.pair_results
        )

    @property
    def threshold_passed(self):
        if not self.compatible:
            return None
        outcomes = tuple(item.comparison.threshold_passed for item in self.pair_results)
        if not outcomes or any(item is None for item in outcomes):
            return None
        return all(outcomes)

    def as_dict(self):
        return {
            "schema_version": "1.0",
            "baseline_case_ids": list(self.baseline_case_ids),
            "candidate_case_ids": list(self.candidate_case_ids),
            "pair_count": len(self.pair_results),
            "compatible": self.compatible,
            "threshold_passed": self.threshold_passed,
            "issues": list(self.issues),
            "pair_results": [item.as_dict() for item in self.pair_results],
        }


def compare_validation_benchmark_suites(baseline, candidate, pairings):
    """Compare two suite reports using only the supplied one-to-one pairings.

    Every case in both suites must appear exactly once. Pairing order is
    retained. Missing, unknown, duplicated or reused case references are
    reported; no name-based or positional matching is attempted. Each valid
    pair delegates to the Q3.10 report comparator, so its provenance, model,
    device, mapping, uncertainty and threshold rules remain authoritative.
    """
    for name, report in (("baseline", baseline), ("candidate", candidate)):
        if not isinstance(report, ReferenceValidationBenchmarkSuiteReport):
            raise TypeError(
                "{} must be a ReferenceValidationBenchmarkSuiteReport".format(name)
            )
    if any(not isinstance(item, ReferenceValidationBenchmarkReport) for item in baseline.results):
        raise TypeError("baseline suite results must contain ReferenceValidationBenchmarkReport values")
    if any(not isinstance(item, ReferenceValidationBenchmarkReport) for item in candidate.results):
        raise TypeError("candidate suite results must contain ReferenceValidationBenchmarkReport values")
    pairings = tuple(pairings)
    if any(not isinstance(item, BenchmarkSuiteRegressionPairing) for item in pairings):
        raise TypeError("pairings must contain BenchmarkSuiteRegressionPairing values")

    baseline_ids = tuple(item.case_id for item in baseline.results)
    candidate_ids = tuple(item.case_id for item in candidate.results)
    issues = []
    if len(baseline_ids) != len(set(baseline_ids)):
        issues.append("duplicate_baseline_case_ids")
    if len(candidate_ids) != len(set(candidate_ids)):
        issues.append("duplicate_candidate_case_ids")

    baseline_by_id = {item.case_id: item for item in baseline.results}
    candidate_by_id = {item.case_id: item for item in candidate.results}
    used_baseline = set()
    used_candidate = set()
    pair_results = []

    for index, pairing in enumerate(pairings, 1):
        pair_issues = []
        if pairing.baseline_case_id not in baseline_by_id:
            pair_issues.append("pair_{}_unknown_baseline_case:{}".format(
                index, pairing.baseline_case_id
            ))
        if pairing.candidate_case_id not in candidate_by_id:
            pair_issues.append("pair_{}_unknown_candidate_case:{}".format(
                index, pairing.candidate_case_id
            ))
        if pairing.baseline_case_id in used_baseline:
            pair_issues.append("pair_{}_baseline_case_reused:{}".format(
                index, pairing.baseline_case_id
            ))
        if pairing.candidate_case_id in used_candidate:
            pair_issues.append("pair_{}_candidate_case_reused:{}".format(
                index, pairing.candidate_case_id
            ))
        if pair_issues:
            issues.extend(pair_issues)
            continue

        used_baseline.add(pairing.baseline_case_id)
        used_candidate.add(pairing.candidate_case_id)
        comparison = compare_validation_benchmarks(
            baseline_by_id[pairing.baseline_case_id],
            candidate_by_id[pairing.candidate_case_id],
            pairing.thresholds,
        )
        pair_results.append(BenchmarkSuiteRegressionPairResult(pairing, comparison))
        if not comparison.compatible:
            issues.extend(
                "pair_{}_{}".format(index, issue) for issue in comparison.issues
            )

    for case_id in baseline_ids:
        if case_id not in used_baseline:
            issues.append("unpaired_baseline_case:{}".format(case_id))
    for case_id in candidate_ids:
        if case_id not in used_candidate:
            issues.append("unpaired_candidate_case:{}".format(case_id))
    if not pairings:
        issues.append("no_case_pairings_supplied")

    return BenchmarkSuiteRegressionReport(
        baseline_ids, candidate_ids, tuple(pair_results), tuple(dict.fromkeys(issues))
    )
