import json
import unittest

from idiot import quenting


class SuitePlugin:
    def __init__(self, value):
        self.value = value
        self._capabilities = quenting.PlatformModelCapabilities(
            "suite-regression-model", "1.0", "superconducting", (),
            (quenting.ModelOutputSpec("frequency", "GHz"),),
        )

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, device):
        return quenting.PlatformModelValidationReport(
            self.capabilities.model_id, device.device_id
        )

    def evaluate(self, device):
        return quenting.PlatformModelResult(
            self.capabilities.model_id, self.capabilities.version,
            device.device_id, device.platform,
            (quenting.PlatformModelOutput("frequency", self.value, "GHz"),),
        )


class BenchmarkSuiteRegressionTests(unittest.TestCase):
    def setUp(self):
        self.device = quenting.DeviceDigitalTwin("suite-device", "superconducting", 1)
        dataset = quenting.ReferenceDataset(
            "suite-reference", "v1", "superconducting", "synthetic fixture",
            (quenting.DeviceParameter("frequency_ref", 5.0, "GHz", "fixture"),),
        )
        self.manifest = quenting.ReferenceDatasetManifest(
            dataset, evidence_classification="synthetic"
        )
        self.mappings = (
            quenting.ReferenceOutputMapping(
                "frequency_ref", "frequency", "GHz", absolute_tolerance=0.1
            ),
        )

    def case_report(self, case_id, value):
        case = quenting.ReferenceValidationBenchmarkCase(
            case_id, SuitePlugin(value), self.device, self.manifest,
            self.mappings, repetitions=2,
        )
        return case.run()

    def threshold(self, limit=0.02):
        return quenting.BenchmarkRegressionThreshold(
            "frequency_ref", "frequency", "GHz", None, limit
        )

    def suite(self, *reports):
        return quenting.ReferenceValidationBenchmarkSuiteReport(tuple(reports))

    def pairing(self, case_id, threshold=None):
        thresholds = () if threshold is None else (threshold,)
        return quenting.BenchmarkSuiteRegressionPairing(
            case_id, case_id, thresholds
        )

    def test_explicit_pairing_order_not_suite_position_controls_comparison(self):
        baseline_a = self.case_report("case-a", 5.01)
        baseline_b = self.case_report("case-b", 5.03)
        candidate_a = self.case_report("case-a", 5.02)
        candidate_b = self.case_report("case-b", 5.04)
        result = quenting.compare_validation_benchmark_suites(
            self.suite(baseline_a, baseline_b),
            self.suite(candidate_b, candidate_a),
            (
                self.pairing("case-b", self.threshold()),
                self.pairing("case-a", self.threshold()),
            ),
        )
        self.assertTrue(result.compatible)
        self.assertTrue(result.threshold_passed)
        self.assertEqual(
            [item.pairing.baseline_case_id for item in result.pair_results],
            ["case-b", "case-a"],
        )
        self.assertEqual(result.pair_results[0].comparison.comparisons[0].baseline_value, 5.03)
        json.dumps(result.as_dict(), allow_nan=False)

    def test_unpaired_cases_are_reported_and_prevent_suite_pass(self):
        result = quenting.compare_validation_benchmark_suites(
            self.suite(self.case_report("case-a", 5.01), self.case_report("case-b", 5.02)),
            self.suite(self.case_report("case-a", 5.02), self.case_report("case-c", 5.03)),
            (self.pairing("case-a", self.threshold()),),
        )
        self.assertFalse(result.compatible)
        self.assertIsNone(result.threshold_passed)
        self.assertIn("unpaired_baseline_case:case-b", result.issues)
        self.assertIn("unpaired_candidate_case:case-c", result.issues)

    def test_unknown_pairing_ids_are_reported_without_fallback_matching(self):
        result = quenting.compare_validation_benchmark_suites(
            self.suite(self.case_report("case-a", 5.01)),
            self.suite(self.case_report("case-a", 5.02)),
            (self.pairing("not-a-case"),),
        )
        self.assertFalse(result.compatible)
        self.assertIn("pair_1_unknown_baseline_case:not-a-case", result.issues)
        self.assertIn("pair_1_unknown_candidate_case:not-a-case", result.issues)
        self.assertEqual(result.pair_results, ())

    def test_reused_case_pairings_are_rejected_and_reported(self):
        result = quenting.compare_validation_benchmark_suites(
            self.suite(self.case_report("case-a", 5.01), self.case_report("case-b", 5.01)),
            self.suite(self.case_report("case-a", 5.02), self.case_report("case-b", 5.02)),
            (
                self.pairing("case-a", self.threshold()),
                self.pairing("case-a", self.threshold()),
            ),
        )
        self.assertFalse(result.compatible)
        self.assertIn("pair_2_baseline_case_reused:case-a", result.issues)
        self.assertIn("pair_2_candidate_case_reused:case-a", result.issues)
        self.assertIn("unpaired_baseline_case:case-b", result.issues)
        self.assertIn("unpaired_candidate_case:case-b", result.issues)

    def test_missing_metric_threshold_stays_unknown_at_suite_level(self):
        result = quenting.compare_validation_benchmark_suites(
            self.suite(self.case_report("case-a", 5.01)),
            self.suite(self.case_report("case-a", 5.02)),
            (self.pairing("case-a"),),
        )
        self.assertTrue(result.compatible)
        self.assertIsNone(result.threshold_passed)
        self.assertTrue(all(
            item.within_threshold is None
            for item in result.pair_results[0].comparison.comparisons
        ))

    def test_exceeded_metric_threshold_fails_suite(self):
        result = quenting.compare_validation_benchmark_suites(
            self.suite(self.case_report("case-a", 5.01)),
            self.suite(self.case_report("case-a", 5.10)),
            (self.pairing("case-a", self.threshold(0.01)),),
        )
        self.assertTrue(result.compatible)
        self.assertFalse(result.threshold_passed)

    def test_incompatible_pair_is_surfaced_without_suite_success(self):
        baseline = self.case_report("case-a", 5.01)
        candidate = self.case_report("case-a", 5.02)
        changed = quenting.ReferenceValidationBenchmarkReport(
            candidate.case_id, candidate.dataset_id, candidate.dataset_version,
            candidate.dataset_source, "changed-digest", candidate.evidence_classification,
            candidate.model_id, candidate.model_version, candidate.device_id,
            candidate.platform, candidate.repetitions, candidate.durations_seconds,
            candidate.validation_reports,
        )
        result = quenting.compare_validation_benchmark_suites(
            self.suite(baseline), self.suite(changed),
            (self.pairing("case-a", self.threshold()),),
        )
        self.assertFalse(result.compatible)
        self.assertIsNone(result.threshold_passed)
        self.assertTrue(any("manifest_digest_mismatch" in issue for issue in result.issues))

    def test_malformed_suite_members_are_rejected(self):
        with self.assertRaises(TypeError):
            quenting.compare_validation_benchmark_suites(
                self.suite(object()), self.suite(self.case_report("case-a", 5.02)), ()
            )

    def test_pairing_validation_and_empty_pairings(self):
        with self.assertRaises(ValueError):
            quenting.BenchmarkSuiteRegressionPairing("", "case-a")
        with self.assertRaises(TypeError):
            quenting.BenchmarkSuiteRegressionPairing("case-a", "case-a", (object(),))
        result = quenting.compare_validation_benchmark_suites(
            self.suite(self.case_report("case-a", 5.01)),
            self.suite(self.case_report("case-a", 5.02)),
            (),
        )
        self.assertFalse(result.compatible)
        self.assertIn("no_case_pairings_supplied", result.issues)
        self.assertIn("unpaired_baseline_case:case-a", result.issues)


if __name__ == "__main__":
    unittest.main()
