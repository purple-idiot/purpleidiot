"""Tests for deterministic Q12 evidence indexing into manufacturing review."""
from dataclasses import replace
import json
import unittest

from idiot.quenting import (
    ManufacturingHandoffManifest,
    build_manufacturing_handoff_manifest,
)
from test_quenting_q12_5_evidence import _bundle


class ManufacturingHandoffTests(unittest.TestCase):
    def test_verified_q12_bundle_produces_deterministic_review_manifest(self):
        bundle = _bundle()
        first = build_manufacturing_handoff_manifest(bundle)
        second = build_manufacturing_handoff_manifest(_bundle())
        self.assertEqual(first.manifest_digest, second.manifest_digest)
        self.assertEqual(first.to_json(), second.to_json())
        self.assertEqual(first.source_bundle_digest, bundle.bundle_digest)
        self.assertEqual(first.evidence_classification, "synthetic")
        self.assertEqual(len(first.artifact_index), len(bundle.artifacts))
        self.assertEqual(first.verify(), (True, ()))

    def test_manifest_preserves_explicit_non_fabrication_scope_and_blockers(self):
        manifest = build_manufacturing_handoff_manifest(_bundle())
        payload = json.loads(manifest.to_json())
        self.assertEqual(payload["scope"], "design_evidence_index_not_fabrication_package")
        self.assertEqual(payload["blocked_dependencies"]["foundry_signoff"], "blocked")
        self.assertEqual(payload["blocked_dependencies"]["physical_qualification"],
                         "not_established")
        self.assertEqual(payload["blocked_dependencies"]["manufacturing_submission"],
                         "not_submitted")

    def test_rejects_tampered_or_incomplete_q12_bundle(self):
        bundle = _bundle()
        tampered = replace(bundle, bundle_digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "failed verification"):
            build_manufacturing_handoff_manifest(tampered)

        missing_artifact = replace(bundle, artifacts=bundle.artifacts[:-1])
        with self.assertRaisesRegex(ValueError, "failed verification"):
            build_manufacturing_handoff_manifest(missing_artifact)

    def test_verifier_detects_manifest_digest_tampering(self):
        manifest = build_manufacturing_handoff_manifest(_bundle())
        changed = replace(manifest, manifest_digest="f" * 64)
        valid, errors = changed.verify()
        self.assertFalse(valid)
        self.assertIn("manifest_digest_mismatch", errors)

    def test_manifest_rejects_duplicate_artifact_ids(self):
        manifest = build_manufacturing_handoff_manifest(_bundle())
        duplicate_index = manifest.artifact_index + (manifest.artifact_index[0],)
        changed = replace(manifest, artifact_index=duplicate_index)
        valid, errors = changed.verify()
        self.assertFalse(valid)
        self.assertIn("duplicate_artifact_id", errors)
        self.assertIn("manifest_digest_mismatch", errors)

    def test_manifest_snapshot_is_immutable_and_malformed_index_fails_closed(self):
        manifest = build_manufacturing_handoff_manifest(_bundle())
        with self.assertRaises(TypeError):
            manifest.blocked_dependencies["foundry_signoff"] = "passed"
        malformed = replace(manifest, artifact_index=("bad-entry",))
        valid, errors = malformed.verify()
        self.assertFalse(valid)
        self.assertIn("invalid_artifact_index_entry", errors)


if __name__ == "__main__":
    unittest.main()
