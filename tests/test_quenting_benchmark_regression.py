import json
import unittest

from idiot import quenting


class BenchmarkPlugin:
    def __init__(self, value):
        self.value = value
        self._capabilities = quenting.PlatformModelCapabilities(
            "regression-model", "1.0", "superconducting", (),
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


class BenchmarkRegressionTests(unittest.TestCase):
    def setUp(self):
        self.device = quenting.DeviceDigitalTwin("device-a", "superconducting", 1)
        self.dataset = quenting.ReferenceDataset(
            "regression-data", "v1", "superconducting",
            "synthetic fixture",
            (quenting.DeviceParameter("frequency_ref", 5.0, "GHz", "fixture"),),
        )
        self.manifest = quenting.ReferenceDatasetManifest(
            self.dataset, evidence_classification="synthetic"
        )
        self.mappings = (
            quenting.ReferenceOutputMapping(
                "frequency_ref", "frequency", "GHz", absolute_tolerance=0.1
            ),
        )

    def report(self, value, case_id="case-a", manifest=None, mappings=None, repetitions=2):
        case = quenting.ReferenceValidationBenchmarkCase(
            case_id, BenchmarkPlugin(value), self.device,
            manifest or self.manifest, mappings or self.mappings, repetitions,
        )
        return case.run()

    def threshold(self, limit=0.02):
        return quenting.BenchmarkRegressionThreshold(
            "frequency_ref", "frequency", "GHz", None, limit
        )

    def test_explicit_threshold_and_paired_repetitions(self):
        baseline = self.report(5.01)
        candidate = self.report(5.02)
        result = quenting.compare_validation_benchmarks(
            baseline, candidate, (self.threshold(0.02),)
        )
        self.assertTrue(result.compatible)
        self.assertTrue(result.threshold_passed)
        self.assertEqual(len(result.comparisons), 2)
        self.assertAlmostEqual(result.comparisons[0].difference, 0.01)
        json.dumps(result.as_dict(), allow_nan=False)

    def test_missing_threshold_remains_unknown(self):
        result = quenting.compare_validation_benchmarks(
            self.report(5.01), self.report(5.02), ()
        )
        self.assertTrue(result.compatible)
        self.assertIsNone(result.threshold_passed)
        self.assertTrue(all(item.within_threshold is None for item in result.comparisons))

    def test_exceeded_threshold_fails_without_direction_assumption(self):
        result = quenting.compare_validation_benchmarks(
            self.report(5.01), self.report(5.10), (self.threshold(0.02),)
        )
        self.assertFalse(result.threshold_passed)
        self.assertGreater(result.comparisons[0].absolute_change, 0.02)

    def test_changed_manifest_digest_is_incompatible(self):
        other_dataset = quenting.ReferenceDataset(
            "regression-data", "v1", "superconducting",
            "synthetic fixture",
            (quenting.DeviceParameter("frequency_ref", 5.001, "GHz", "fixture"),),
        )
        other_manifest = quenting.ReferenceDatasetManifest(
            other_dataset, evidence_classification="synthetic"
        )
        result = quenting.compare_validation_benchmarks(
            self.report(5.01), self.report(5.02, manifest=other_manifest), ()
        )
        self.assertFalse(result.compatible)
        self.assertIn("manifest_digest_mismatch", result.issues)
        self.assertEqual(result.comparisons, ())

    def test_dataset_evidence_model_and_case_identity_are_required(self):
        baseline = self.report(5.01)
        candidate = self.report(5.02, case_id="other-case")
        result = quenting.compare_validation_benchmarks(baseline, candidate, ())
        self.assertFalse(result.compatible)
        self.assertIn("case_id_mismatch", result.issues)

    def test_repetition_count_must_match(self):
        result = quenting.compare_validation_benchmarks(
            self.report(5.01, repetitions=2),
            self.report(5.02, repetitions=1), (),
        )
        self.assertFalse(result.compatible)
        self.assertIn("repetitions_mismatch", result.issues)

    def test_mapping_and_tolerance_definition_must_match(self):
        changed = (
            quenting.ReferenceOutputMapping(
                "frequency_ref", "frequency", "GHz", absolute_tolerance=0.2
            ),
        )
        result = quenting.compare_validation_benchmarks(
            self.report(5.01), self.report(5.02, mappings=changed), ()
        )
        self.assertFalse(result.compatible)
        self.assertIn("mapping_definition_mismatch", result.issues)

    def test_threshold_unit_and_metric_are_exact(self):
        wrong = quenting.BenchmarkRegressionThreshold(
            "frequency_ref", "frequency", "MHz", None, 1.0
        )
        with self.assertRaises(ValueError):
            quenting.compare_validation_benchmarks(
                self.report(5.01), self.report(5.02), (wrong,)
            )

    def test_invalid_thresholds_rejected(self):
        with self.assertRaises(ValueError):
            self.threshold(-1)
        with self.assertRaises(ValueError):
            quenting.compare_validation_benchmarks(
                self.report(5.01), self.report(5.02),
                (self.threshold(), self.threshold()),
            )


if __name__ == "__main__":
    unittest.main()
