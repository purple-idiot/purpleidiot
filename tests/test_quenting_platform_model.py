import unittest

from idiot import quenting


class PlatformModelContractTests(unittest.TestCase):
    def sample_device(self, include_all=True):
        parameters = [
            quenting.DeviceParameter("frequency", 5.1, "GHz", "synthetic", qubit=None),
        ]
        if include_all:
            parameters.extend((
                quenting.DeviceParameter("t1", 80, "us", "synthetic", qubit=0),
                quenting.DeviceParameter("t1", 82, "us", "synthetic", qubit=1),
            ))
        return quenting.DeviceDigitalTwin(
            "device-01", "superconducting", 2, parameters=tuple(parameters)
        )

    def capabilities(self):
        return quenting.PlatformModelCapabilities(
            model_id="transmon-reference-model",
            version="0.1.0",
            platform="superconducting",
            required_parameters=(
                quenting.ParameterRequirement("frequency", "GHz", "device"),
                quenting.ParameterRequirement("t1", "us", "qubit"),
            ),
            optional_parameters=(
                quenting.ParameterRequirement("t2", "us", "qubit"),
            ),
            outputs=(
                quenting.ModelOutputSpec("anharmonicity", "GHz"),
                quenting.ModelOutputSpec("quality_factor", "1", required=False),
            ),
        )

    def result(self, **overrides):
        values = dict(
            model_id="transmon-reference-model",
            model_version="0.1.0",
            device_id="device-01",
            platform="superconducting",
            outputs=(
                quenting.PlatformModelOutput("anharmonicity", -0.22, "GHz"),
            ),
            uncertainty_semantics="standard_uncertainty",
            diagnostics=(("fixture", "synthetic"),),
        )
        values.update(overrides)
        return quenting.PlatformModelResult(**values)

    def test_valid_required_device_and_per_qubit_inputs(self):
        report = quenting.validate_platform_model_inputs(
            self.capabilities(), self.sample_device()
        )
        self.assertTrue(report.valid)
        self.assertEqual(report.issues, ())

    def test_missing_required_parameter_and_per_qubit_value_are_reported(self):
        report = quenting.validate_platform_model_inputs(
            self.capabilities(), self.sample_device(include_all=False)
        )
        self.assertFalse(report.valid)
        self.assertIn("missing_parameter:t1@qubit[0]", report.issues)
        self.assertIn("missing_parameter:t1@qubit[1]", report.issues)

    def test_device_platform_mismatch_is_reported(self):
        device = quenting.DeviceDigitalTwin("d", "trapped_ion", 1)
        report = quenting.validate_platform_model_inputs(self.capabilities(), device)
        self.assertIn("platform_mismatch", report.issues)

    def test_required_input_unit_mismatch_is_reported(self):
        device = quenting.DeviceDigitalTwin(
            "d", "superconducting", 1,
            parameters=(quenting.DeviceParameter("frequency", 5100, "MHz", "fixture"),),
        )
        report = quenting.validate_platform_model_inputs(self.capabilities(), device)
        self.assertIn("unit_mismatch:frequency@device", report.issues)

    def test_optional_input_can_be_absent_but_is_checked_when_present(self):
        device = self.sample_device()
        self.assertTrue(
            quenting.validate_platform_model_inputs(self.capabilities(), device).valid
        )
        with_bad_optional = quenting.DeviceDigitalTwin(
            "device-01", "superconducting", 2,
            parameters=device.parameters + (
                quenting.DeviceParameter("t2", 60, "ms", "fixture", qubit=0),
                quenting.DeviceParameter("t2", 61, "us", "fixture", qubit=1),
            ),
        )
        report = quenting.validate_platform_model_inputs(
            self.capabilities(), with_bad_optional
        )
        self.assertIn("unit_mismatch:t2@qubit[0]", report.issues)

    def test_valid_model_result_matches_declared_outputs(self):
        report = quenting.validate_platform_model_result(
            self.capabilities(), self.sample_device(), self.result()
        )
        self.assertTrue(report.valid)

    def test_result_reports_missing_required_and_undeclared_outputs(self):
        result = self.result(outputs=(
            quenting.PlatformModelOutput("unexpected", 1, "1"),
        ))
        report = quenting.validate_platform_model_result(
            self.capabilities(), self.sample_device(), result
        )
        self.assertIn("missing_output:anharmonicity", report.issues)
        self.assertIn("undeclared_output:unexpected", report.issues)

    def test_qubit_scoped_outputs_require_one_value_per_qubit(self):
        capabilities = quenting.PlatformModelCapabilities(
            "transmon-reference-model", "0.1.0", "superconducting",
            required_parameters=(),
            outputs=(quenting.ModelOutputSpec(
                "t1_estimate", "us", scope="qubit"
            ),),
        )
        complete = self.result(outputs=(
            quenting.PlatformModelOutput("t1_estimate", 80, "us", qubit=0),
            quenting.PlatformModelOutput("t1_estimate", 82, "us", qubit=1),
        ))
        self.assertTrue(quenting.validate_platform_model_result(
            capabilities, self.sample_device(), complete
        ).valid)
        incomplete = self.result(outputs=(
            quenting.PlatformModelOutput("t1_estimate", 80, "us", qubit=0),
        ))
        report = quenting.validate_platform_model_result(
            capabilities, self.sample_device(), incomplete
        )
        self.assertIn("missing_output:t1_estimate@qubit[1]", report.issues)

    def test_result_checks_model_version_device_and_output_units(self):
        result = self.result(
            model_version="9.0",
            device_id="other-device",
            outputs=(quenting.PlatformModelOutput("anharmonicity", -220, "MHz"),),
        )
        report = quenting.validate_platform_model_result(
            self.capabilities(), self.sample_device(), result
        )
        self.assertIn("model_version_mismatch", report.issues)
        self.assertIn("device_id_mismatch", report.issues)
        self.assertIn("output_unit_mismatch:anharmonicity", report.issues)

    def test_signed_finite_outputs_are_allowed_but_nonfinite_values_are_rejected(self):
        output = quenting.PlatformModelOutput("anharmonicity", -0.22, "GHz")
        self.assertEqual(output.value, -0.22)
        with self.assertRaises(ValueError):
            quenting.PlatformModelOutput("x", float("inf"), "GHz")
        with self.assertRaises(ValueError):
            quenting.PlatformModelOutput("x", float("nan"), "GHz")

    def test_result_rejects_out_of_range_qubit_and_bad_uncertainty(self):
        with self.assertRaises(ValueError):
            quenting.PlatformModelOutput("x", 1, "GHz", uncertainty=-1)
        result = self.result(outputs=(
            quenting.PlatformModelOutput("anharmonicity", -0.2, "GHz", qubit=2),
        ))
        report = quenting.validate_platform_model_result(
            self.capabilities(), self.sample_device(), result
        )
        self.assertIn(
            "output_qubit_out_of_range:anharmonicity@qubit[2]", report.issues
        )

    def test_expanded_uncertainty_requires_coverage_factor(self):
        with self.assertRaises(ValueError):
            self.result(uncertainty_semantics="expanded_uncertainty")
        expanded = self.result(
            uncertainty_semantics="expanded_uncertainty", coverage_factor=2.0
        )
        self.assertEqual(expanded.coverage_factor, 2.0)

    def test_plugin_protocol_is_structural(self):
        class ExamplePlugin:
            capabilities = self.capabilities()

            def validate(self, device):
                return quenting.validate_platform_model_inputs(self.capabilities, device)

            def evaluate(self, device):
                return quenting.PlatformModelResult(
                    model_id=self.capabilities.model_id,
                    model_version=self.capabilities.version,
                    device_id=device.device_id,
                    platform=device.platform,
                    outputs=(quenting.PlatformModelOutput("anharmonicity", -0.22, "GHz"),),
                )

        self.assertIsInstance(ExamplePlugin(), quenting.PlatformModelPlugin)

    def test_capabilities_reject_duplicate_requirements_and_empty_outputs(self):
        with self.assertRaises(ValueError):
            quenting.PlatformModelCapabilities(
                "m", "1", "superconducting",
                (quenting.ParameterRequirement("x", "GHz"),),
                (quenting.ModelOutputSpec("y", "GHz"),),
                optional_parameters=(quenting.ParameterRequirement("x", "GHz"),),
            )
        with self.assertRaises(ValueError):
            quenting.PlatformModelCapabilities(
                "m", "1", "superconducting",
                (quenting.ParameterRequirement("x", "GHz"),), (),
            )


if __name__ == "__main__":
    unittest.main()
