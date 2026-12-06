import unittest

from idiot import quenting


class ReferenceValidationTests(unittest.TestCase):
    def setUp(self):
        self.capabilities = quenting.PlatformModelCapabilities(
            "synthetic-model", "1.2.0", "superconducting", (),
            (
                quenting.ModelOutputSpec("frequency", "GHz"),
                quenting.ModelOutputSpec("t1_estimate", "us", scope="qubit"),
            ),
        )
        self.device = quenting.DeviceDigitalTwin(
            "device-a", "superconducting", 1
        )
        self.dataset = quenting.ReferenceDataset(
            "published-fixture", "2026.1", "superconducting",
            "synthetic acceptance fixture",
            (
                quenting.DeviceParameter(
                    "f01_ref", 5.0, "GHz", "fixture source",
                    uncertainty=0.02, qubit=None,
                ),
                quenting.DeviceParameter(
                    "t1_ref", 80.0, "us", "fixture source",
                    uncertainty=3.0, qubit=0,
                ),
            ),
            uncertainty_semantics="expanded_uncertainty",
            coverage_factor=2.0,
            metadata=(("evidence_kind", "synthetic"),),
        )
        self.result = quenting.PlatformModelResult(
            "synthetic-model", "1.2.0", "device-a", "superconducting",
            (
                quenting.PlatformModelOutput("frequency", 5.01, "GHz", 0.01),
                quenting.PlatformModelOutput("t1_estimate", 81.0, "us", 2.0, qubit=0),
            ),
            uncertainty_semantics="standard_uncertainty",
            diagnostics=(("fixture", "synthetic"),),
        )
        self.mappings = (
            quenting.ReferenceOutputMapping("f01_ref", "frequency", "GHz", absolute_tolerance=0.02),
            quenting.ReferenceOutputMapping("t1_ref", "t1_estimate", "us", qubit=0, absolute_tolerance=1.5),
        )

    def compare(self, **overrides):
        args = dict(
            capabilities=self.capabilities, device=self.device, result=self.result,
            dataset=self.dataset, mappings=self.mappings,
        )
        args.update(overrides)
        return quenting.validate_platform_model_against_reference(**args)

    def test_valid_comparison_preserves_provenance_and_uncertainty(self):
        report = self.compare()
        self.assertTrue(report.valid)
        self.assertEqual(report.dataset_id, "published-fixture")
        self.assertEqual(report.dataset_version, "2026.1")
        self.assertEqual(report.dataset_source, "synthetic acceptance fixture")
        self.assertEqual(report.reference_uncertainty_semantics, "expanded_uncertainty")
        self.assertEqual(report.reference_coverage_factor, 2.0)
        self.assertEqual(report.model_uncertainty_semantics, "standard_uncertainty")
        self.assertAlmostEqual(report.comparisons[0].difference, 0.01, places=12)
        self.assertEqual(report.comparisons[0].reference_uncertainty, 0.02)
        self.assertEqual(report.comparisons[0].model_uncertainty, 0.01)

    def test_explicit_tolerances_determine_tolerance_pass(self):
        report = self.compare()
        self.assertTrue(report.tolerance_passed)
        strict = (
            quenting.ReferenceOutputMapping("f01_ref", "frequency", "GHz", absolute_tolerance=0.001),
            self.mappings[1],
        )
        self.assertFalse(self.compare(mappings=strict).tolerance_passed)

    def test_no_tolerance_is_not_reported_as_pass_or_fail(self):
        mappings = (
            quenting.ReferenceOutputMapping("f01_ref", "frequency", "GHz"),
            quenting.ReferenceOutputMapping("t1_ref", "t1_estimate", "us", qubit=0),
        )
        report = self.compare(mappings=mappings)
        self.assertIsNone(report.tolerance_passed)
        self.assertIsNone(report.comparisons[0].within_tolerance)

    def test_exact_unit_mismatch_is_rejected_without_conversion(self):
        mappings = (
            quenting.ReferenceOutputMapping("f01_ref", "frequency", "MHz"),
            self.mappings[1],
        )
        report = self.compare(mappings=mappings)
        self.assertFalse(report.valid)
        self.assertIn("reference_mapping_unit_mismatch:f01_ref@None", report.issues)

    def test_output_unit_mismatch_is_rejected(self):
        wrong_result = quenting.PlatformModelResult(
            "synthetic-model", "1.2.0", "device-a", "superconducting",
            (
                quenting.PlatformModelOutput("frequency", 5010, "MHz"),
                quenting.PlatformModelOutput("t1_estimate", 81, "us", qubit=0),
            ),
        )
        report = self.compare(result=wrong_result)
        self.assertIn("model_mapping_unit_mismatch:frequency@None", report.issues)

    def test_complete_one_to_one_mapping_is_required(self):
        report = self.compare(mappings=self.mappings[:1])
        self.assertIn("unmapped_reference:t1_ref@0", report.issues)
        self.assertIn("unmapped_model_output:t1_estimate@0", report.issues)

    def test_duplicate_mapping_is_reported(self):
        duplicate = self.mappings + (self.mappings[0],)
        report = self.compare(mappings=duplicate)
        self.assertIn("duplicate_reference_mapping:f01_ref@None", report.issues)

    def test_platform_and_model_contract_mismatches_are_reported(self):
        other_dataset = quenting.ReferenceDataset(
            "other", "1", "photonic", "fixture",
            (quenting.DeviceParameter("f01_ref", 5.0, "GHz", "fixture"),),
        )
        report = self.compare(dataset=other_dataset, mappings=self.mappings[:1])
        self.assertIn("reference_platform_mismatch", report.issues)
        self.assertIn("result_reference_platform_mismatch", report.issues)

    def test_report_serialization_is_json_compatible(self):
        import json
        payload = self.compare().as_dict()
        self.assertTrue(payload["valid"])
        self.assertTrue(payload["tolerance_passed"])
        json.dumps(payload, allow_nan=False)

    def test_invalid_argument_types_are_rejected(self):
        with self.assertRaises(TypeError):
            quenting.validate_platform_model_against_reference(
                self.capabilities, self.device, self.result, object(), self.mappings
            )
        with self.assertRaises(TypeError):
            quenting.validate_platform_model_against_reference(
                self.capabilities, self.device, self.result, self.dataset, [object()]
            )


if __name__ == "__main__":
    unittest.main()
