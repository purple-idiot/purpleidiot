import json
import unittest

from idiot import quenting


class ReferenceDatasetDeviceImportTests(unittest.TestCase):
    def sample_dataset(self, platform="superconducting"):
        return quenting.ReferenceDataset(
            dataset_id="reference-chip-a",
            version="2026.1",
            platform=platform,
            source="synthetic import fixture",
            uncertainty_semantics="expanded_uncertainty",
            coverage_factor=2.0,
            parameters=(
                quenting.DeviceParameter(
                    "t1_source", 84.0, "us", "measurement-lab",
                    uncertainty=3.0, method="synthetic method",
                    recorded_at="2026-12-06T10:00:00Z", confidence=0.9, qubit=0,
                ),
                quenting.DeviceParameter(
                    "frequency_source", 5.12, "GHz", "measurement-lab",
                    uncertainty=0.01, qubit=1,
                ),
            ),
            metadata=(("fixture", "synthetic"), ("source_record", "record-17")),
        )

    def sample_device(self, platform="superconducting"):
        return quenting.DeviceDigitalTwin(
            "device-a", platform, 2,
            parameters=(
                quenting.DeviceParameter("existing", 1.0, "GHz", "device inventory"),
            ),
            connectivity=((0, 1),),
            metadata=(("owner", "test-team"),),
        )

    def mappings(self):
        return (
            quenting.ReferenceParameterMapping("t1_source", "t1", "us"),
            quenting.ReferenceParameterMapping("frequency_source", "frequency_01", "GHz"),
        )

    def sample_manifest(self):
        return quenting.ReferenceDatasetManifest(
            self.sample_dataset(),
            source_uri="https://example.invalid/reference-chip-a",
            citation="Synthetic acceptance citation",
            publisher="Synthetic publisher",
            license_terms="Synthetic test-only",
            retrieved_at="2026-12-06T12:00:00Z",
            evidence_classification="synthetic",
        )

    def test_imports_into_existing_twin_and_preserves_all_parameter_fields(self):
        result = quenting.import_reference_dataset_to_device(
            self.sample_manifest(), self.sample_device(), self.mappings(),
        )
        twin = result.device
        self.assertEqual(twin.device_id, "device-a")
        self.assertEqual(twin.parameters[0].name, "existing")
        imported = {item.name: item for item in result.imported_parameters}
        self.assertEqual(imported["t1"].value, 84.0)
        self.assertEqual(imported["t1"].unit, "us")
        self.assertEqual(imported["t1"].uncertainty, 3.0)
        self.assertEqual(imported["t1"].source, "measurement-lab")
        self.assertEqual(imported["t1"].method, "synthetic method")
        self.assertEqual(imported["t1"].recorded_at, "2026-12-06T10:00:00Z")
        self.assertEqual(imported["t1"].confidence, 0.9)
        self.assertEqual(imported["t1"].qubit, 0)
        self.assertEqual(imported["frequency_01"].qubit, 1)
        self.assertEqual(result.imported_count, 2)

    def test_import_audit_preserves_dataset_and_manifest_provenance(self):
        result = quenting.import_reference_dataset_to_device(
            self.sample_manifest(), self.sample_device(), self.mappings(),
        )
        audit = result.as_dict()
        dataset = audit["dataset"]
        self.assertEqual(dataset["dataset_id"], "reference-chip-a")
        self.assertEqual(dataset["version"], "2026.1")
        self.assertEqual(dataset["uncertainty_semantics"], "expanded_uncertainty")
        self.assertEqual(dataset["coverage_factor"], 2.0)
        self.assertEqual(dataset["evidence_classification"], "synthetic")
        self.assertEqual(dataset["manifest_digest"], result.manifest_digest)
        metadata = audit["device"]["metadata"]["quenting.reference_dataset_imports"]
        self.assertEqual(len(metadata), 1)
        self.assertEqual(metadata[0]["dataset"]["dataset_metadata"]["source_record"], "record-17")
        self.assertEqual(metadata[0]["dataset"]["manifest"]["publisher"], "Synthetic publisher")
        json.dumps(audit, allow_nan=False)

    def test_imported_device_round_trips_with_import_history(self):
        result = quenting.import_reference_dataset_to_device(
            self.sample_manifest(), self.sample_device(), self.mappings(),
        )
        restored = quenting.DeviceDigitalTwin.from_dict(result.device.as_dict())
        self.assertEqual(restored.as_dict(), result.device.as_dict())

    def test_second_import_appends_history_without_losing_first_import(self):
        first = quenting.import_reference_dataset_to_device(
            self.sample_manifest(), self.sample_device(), self.mappings(),
        )
        second = quenting.import_reference_dataset_to_device(
            self.sample_manifest(), first.device,
            (
                quenting.ReferenceParameterMapping("t1_source", "t1_repeat", "us"),
                quenting.ReferenceParameterMapping("frequency_source", "frequency_repeat", "GHz"),
            ),
        )
        history = dict(second.device.metadata)["quenting.reference_dataset_imports"]
        self.assertEqual(len(history), 2)
        self.assertEqual(second.imported_count, 2)

    def test_existing_parameter_collision_is_rejected_not_overwritten(self):
        device = quenting.DeviceDigitalTwin(
            "device-a", "superconducting", 2,
            parameters=(quenting.DeviceParameter("t1", 1.0, "us", "existing", qubit=0),),
        )
        with self.assertRaisesRegex(ValueError, "overwrite existing"):
            quenting.import_reference_dataset_to_device(
                self.sample_dataset(), device, self.mappings(),
            )

    def test_platform_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "platform mismatch"):
            quenting.import_reference_dataset_to_device(
                self.sample_dataset("trapped_ion"), self.sample_device(), self.mappings(),
            )

    def test_unit_mismatch_and_incomplete_mapping_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unit mismatch"):
            quenting.import_reference_dataset_to_device(
                self.sample_dataset(), self.sample_device(),
                (
                    quenting.ReferenceParameterMapping("t1_source", "t1", "ns"),
                    self.mappings()[1],
                ),
            )
        with self.assertRaisesRegex(ValueError, "coverage mismatch"):
            quenting.import_reference_dataset_to_device(
                self.sample_dataset(), self.sample_device(), self.mappings()[:1],
            )

    def test_import_rejects_qubit_outside_target_device(self):
        dataset = quenting.ReferenceDataset(
            "large-device-data", "1", "superconducting", "fixture",
            (quenting.DeviceParameter("t1_source", 10, "us", "fixture", qubit=2),),
        )
        with self.assertRaisesRegex(ValueError, "invalid qubit"):
            quenting.import_reference_dataset_to_device(
                dataset, self.sample_device(),
                (quenting.ReferenceParameterMapping("t1_source", "t1", "us"),),
            )

    def test_reserved_history_metadata_must_be_an_array(self):
        device = quenting.DeviceDigitalTwin(
            "device-a", "superconducting", 2,
            metadata=(("quenting.reference_dataset_imports", "not-a-list"),),
        )
        with self.assertRaisesRegex(ValueError, "import-history array"):
            quenting.import_reference_dataset_to_device(
                self.sample_dataset(), device, self.mappings(),
            )

    def test_bare_dataset_keeps_manifest_only_provenance_explicitly_absent(self):
        result = quenting.import_reference_dataset_to_device(
            self.sample_dataset(), self.sample_device(), self.mappings(),
        )
        self.assertIsNone(result.manifest_digest)
        self.assertEqual(result.evidence_classification, "unspecified")
        self.assertIsNone(dict(result.provenance)["manifest"]["publisher"])


if __name__ == "__main__":
    unittest.main()
