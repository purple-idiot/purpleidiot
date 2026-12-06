import unittest

from idiot import quenting


class ReferenceDatasetTests(unittest.TestCase):
    def sample_dataset(self):
        return quenting.ReferenceDataset(
            dataset_id="synthetic-transmon-v1",
            version="1.0.0",
            platform="superconducting",
            source="synthetic acceptance fixture",
            uncertainty_semantics="expanded_uncertainty",
            coverage_factor=2.0,
            parameters=(
                quenting.DeviceParameter(
                    name="T1_source", value=82.0, unit="us", uncertainty=2.0,
                    source="synthetic fixture", method="synthetic measurement",
                    recorded_at="2026-12-06T08:00:00Z", confidence=0.95, qubit=0,
                ),
                quenting.DeviceParameter(
                    name="f01_source", value=5.1, unit="GHz",
                    source="synthetic fixture", qubit=0,
                ),
            ),
            metadata=(("citation", "synthetic://fixture/transmon-v1"),
                      ("fixture_kind", "synthetic")),
        )

    def mappings(self):
        return (
            quenting.ReferenceParameterMapping("T1_source", "t1", "us"),
            quenting.ReferenceParameterMapping("f01_source", "frequency_01", "GHz"),
        )

    def test_dataset_round_trip_preserves_version_source_and_uncertainty_semantics(self):
        dataset = self.sample_dataset()
        payload = dataset.as_dict()
        restored = quenting.ReferenceDataset.from_dict(payload)
        self.assertEqual(restored.as_dict(), payload)
        self.assertEqual(restored.version, "1.0.0")
        self.assertEqual(restored.uncertainty_semantics, "expanded_uncertainty")
        self.assertEqual(restored.coverage_factor, 2.0)
        self.assertEqual(restored.parameters[0].uncertainty, 2.0)

    def test_mapping_preserves_value_unit_uncertainty_and_provenance(self):
        mapped = self.sample_dataset().map_parameters(self.mappings())
        self.assertEqual([item.name for item in mapped], ["t1", "frequency_01"])
        self.assertEqual(mapped[0].value, 82.0)
        self.assertEqual(mapped[0].unit, "us")
        self.assertEqual(mapped[0].uncertainty, 2.0)
        self.assertEqual(mapped[0].source, "synthetic fixture")
        self.assertEqual(mapped[0].recorded_at, "2026-12-06T08:00:00Z")
        self.assertEqual(mapped[0].qubit, 0)

    def test_mapping_requires_complete_exact_source_coverage(self):
        with self.assertRaises(ValueError):
            self.sample_dataset().map_parameters(self.mappings()[:1])
        with self.assertRaises(ValueError):
            self.sample_dataset().map_parameters(
                self.mappings() + (
                    quenting.ReferenceParameterMapping("unknown", "other", "GHz"),
                )
            )

    def test_mapping_rejects_duplicate_source_and_target_scope(self):
        duplicate_source = self.mappings() + (
            quenting.ReferenceParameterMapping("T1_source", "t1_other", "us"),
        )
        with self.assertRaises(ValueError):
            self.sample_dataset().map_parameters(duplicate_source)
        duplicate_target = (
            quenting.ReferenceParameterMapping("T1_source", "shared", "us"),
            quenting.ReferenceParameterMapping("f01_source", "shared", "GHz"),
        )
        with self.assertRaises(ValueError):
            self.sample_dataset().map_parameters(duplicate_target)

    def test_mapping_rejects_unit_mismatch_without_conversion(self):
        mappings = (
            quenting.ReferenceParameterMapping("T1_source", "t1", "ns"),
            self.mappings()[1],
        )
        with self.assertRaises(ValueError):
            self.sample_dataset().map_parameters(mappings)

    def test_expanded_uncertainty_requires_positive_coverage_factor(self):
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(
                "d", "1", "superconducting", "fixture",
                (quenting.DeviceParameter("t1", 10, "us", "fixture"),),
                uncertainty_semantics="expanded_uncertainty",
            )
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(
                "d", "1", "superconducting", "fixture",
                (quenting.DeviceParameter("t1", 10, "us", "fixture"),),
                uncertainty_semantics="expanded_uncertainty", coverage_factor=0,
            )

    def test_coverage_factor_rejected_for_other_uncertainty_semantics(self):
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(
                "d", "1", "superconducting", "fixture",
                (quenting.DeviceParameter("t1", 10, "us", "fixture"),),
                uncertainty_semantics="standard_uncertainty", coverage_factor=2,
            )

    def test_dataset_rejects_unknown_schema_platform_duplicate_scope_and_bad_metadata(self):
        parameter = quenting.DeviceParameter("t1", 10, "us", "fixture")
        args = ("d", "1", "superconducting", "fixture", (parameter,))
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(*args, schema_version="99")
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset("d", "1", "unknown", "fixture", (parameter,))
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(*args, metadata=(("x", 1), ("x", 2)))
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(*args, metadata=(("bad", float("nan")),))

    def test_dataset_requires_parameters_and_rejects_duplicate_scopes(self):
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset("d", "1", "superconducting", "fixture", ())
        first = quenting.DeviceParameter("t1", 10, "us", "fixture", qubit=0)
        second = quenting.DeviceParameter("t1", 11, "us", "fixture", qubit=0)
        with self.assertRaises(ValueError):
            quenting.ReferenceDataset(
                "d", "1", "superconducting", "fixture", (first, second)
            )


if __name__ == "__main__":
    unittest.main()
