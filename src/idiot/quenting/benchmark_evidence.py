"""Portable, versioned archival bundles for Quenting benchmark evidence.

Bundles preserve JSON snapshots and verify content integrity. A digest is not
source authentication, a signature, proof of accuracy, or usage permission.
"""
import hashlib
import json

from .device_model import _non_empty
from .validation_benchmark import ReferenceValidationBenchmarkSuiteReport
from .benchmark_suite_regression import BenchmarkSuiteRegressionReport


BENCHMARK_EVIDENCE_SCHEMA_VERSION = "1.0"


def _canonical_json(value):
    """Return deterministic UTF-8-compatible JSON; reject non-finite numbers."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    )


def _json_snapshot(value, name):
    try:
        encoded = _canonical_json(value)
        return json.loads(encoded)
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain only finite JSON-compatible values".format(name)) from exc


def _require_object(value, name, required):
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(name))
    missing = set(required) - set(value)
    if missing:
        raise ValueError("{} is missing keys: {}".format(name, sorted(missing)))


def _validate_suite(value, name):
    _require_object(value, name, (
        "schema_version", "case_count", "all_contracts_valid",
        "tolerance_passed", "results",
    ))
    if value["schema_version"] != "1.0":
        raise ValueError("{} has an unsupported suite schema version".format(name))
    if isinstance(value["case_count"], bool) or not isinstance(value["case_count"], int):
        raise ValueError("{} case_count must be an integer".format(name))
    if not isinstance(value["results"], list) or value["case_count"] != len(value["results"]):
        raise ValueError("{} case_count does not match results".format(name))
    if not isinstance(value["all_contracts_valid"], bool):
        raise ValueError("{} all_contracts_valid must be boolean".format(name))
    if value["tolerance_passed"] is not True and value["tolerance_passed"] is not False and value["tolerance_passed"] is not None:
        raise ValueError("{} tolerance_passed must be boolean or null".format(name))
    case_fields = (
        "case_id", "dataset_id", "dataset_version", "dataset_source",
        "manifest_digest", "evidence_classification", "model_id",
        "model_version", "device_id", "platform", "repetitions",
        "durations_seconds", "all_contracts_valid", "tolerance_passed",
        "validation_reports",
    )
    for index, report in enumerate(value["results"]):
        _require_object(report, "{}.results[{}]".format(name, index), case_fields)
        if not isinstance(report["validation_reports"], list):
            raise ValueError("{} validation_reports must be an array".format(name))
        if not isinstance(report["durations_seconds"], list):
            raise ValueError("{} durations_seconds must be an array".format(name))


def _validate_regression(value):
    _require_object(value, "regression_report", (
        "schema_version", "baseline_case_ids", "candidate_case_ids",
        "pair_count", "compatible", "threshold_passed", "issues",
        "pair_results",
    ))
    if value["schema_version"] != "1.0":
        raise ValueError("regression_report has an unsupported schema version")
    if not isinstance(value["baseline_case_ids"], list) or not isinstance(value["candidate_case_ids"], list):
        raise ValueError("regression case IDs must be arrays")
    if isinstance(value["pair_count"], bool) or not isinstance(value["pair_count"], int):
        raise ValueError("regression pair_count must be an integer")
    if not isinstance(value["pair_results"], list):
        raise ValueError("regression pair_results must be an array")
    if value["pair_count"] != len(value["pair_results"]):
        raise ValueError("regression pair_count does not match pair_results")
    for index, item in enumerate(value["pair_results"]):
        _require_object(item, "regression pair {}".format(index), ("pairing", "comparison"))
        _require_object(item["pairing"], "regression pairing", (
            "baseline_case_id", "candidate_case_id", "thresholds",
        ))
        _require_object(item["comparison"], "regression comparison", (
            "schema_version", "baseline_case_id", "candidate_case_id",
            "compatible", "issues", "thresholds", "comparisons",
            "threshold_passed",
        ))
        if not isinstance(item["pairing"]["thresholds"], list):
            raise ValueError("pairing thresholds must be an array")
        if not isinstance(item["comparison"]["thresholds"], list):
            raise ValueError("comparison thresholds must be an array")


class BenchmarkEvidenceBundle:
    """Immutable-by-interface, versioned snapshots of paired benchmark evidence."""

    __slots__ = (
        "_bundle_id", "_baseline_suite", "_candidate_suite",
        "_regression_report", "_content_digest",
    )

    def __init__(self, bundle_id, baseline_suite, candidate_suite,
                 regression_report, content_digest):
        self._bundle_id = _non_empty("bundle_id", bundle_id)
        self._baseline_suite = _json_snapshot(baseline_suite, "baseline_suite")
        self._candidate_suite = _json_snapshot(candidate_suite, "candidate_suite")
        self._regression_report = _json_snapshot(regression_report, "regression_report")
        self._content_digest = _non_empty("content_digest", content_digest)
        self._validate_payload()

    def _payload(self):
        return {
            "schema_version": BENCHMARK_EVIDENCE_SCHEMA_VERSION,
            "bundle_id": self._bundle_id,
            "baseline_suite": self._baseline_suite,
            "candidate_suite": self._candidate_suite,
            "regression_report": self._regression_report,
        }

    def _validate_payload(self):
        _validate_suite(self._baseline_suite, "baseline_suite")
        _validate_suite(self._candidate_suite, "candidate_suite")
        _validate_regression(self._regression_report)
        baseline_ids = [item["case_id"] for item in self._baseline_suite["results"]]
        candidate_ids = [item["case_id"] for item in self._candidate_suite["results"]]
        if self._regression_report["baseline_case_ids"] != baseline_ids:
            raise ValueError("regression baseline case order does not match archived suite")
        if self._regression_report["candidate_case_ids"] != candidate_ids:
            raise ValueError("regression candidate case order does not match archived suite")

    @property
    def bundle_id(self):
        return self._bundle_id

    @property
    def content_digest(self):
        return self._content_digest

    @property
    def baseline_suite(self):
        return _json_snapshot(self._baseline_suite, "baseline_suite")

    @property
    def candidate_suite(self):
        return _json_snapshot(self._candidate_suite, "candidate_suite")

    @property
    def regression_report(self):
        return _json_snapshot(self._regression_report, "regression_report")

    @classmethod
    def create(cls, bundle_id, baseline_suite, candidate_suite, regression_report):
        """Snapshot typed Q3.9/Q3.11 reports and calculate a deterministic digest."""
        if not isinstance(baseline_suite, ReferenceValidationBenchmarkSuiteReport):
            raise TypeError("baseline_suite must be a ReferenceValidationBenchmarkSuiteReport")
        if not isinstance(candidate_suite, ReferenceValidationBenchmarkSuiteReport):
            raise TypeError("candidate_suite must be a ReferenceValidationBenchmarkSuiteReport")
        if not isinstance(regression_report, BenchmarkSuiteRegressionReport):
            raise TypeError("regression_report must be a BenchmarkSuiteRegressionReport")
        payload = {
            "schema_version": BENCHMARK_EVIDENCE_SCHEMA_VERSION,
            "bundle_id": _non_empty("bundle_id", bundle_id),
            "baseline_suite": baseline_suite.as_dict(),
            "candidate_suite": candidate_suite.as_dict(),
            "regression_report": regression_report.as_dict(),
        }
        digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
        return cls(
            payload["bundle_id"], payload["baseline_suite"],
            payload["candidate_suite"], payload["regression_report"], digest,
        )

    def verify(self):
        """Return whether the stored snapshots match their recorded SHA-256 digest."""
        actual = hashlib.sha256(_canonical_json(self._payload()).encode("utf-8")).hexdigest()
        return actual == self._content_digest

    def to_dict(self):
        result = self._payload()
        result["content_digest"] = self._content_digest
        return _json_snapshot(result, "bundle")

    def to_json(self):
        """Serialize deterministically for portable storage or transport."""
        return _canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, value):
        """Restore a bundle after strict schema, structure and digest verification."""
        _require_object(value, "bundle", (
            "schema_version", "bundle_id", "baseline_suite",
            "candidate_suite", "regression_report", "content_digest",
        ))
        if set(value) != {
            "schema_version", "bundle_id", "baseline_suite",
            "candidate_suite", "regression_report", "content_digest",
        }:
            raise ValueError("bundle contains unsupported or unexpected top-level fields")
        if value["schema_version"] != BENCHMARK_EVIDENCE_SCHEMA_VERSION:
            raise ValueError("unsupported benchmark evidence schema version")
        payload = {key: value[key] for key in (
            "schema_version", "bundle_id", "baseline_suite",
            "candidate_suite", "regression_report",
        )}
        digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
        if digest != value["content_digest"]:
            raise ValueError("benchmark evidence content digest mismatch")
        return cls(
            value["bundle_id"], value["baseline_suite"],
            value["candidate_suite"], value["regression_report"], value["content_digest"],
        )

    @classmethod
    def from_json(cls, value):
        """Parse JSON while rejecting duplicate object keys and non-standard constants."""
        if not isinstance(value, str):
            raise TypeError("value must be JSON text")

        def unique_object(pairs):
            result = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("duplicate JSON object key: {}".format(key))
                result[key] = item
            return result

        def reject_constant(constant):
            raise ValueError("non-finite JSON constant is not permitted: {}".format(constant))

        parsed = json.loads(
            value, object_pairs_hook=unique_object, parse_constant=reject_constant,
        )
        return cls.from_dict(parsed)
