import unittest

from idiot import quenting
from examples.quenting.platform_plugin import SyntheticParameterPassthroughPlugin
from examples.quenting.platform_plugin.plugin_template import YourPlatformModelPlugin


class PluginAuthoringExampleTests(unittest.TestCase):
    def make_device(self, platform="photonic", unit="arb", value=12.5):
        return quenting.DeviceDigitalTwin(
            device_id="example-device",
            platform=platform,
            qubits=1,
            parameters=(
                quenting.DeviceParameter(
                    "demo_input", value, unit, "synthetic-test-fixture"
                ),
            ),
        )

    def make_plugin(self, platform="photonic", unit="arb"):
        return SyntheticParameterPassthroughPlugin(
            model_id="example.synthetic-passthrough",
            platform=platform,
            parameter_name="demo_input",
            parameter_unit=unit,
        )

    def test_template_accepts_explicit_platform_and_implements_protocol(self):
        plugin = YourPlatformModelPlugin(
            platform="neutral_atom",
            parameter_name="demo_input",
            parameter_unit="arb",
            output_name="demo_output",
        )
        self.assertIsInstance(plugin, quenting.PlatformModelPlugin)
        self.assertEqual(plugin.capabilities.platform, "neutral_atom")
        report = plugin.validate(self.make_device(platform="neutral_atom"))
        self.assertTrue(report.valid)
        with self.assertRaises(NotImplementedError):
            plugin.evaluate(self.make_device(platform="neutral_atom"))

    def test_example_plugin_completes_register_select_evaluate_lifecycle(self):
        device = self.make_device()
        plugin = self.make_plugin()
        registry = quenting.PlatformModelRegistry()
        registry.register(plugin)

        listed = registry.list_models()
        self.assertEqual([item.model_id for item in listed], [
            "example.synthetic-passthrough"
        ])
        selected = registry.select("example.synthetic-passthrough", device)
        result = selected.evaluate(device)

        report = quenting.validate_platform_model_result(
            selected.capabilities, device, result
        )
        self.assertTrue(report.valid)
        self.assertEqual(result.outputs[0].value, 12.5)
        self.assertEqual(result.outputs[0].unit, "arb")
        self.assertEqual(
            dict(result.diagnostics)["example_kind"],
            "synthetic_parameter_passthrough",
        )

    def test_example_is_configurable_for_each_user_selected_platform(self):
        platforms = (
            "superconducting", "trapped_ion", "neutral_atom",
            "silicon_spin", "photonic",
        )
        for platform in platforms:
            with self.subTest(platform=platform):
                device = self.make_device(platform=platform)
                plugin = self.make_plugin(platform=platform)
                report = plugin.validate(device)
                self.assertTrue(report.valid)
                self.assertEqual(plugin.capabilities.platform, platform)

    def test_evaluation_rejects_incompatible_device(self):
        plugin = self.make_plugin(platform="photonic")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            plugin.evaluate(self.make_device(platform="neutral_atom"))

    def test_plugin_output_retains_input_value_without_inventing_uncertainty(self):
        device = self.make_device(value=3.25)
        result = self.make_plugin().evaluate(device)
        self.assertIsNone(result.outputs[0].uncertainty)
        self.assertEqual(result.uncertainty_semantics, "unspecified")


if __name__ == "__main__":
    unittest.main()
