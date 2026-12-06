import json
import unittest

from idiot import quenting


class EvidencePlugin:
    def __init__(self, value):
        self.value = value
        self._capabilities = quenting.PlatformModelCapabilities(
            "evidence-model", "1.0", "superconducting", (),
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


class BenchmarkEvidenceBundleTests(unittest.TestCase):
    def setUp(self):
        device = quenting.DeviceDigitalTwin("evidence-device", "superconducting", 1)
        dataset = quenting.ReferenceDataset(
            "evidence-reference", "v1", "superconducting", "synthetic fixture",
            (quenting.DeviceParameter("frequency_ref", 5.0, "GHz", "fixture"),),
        )
        manifest = quenting.ReferenceDatasetManifest(
            dataset, evidence_classification="synthetic"
        )
        mappings = (
            quenting.ReferenceOutputMapping(
                "frequency_ref", "frequency", "GHz", absolute_tolerance=0.1
            ),
        )

        def report(value):
            case = quenting.ReferenceValidationBenchmarkCase(
                "case-a", EvidencePlugin(value), device, manifest, mappings,
                repetitions=2,
            )
            return case.run()

        self.baseline = quenting.ReferenceValidationBenchmarkSuiteReport(
            (report(5.01),)
        )
        self.candidate = quenting.ReferenceValidationBenchmarkSuiteReport(
            (report(5.02),)
        )
        pairing = quenting.BenchmarkSuiteRegressionPairing(
            "case-a", "case-a",
            (quenting.BenchmarkRegressionThreshold(
                "frequency_ref", "frequency", "GHz", None, 0.02,
            ),),
        )
        self.regression = quenting.compare_validation_benchmark_suites(
            self.baseline, self.candidate, (pairing,),
        )

    def make_bundle(self):
        return quenting.BenchmarkEvidenceBundle.create(
            "release-candidate-1", self.baseline, self.candidate, self.regression,
        )

    def test_round_trip_preserves_reports_pairings_thresholds_and_digest(self):
        bundle = self.make_bundle()
        restored = quenting.BenchmarkEvidenceBundle.from_json(bundle.to_json())
        self.assertTrue(bundle.verify())
        self.assertTrue(restored.verify())
        self.assertEqual(restored.to_dict(), bundle.to_dict())
        pairing = restored.regression_report["pair_results"][0]["pairing"]
        self.assertEqual(pairing["baseline_case_id"], "case-a")
        self.assertEqual(pairing["thresholds"][0]["maximum_absolute_change"], 0.02)
        self.assertEqual(restored.baseline_suite["results"][0]["evidence_classification"], "synthetic")

    def test_digest_is_deterministic_for_same_snapshots(self):
        first = self.make_bundle()
        second = quenting.BenchmarkEvidenceBundle.create(
            "release-candidate-1", self.baseline, self.candidate, self.regression,
        )
        self.assertEqual(first.content_digest, second.content_digest)
        self.assertEqual(first.to_json(), second.to_json())

    def test_tampered_payload_is_rejected(self):
        value = self.make_bundle().to_dict()
        value["baseline_suite"]["results"][0]["dataset_source"] = "changed"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            quenting.BenchmarkEvidenceBundle.from_dict(value)

    def test_unsupported_schema_is_rejected(self):
        value = self.make_bundle().to_dict()
        value["schema_version"] = "99.0"
        with self.assertRaisesRegex(ValueError, "unsupported"):
            quenting.BenchmarkEvidenceBundle.from_dict(value)

    def test_unknown_top_level_fields_are_rejected(self):
        value = self.make_bundle().to_dict()
        value["plugin"] = "must-not-be-loaded"
        with self.assertRaisesRegex(ValueError, "unexpected"):
            quenting.BenchmarkEvidenceBundle.from_dict(value)

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
            quenting.BenchmarkEvidenceBundle.from_json('{"schema_version":"1.0","schema_version":"1.0"}')

    def test_non_finite_values_are_rejected(self):
        value = self.make_bundle().to_dict()
        value["baseline_suite"]["results"][0]["durations_seconds"][0] = float("nan")
        with self.assertRaises(ValueError):
            quenting.BenchmarkEvidenceBundle.from_dict(value)

    def test_snapshot_accessors_do_not_expose_mutable_internal_state(self):
        bundle = self.make_bundle()
        snapshot = bundle.baseline_suite
        snapshot["results"][0]["case_id"] = "mutated"
        self.assertEqual(bundle.baseline_suite["results"][0]["case_id"], "case-a")
        self.assertTrue(bundle.verify())


if __name__ == "__main__":
    unittest.main()
