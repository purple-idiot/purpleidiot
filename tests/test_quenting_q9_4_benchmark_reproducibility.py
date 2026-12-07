"""Q9.4 protocol, raw-data provenance and reproducibility manifest tests."""
import hashlib
import unittest

from idiot.quenting import (
    BenchmarkComparabilityReport, BenchmarkProtocol, EnvironmentFingerprint,
    RawDataReference, ReproducibilityManifest, compare_benchmark_manifests,
)


class BenchmarkReproducibilityTests(unittest.TestCase):
    def setUp(self):
        self.protocol = BenchmarkProtocol(
            "t1-characterization", "1.0", "t1_relaxation", "1.0",
            {"delays_us": [1, 2, 4, 8], "readout": "ground_excited"},
            5, 1024, 17, {"time": "us", "signal": "arb"},
            "weighted_exponential_decay", {"confidence": 0.95},
            "synthetic",
        )
        self.environment = EnvironmentFingerprint(
            "3.12.1", "CPython", "Ubuntu 24.04", "x86_64",
            {"purple-idiot": "0.2.0", "numpy": "2.1.0"},
            "deterministic-simulator", "1.2", "local-adapter", "1.0",
        )
        self.raw = b"t_us,signal\n1,0.91\n2,0.82\n"
        self.reference = RawDataReference.from_bytes(
            "raw-run-001", self.raw, "text/csv", "lab-export-001",
            "2026-12-07T10:00:00Z", "synthetic",
        )

    def manifest(self, protocol=None, environment=None, raw=None, code="abc123",
                 calibrations=("cal-001",), manifest_id="run-001"):
        return ReproducibilityManifest.create(
            manifest_id, protocol or self.protocol, (raw or self.reference,),
            environment or self.environment, "2026-12-07T10:05:00Z",
            "operator-a", code, calibrations,
        )

    def test_raw_data_reference_hashes_bytes_and_detects_changes(self):
        self.assertEqual(self.reference.content_sha256, hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(self.reference.size_bytes, len(self.raw))
        self.assertTrue(self.reference.verify(self.raw))
        self.assertFalse(self.reference.verify(self.raw + b"tampered"))
        self.assertFalse(self.reference.verify("not bytes"))

    def test_manifest_round_trip_and_digest_are_deterministic(self):
        manifest = self.manifest()
        restored = ReproducibilityManifest.from_json(manifest.to_json())
        self.assertTrue(manifest.verify())
        self.assertTrue(restored.verify())
        self.assertEqual(restored.as_dict(), manifest.as_dict())
        self.assertEqual(restored.content_digest, manifest.content_digest)

    def test_protocol_and_environment_are_snapshot_isolated(self):
        payload = self.protocol.as_dict()
        payload["parameters"]["delays_us"].append(99)
        self.assertEqual(self.protocol.as_dict()["parameters"]["delays_us"], [1, 2, 4, 8])
        env = self.environment.as_dict()
        env["package_versions"]["numpy"] = "changed"
        self.assertEqual(self.environment.as_dict()["package_versions"]["numpy"], "2.1.0")

    def test_protocol_validation_rejects_invalid_repetitions_and_nonfinite(self):
        with self.assertRaises(ValueError):
            BenchmarkProtocol("p", "1", "t1", "1", {}, 0, None, None,
                              {"signal": "V"}, "fit", {}, "synthetic")
        with self.assertRaises(ValueError):
            BenchmarkProtocol("p", "1", "t1", "1", {"bad": float("nan")},
                              1, None, None, {"signal": "V"}, "fit", {}, "synthetic")

    def test_manifest_tampering_is_rejected(self):
        payload = self.manifest().as_dict()
        payload["code_revision"] = "tampered"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            ReproducibilityManifest.from_dict(payload)

    def test_duplicate_json_keys_and_nonfinite_values_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
            ReproducibilityManifest.from_json('{"schema_version":"1.0","schema_version":"1.0"}')
        with self.assertRaises(ValueError):
            ReproducibilityManifest.from_json('{"value":NaN}')

    def test_comparability_ignores_code_revision_but_requires_same_protocol_and_toolchain(self):
        baseline = self.manifest(code="commit-a")
        candidate = self.manifest(code="commit-b", manifest_id="run-002")
        result = compare_benchmark_manifests(baseline, candidate)
        self.assertTrue(result.compatible)
        self.assertIsInstance(result, BenchmarkComparabilityReport)
        changed_env = EnvironmentFingerprint(
            "3.13.0", "CPython", "Ubuntu 24.04", "x86_64",
            {"purple-idiot": "0.2.0", "numpy": "2.1.0"},
            "deterministic-simulator", "1.2", "local-adapter", "1.0",
        )
        result = compare_benchmark_manifests(
            baseline, self.manifest(environment=changed_env, manifest_id="run-003"))
        self.assertFalse(result.compatible)
        self.assertIn("python_version_mismatch", result.environment_issues)

    def test_comparability_rejects_protocol_and_calibration_differences(self):
        changed = BenchmarkProtocol(
            "t1-characterization", "1.0", "t1_relaxation", "1.0",
            {"delays_us": [1, 2, 4, 16], "readout": "ground_excited"},
            5, 1024, 17, {"time": "us", "signal": "arb"},
            "weighted_exponential_decay", {"confidence": 0.95}, "synthetic",
        )
        result = compare_benchmark_manifests(
            self.manifest(), self.manifest(protocol=changed, manifest_id="run-004"))
        self.assertFalse(result.compatible)
        self.assertIn("parameters_mismatch", result.protocol_issues)
        result = compare_benchmark_manifests(
            self.manifest(), self.manifest(calibrations=("cal-002",), manifest_id="run-005"))
        self.assertFalse(result.compatible)
        self.assertIn("calibration_revision_ids_mismatch", result.environment_issues)

    def test_evidence_classification_must_not_be_mixed(self):
        measured = RawDataReference.from_bytes(
            "raw-run-002", b"measured", "application/octet-stream",
            "instrument-export-002", "2026-12-07T10:00:00Z", "measured",
        )
        result = compare_benchmark_manifests(
            self.manifest(), self.manifest(raw=measured, manifest_id="run-006"))
        self.assertFalse(result.compatible)
        self.assertIn("evidence_classification_mismatch", result.evidence_issues)

    def test_unique_raw_and_calibration_ids_and_timezone_required(self):
        with self.assertRaises(ValueError):
            ReproducibilityManifest.create(
                "bad", self.protocol, (self.reference, self.reference),
                self.environment, "2026-12-07T10:05:00Z", "operator", "abc", (),
            )
        with self.assertRaises(ValueError):
            self.manifest(calibrations=("cal-1", "cal-1"))
        with self.assertRaises(ValueError):
            RawDataReference.from_bytes(
                "bad-time", b"x", "text/plain", "source",
                "2026-12-07T10:00:00", "synthetic",
            )


if __name__ == "__main__":
    unittest.main()
