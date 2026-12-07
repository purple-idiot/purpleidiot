"""Q9.5 digital-twin correlation, evidence bundle and release gate tests."""
import unittest

from idiot.quenting import (
    CharacterizationBenchmarkManifest, CharacterizationBenchmarkProtocol,
    CharacterizationBenchmarkRun, CharacterizationEvidenceBundle,
    CharacterizationReleaseGate, DeviceDigitalTwin, DeviceParameter,
    DigitalTwinCorrelationAnalyzer, MeasurementRecord, ModelOutputSpec,
    PlatformModelCapabilities, PlatformModelOutput, PlatformModelResult,
    ReferenceDataset, ReferenceDatasetManifest, ReferenceOutputMapping,
)


class CharacterizationReleaseTests(unittest.TestCase):
    def setUp(self):
        self.device = DeviceDigitalTwin("device-a", "superconducting", 1)
        self.capabilities = PlatformModelCapabilities(
            "model-a", "1.0", "superconducting", (),
            (ModelOutputSpec("frequency", "GHz"),))
        self.dataset = ReferenceDataset(
            "measured-device-a", "2026.1", "superconducting",
            "calibration measurement batch A",
            (DeviceParameter("f01", 5.0, "GHz", "lab record",
                             uncertainty=0.1, method="spectroscopy",
                             recorded_at="2026-12-07T08:00:00Z"),),
            uncertainty_semantics="standard_uncertainty")
        self.manifest = ReferenceDatasetManifest(
            self.dataset, source_uri="https://lab.example/record/1",
            citation="Measurement batch A", publisher="Lab",
            license_terms="internal", retrieved_at="2026-12-07T08:05:00Z",
            evidence_classification="hardware_observation")
        self.result = PlatformModelResult(
            "model-a", "1.0", "device-a", "superconducting",
            (PlatformModelOutput("frequency", 5.01, "GHz", 0.02),),
            uncertainty_semantics="standard_uncertainty")
        self.mappings = (ReferenceOutputMapping(
            "f01", "frequency", "GHz", absolute_tolerance=0.02),)
        self.protocol = CharacterizationBenchmarkProtocol(
            "freq-protocol", "coherence.t1", "frequency", "GHz",
            (0, 1, 2), {"device": "device-a"}, 3, 11)
        env = {"python_version": "3.13", "quenting_version": "0.2.0",
               "platform": "superconducting", "adapter_id": "lab-adapter",
               "adapter_version": "1.0", "device_id": "device-a"}
        measurements = tuple(MeasurementRecord(
            "m{}".format(i), "exp-frequency", 5.0 + i * 0.001, "GHz",
            "instrument-a", "operator-a", "2026-12-07T08:00:0{}Z".format(i), 0.01)
            for i in range(3))
        run = CharacterizationBenchmarkRun(
            "run-a", self.protocol.content_digest, "hardware_observation",
            "lab batch A", measurements, env, "a" * 64)
        self.benchmark = CharacterizationBenchmarkManifest(self.protocol, (run,))
        self.analyzer = DigitalTwinCorrelationAnalyzer()

    def correlate(self, **overrides):
        args = dict(capabilities=self.capabilities, device=self.device,
                    result=self.result, reference_manifest=self.manifest,
                    mappings=self.mappings, calibration_revision_id="a" * 64)
        args.update(overrides)
        return self.analyzer.correlate(**args)

    def test_measured_correlation_preserves_uncertainty_and_calibration(self):
        report = self.correlate()
        self.assertTrue(report.valid)
        self.assertTrue(report.tolerance_passed)
        value = report.comparisons[0]
        self.assertAlmostEqual(value.absolute_error, 0.01)
        self.assertAlmostEqual(value.relative_error_percent, 0.2)
        self.assertAlmostEqual(value.error_to_reference_uncertainty_ratio, 0.1)
        self.assertEqual(value.reference_uncertainty, 0.1)
        self.assertEqual(value.model_uncertainty, 0.02)
        self.assertEqual(report.calibration_revision_id, "a" * 64)

    def test_synthetic_reference_is_classified_but_not_release_eligible(self):
        synthetic = ReferenceDatasetManifest(
            self.dataset, evidence_classification="synthetic")
        report = self.correlate(reference_manifest=synthetic)
        self.assertIn("evidence_classification_not_measured", report.issues)

    def test_device_model_and_platform_identity_mismatches_are_reported(self):
        wrong = PlatformModelResult(
            "other-model", "2", "other-device", "photonic",
            (PlatformModelOutput("frequency", 5.01, "GHz"),))
        report = self.correlate(result=wrong)
        self.assertIn("model_result_device_mismatch", report.issues)
        self.assertIn("model_result_platform_mismatch", report.issues)
        self.assertIn("model_result_identity_mismatch", report.issues)

    def test_missing_explicit_tolerance_blocks_release(self):
        mapping = (ReferenceOutputMapping("f01", "frequency", "GHz"),)
        report = self.correlate(mappings=mapping)
        self.assertIsNone(report.tolerance_passed)
        release, _ = CharacterizationReleaseGate().evaluate(report, self.benchmark)
        self.assertEqual(release.decision, "blocked")
        self.assertIn("explicit_tolerance_required_for_every_comparison", release.issues)

    def test_tolerance_failure_blocks_release(self):
        mapping = (ReferenceOutputMapping(
            "f01", "frequency", "GHz", absolute_tolerance=0.001),)
        report = self.correlate(mappings=mapping)
        release, _ = CharacterizationReleaseGate().evaluate(report, self.benchmark)
        self.assertEqual(release.decision, "blocked")
        self.assertIn("one_or_more_comparisons_outside_tolerance", release.issues)

    def test_release_gate_passes_with_measured_matching_benchmark(self):
        report = self.correlate()
        release, bundle = CharacterizationReleaseGate().evaluate(report, self.benchmark)
        self.assertEqual(release.decision, "passed")
        self.assertEqual(release.issues, ())
        self.assertTrue(bundle.verify())
        self.assertEqual(release.evidence_bundle_digest, bundle.content_digest)
        self.assertEqual(release.calibration_revision_id, "a" * 64)

    def test_benchmark_evidence_classification_must_match_correlation(self):
        protocol = self.protocol
        run = self.benchmark.runs[0]
        from idiot.quenting import CharacterizationBenchmarkRun
        other = CharacterizationBenchmarkRun(
            "synthetic-run", protocol.content_digest, "synthetic",
            "synthetic fixture", run.measurements, run.environment)
        manifest = CharacterizationBenchmarkManifest(protocol, (other,))
        release, _ = CharacterizationReleaseGate().evaluate(self.correlate(), manifest)
        self.assertEqual(release.decision, "blocked")
        self.assertIn("benchmark_evidence_classification_mismatch", release.issues)

    def test_benchmark_device_and_calibration_provenance_must_match(self):
        run = self.benchmark.runs[0]
        from idiot.quenting import CharacterizationBenchmarkRun
        wrong_device = CharacterizationBenchmarkRun(
            "wrong-device", self.protocol.content_digest, "hardware_observation",
            "lab batch A", run.measurements,
            dict(run.environment, device_id="other-device"), "a" * 64)
        wrong_device_manifest = CharacterizationBenchmarkManifest(
            self.protocol, (wrong_device,))
        release, _ = CharacterizationReleaseGate().evaluate(self.correlate(), wrong_device_manifest)
        self.assertIn("benchmark_device_mismatch", release.issues)
        wrong_calibration = CharacterizationBenchmarkRun(
            "wrong-calibration", self.protocol.content_digest, "hardware_observation",
            "lab batch A", run.measurements, run.environment, "b" * 64)
        wrong_cal_manifest = CharacterizationBenchmarkManifest(
            self.protocol, (wrong_calibration,))
        release, _ = CharacterizationReleaseGate().evaluate(self.correlate(), wrong_cal_manifest)
        self.assertIn("benchmark_calibration_revision_mismatch", release.issues)

    def test_bundle_round_trip_and_tamper_detection(self):
        report = self.correlate()
        _, bundle = CharacterizationReleaseGate().evaluate(report, self.benchmark)
        restored = CharacterizationEvidenceBundle.from_json(bundle.to_json())
        self.assertTrue(restored.verify())
        self.assertEqual(restored.content_digest, bundle.content_digest)
        payload = bundle.as_dict()
        payload["correlation_report"]["device_id"] = "tampered"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            CharacterizationEvidenceBundle.from_dict(payload)

    def test_unit_mismatch_and_incomplete_mapping_block_correlation(self):
        wrong = (ReferenceOutputMapping("f01", "frequency", "MHz",
                                        absolute_tolerance=1.0),)
        report = self.correlate(mappings=wrong)
        self.assertFalse(report.valid)
        self.assertIn("reference_mapping_unit_mismatch:f01@None", report.issues)

    def test_zero_reference_value_has_no_relative_error(self):
        zero_dataset = ReferenceDataset(
            "zero", "1", "superconducting", "measured zero",
            (DeviceParameter("f01", 0.0, "GHz", "measurement",
                             uncertainty=0.0),))
        zero_manifest = ReferenceDatasetManifest(
            zero_dataset, evidence_classification="user_measurement")
        zero_result = PlatformModelResult(
            "model-a", "1.0", "device-a", "superconducting",
            (PlatformModelOutput("frequency", 0.0, "GHz", 0.0),))
        report = self.correlate(reference_manifest=zero_manifest, result=zero_result)
        self.assertIsNone(report.comparisons[0].relative_error_percent)
        self.assertIsNone(report.comparisons[0].error_to_reference_uncertainty_ratio)


if __name__ == "__main__":
    unittest.main()
