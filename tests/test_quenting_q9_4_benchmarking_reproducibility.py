"""Q9.4 characterization benchmark fairness and reproducibility tests."""
import json
import unittest

from idiot.quenting import (
    CharacterizationBenchmarkManifest, CharacterizationBenchmarkProtocol,
    CharacterizationBenchmarkRun, MeasurementRecord,
    compare_characterization_runs,
)


class CharacterizationBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.protocol = CharacterizationBenchmarkProtocol(
            "t1-protocol-v1", "coherence.t1", "excited_state_population",
            "probability", (0.0, 10.0, 20.0), {"qubit": "q0", "shots": 1000},
            repetitions=3, random_seed=7)
        self.environment = {
            "python_version": "3.13.0", "quenting_version": "0.2.0",
            "platform": "test-platform", "adapter_id": "fake-adapter",
            "adapter_version": "1.0", "device_id": "device-1",
        }

    def run_record(self, run_id, values, classification="synthetic",
                   unit="probability", calibration="cal-r1"):
        measurements = tuple(MeasurementRecord(
            identifier="m{}".format(index), experiment_id="exp-t1",
            value=value, unit=unit, instrument_id="instrument-1",
            operator="operator-1", timestamp_utc="2026-12-07T08:00:0{}Z".format(index),
            uncertainty=0.01) for index, value in enumerate(values))
        return CharacterizationBenchmarkRun(
            run_id, self.protocol.content_digest, classification,
            "synthetic fixture batch", measurements, self.environment, calibration)

    def test_protocol_digest_is_deterministic_and_round_trips(self):
        restored = CharacterizationBenchmarkProtocol.from_dict(self.protocol.as_dict())
        self.assertEqual(restored.content_digest, self.protocol.content_digest)
        self.assertEqual(restored, self.protocol)

    def test_protocol_rejects_invalid_repetitions_and_nonfinite_sweep(self):
        with self.assertRaisesRegex(ValueError, "positive"):
            CharacterizationBenchmarkProtocol("p", "t", "m", "u", (1,), {}, 0)
        with self.assertRaisesRegex(ValueError, "finite"):
            CharacterizationBenchmarkProtocol("p", "t", "m", "u", (float("nan"),), {}, 1)

    def test_manifest_preserves_raw_data_environment_and_digest(self):
        baseline = self.run_record("baseline", (0.8, 0.81, 0.79))
        candidate = self.run_record("candidate", (0.82, 0.83, 0.81))
        manifest = CharacterizationBenchmarkManifest(self.protocol, (baseline, candidate))
        restored = CharacterizationBenchmarkManifest.from_json(manifest.to_json())
        self.assertTrue(restored.verify())
        self.assertEqual(restored.content_digest, manifest.content_digest)
        self.assertEqual(restored.runs[0].raw_data_digest, baseline.raw_data_digest)
        self.assertEqual(restored.runs[0].environment["adapter_id"], "fake-adapter")
        with self.assertRaisesRegex(TypeError, "immutable"):
            restored.protocol.context["qubit"] = "q9"
        with self.assertRaisesRegex(TypeError, "immutable"):
            restored.runs[0].environment["device_id"] = "tampered"

    def test_manifest_rejects_tampered_raw_data_and_digest(self):
        run = self.run_record("baseline", (0.8, 0.81, 0.79))
        payload = CharacterizationBenchmarkManifest(self.protocol, (run,)).as_dict()
        payload["runs"][0]["measurements"][0]["value"] = 0.1
        with self.assertRaisesRegex(ValueError, "raw measurement digest"):
            CharacterizationBenchmarkManifest.from_dict(payload)
        payload = CharacterizationBenchmarkManifest(self.protocol, (run,)).as_dict()
        payload["content_digest"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "content digest"):
            CharacterizationBenchmarkManifest.from_dict(payload)

    def test_comparison_requires_matching_protocol_classification_and_units(self):
        left = self.run_record("baseline", (0.8, 0.81, 0.79))
        right = self.run_record("candidate", (0.82, 0.83, 0.81))
        result = compare_characterization_runs(left, right, self.protocol)
        self.assertEqual(result.sample_count_baseline, 3)
        self.assertAlmostEqual(result.baseline_mean, 0.8)
        self.assertAlmostEqual(result.candidate_mean, 0.82)
        self.assertAlmostEqual(result.mean_delta, 0.02)
        self.assertAlmostEqual(result.relative_change_percent, 2.5)
        self.assertEqual(result.baseline_calibration_revision_id, "cal-r1")
        mixed = self.run_record("mixed", (0.82, 0.83, 0.81), "hardware_observation")
        with self.assertRaisesRegex(ValueError, "classifications must match"):
            compare_characterization_runs(left, mixed, self.protocol)

    def test_comparison_rejects_unspecified_evidence_and_incompatible_units(self):
        left = self.run_record("baseline", (0.8, 0.81, 0.79), "unspecified")
        right = self.run_record("candidate", (0.82, 0.83, 0.81), "unspecified")
        with self.assertRaisesRegex(ValueError, "unspecified"):
            compare_characterization_runs(left, right, self.protocol)
        wrong_unit = self.run_record("wrong", (0.82, 0.83, 0.81), unit="us")
        valid = self.run_record("valid", (0.8, 0.81, 0.79))
        with self.assertRaisesRegex(ValueError, "unit"):
            compare_characterization_runs(valid, wrong_unit, self.protocol)

    def test_zero_baseline_has_no_invented_relative_percentage(self):
        zero_protocol = CharacterizationBenchmarkProtocol(
            "zero", "readout.assignment", "success", "count", (0,), {},
            repetitions=2)
        env = self.environment
        def build(run_id, values):
            records = tuple(MeasurementRecord(
                "m{}".format(i), "exp", value, "count", "inst", "operator",
                "2026-12-07T08:00:0{}Z".format(i), 0.0) for i, value in enumerate(values))
            return CharacterizationBenchmarkRun(
                run_id, zero_protocol.content_digest, "synthetic", "fixture",
                records, env)
        result = compare_characterization_runs(
            build("base", (0, 0)), build("candidate", (1, 1)), zero_protocol)
        self.assertIsNone(result.relative_change_percent)

    def test_manifest_rejects_missing_environment_provenance(self):
        run = self.run_record("baseline", (0.8, 0.81, 0.79))
        with self.assertRaisesRegex(ValueError, "missing fields"):
            bad = CharacterizationBenchmarkRun(
                "bad", self.protocol.content_digest, "synthetic", "fixture",
                run.measurements, {"python_version": "3.13"})
            CharacterizationBenchmarkManifest(self.protocol, (bad,))

    def test_duplicate_json_keys_and_unknown_schema_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "invalid"):
            CharacterizationBenchmarkManifest.from_json('{"schema_version":"1.0","schema_version":"1.0"}')
        payload = CharacterizationBenchmarkManifest(
            self.protocol, (self.run_record("baseline", (0.8, 0.81, 0.79)),)).as_dict()
        payload["schema_version"] = "99.0"
        with self.assertRaisesRegex(ValueError, "unsupported"):
            CharacterizationBenchmarkManifest.from_dict(payload)


if __name__ == "__main__":
    unittest.main()
