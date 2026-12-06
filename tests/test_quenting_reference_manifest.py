import json
import unittest

from idiot import quenting


class ReferenceDatasetManifestTests(unittest.TestCase):
    def sample_dataset(self):
        return quenting.ReferenceDataset(
            dataset_id="manifest-fixture",
            version="1.0",
            platform="superconducting",
            source="synthetic fixture",
            parameters=(
                quenting.DeviceParameter(
                    "t1", 80.0, "us", "synthetic fixture", uncertainty=2.0,
                    qubit=0,
                ),
            ),
            metadata=(("fixture", "synthetic"),),
        )

    def sample_manifest(self, **overrides):
        values = dict(
            dataset=self.sample_dataset(),
            source_uri="https://example.invalid/dataset",
            citation="Synthetic acceptance fixture",
            publisher="Example publisher",
            license_terms="Unknown; not asserted",
            retrieved_at="2026-12-06T10:00:00Z",
            evidence_classification="synthetic",
        )
        values.update(overrides)
        return quenting.ReferenceDatasetManifest(**values)

    def test_json_round_trip_preserves_dataset_and_provenance(self):
        manifest = self.sample_manifest()
        restored = quenting.ReferenceDatasetManifest.from_json(manifest.to_json())
        self.assertEqual(restored.as_dict(), manifest.as_dict())
        self.assertEqual(restored.dataset.as_dict(), manifest.dataset.as_dict())
        self.assertEqual(restored.evidence_classification, "synthetic")

    def test_digest_is_deterministic_and_payload_key_order_independent(self):
        manifest = self.sample_manifest()
        payload = manifest.as_dict()
        reordered = dict(reversed(list(payload.items())))
        self.assertEqual(
            quenting.ReferenceDatasetManifest.from_dict(reordered).content_digest,
            manifest.content_digest,
        )
        self.assertEqual(
            manifest.content_digest,
            quenting.ReferenceDatasetManifest.from_json(manifest.to_json()).content_digest,
        )

    def test_digest_covers_dataset_and_provenance_and_detects_tampering(self):
        payload = self.sample_manifest().as_dict()
        payload["publisher"] = "Altered publisher"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            quenting.ReferenceDatasetManifest.from_dict(payload)
        payload = self.sample_manifest().as_dict()
        payload["dataset"]["parameters"][0]["value"] = 81.0
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            quenting.ReferenceDatasetManifest.from_dict(payload)

    def test_unsupported_manifest_and_dataset_versions_are_rejected(self):
        payload = self.sample_manifest().as_dict()
        payload["manifest_schema_version"] = "99.0"
        with self.assertRaisesRegex(ValueError, "unsupported"):
            quenting.ReferenceDatasetManifest.from_dict(payload)
        payload = self.sample_manifest().as_dict()
        payload["dataset"]["schema_version"] = "99.0"
        payload["content_digest"] = "0" * 64
        with self.assertRaises(ValueError):
            quenting.ReferenceDatasetManifest.from_dict(payload)

    def test_missing_provenance_remains_unknown(self):
        manifest = self.sample_manifest(
            source_uri=None, citation=None, publisher=None,
            license_terms=None, retrieved_at=None,
            evidence_classification="unspecified",
        )
        restored = quenting.ReferenceDatasetManifest.from_json(manifest.to_json())
        self.assertIsNone(restored.source_uri)
        self.assertIsNone(restored.citation)
        self.assertIsNone(restored.publisher)
        self.assertIsNone(restored.license_terms)
        self.assertIsNone(restored.retrieved_at)
        self.assertEqual(restored.evidence_classification, "unspecified")

    def test_invalid_digest_shape_and_unknown_fields_are_rejected(self):
        payload = self.sample_manifest().as_dict()
        payload["content_digest"] = "not-a-digest"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            quenting.ReferenceDatasetManifest.from_dict(payload)
        payload = self.sample_manifest().as_dict()
        payload["unexpected"] = "value"
        with self.assertRaisesRegex(ValueError, "fields"):
            quenting.ReferenceDatasetManifest.from_dict(payload)

    def test_metadata_and_timestamp_validation(self):
        with self.assertRaises(ValueError):
            self.sample_manifest(evidence_classification="guessed")
        with self.assertRaises(ValueError):
            self.sample_manifest(retrieved_at="2026-12-06T10:00:00")
        with self.assertRaises(ValueError):
            self.sample_manifest(publisher="  ")

    def test_export_is_strict_json(self):
        serialized = self.sample_manifest().to_json()
        parsed = json.loads(serialized)
        self.assertEqual(parsed["content_digest"], self.sample_manifest().content_digest)
        self.assertEqual(serialized, self.sample_manifest().to_json())


if __name__ == "__main__":
    unittest.main()
