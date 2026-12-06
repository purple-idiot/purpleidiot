import unittest

from idiot import quenting


class PlatformModelRegistryTests(unittest.TestCase):
    def setUp(self):
        self.device = quenting.DeviceDigitalTwin(
            "device-01", "superconducting", 1,
            parameters=(
                quenting.DeviceParameter("frequency", 5.1, "GHz", "synthetic"),
            ),
        )
        self.capabilities = quenting.PlatformModelCapabilities(
            model_id="example.transmon",
            version="1.0.0",
            platform="superconducting",
            required_parameters=(
                quenting.ParameterRequirement("frequency", "GHz"),
            ),
            outputs=(quenting.ModelOutputSpec("frequency", "GHz"),),
        )

        class Plugin:
            def __init__(self, capabilities):
                self.capabilities = capabilities

            def validate(self, device):
                return quenting.validate_platform_model_inputs(self.capabilities, device)

            def evaluate(self, device):
                return quenting.PlatformModelResult(
                    model_id=self.capabilities.model_id,
                    model_version=self.capabilities.version,
                    device_id=device.device_id,
                    platform=device.platform,
                    outputs=(quenting.PlatformModelOutput(
                        "frequency", 5.1, "GHz"
                    ),),
                )

        self.plugin = Plugin(self.capabilities)
        self.registry = quenting.PlatformModelRegistry()

    def test_register_get_and_list(self):
        self.registry.register(self.plugin)
        self.assertIs(self.registry.get("example.transmon"), self.plugin)
        self.assertEqual(len(self.registry), 1)
        self.assertEqual(
            [item.model_id for item in self.registry.list_models()],
            ["example.transmon"],
        )
        self.assertEqual(
            [item.model_id for item in self.registry.list_models("superconducting")],
            ["example.transmon"],
        )
        self.assertEqual(self.registry.list_models("photonic"), ())

    def test_multiple_models_can_target_same_platform(self):
        self.registry.register(self.plugin)

        class Alternate:
            capabilities = quenting.PlatformModelCapabilities(
                "example.transmon.alt", "2.0", "superconducting", (),
                (quenting.ModelOutputSpec("frequency", "GHz"),),
            )

            def validate(self, device):
                return quenting.PlatformModelValidationReport(
                    self.capabilities.model_id, device.device_id
                )

            def evaluate(self, device):
                raise NotImplementedError

        self.registry.register(Alternate())
        self.assertEqual(len(self.registry.list_models("superconducting")), 2)

    def test_duplicate_registration_requires_explicit_replace(self):
        self.registry.register(self.plugin)
        with self.assertRaises(ValueError):
            self.registry.register(self.plugin)
        self.registry.register(self.plugin, replace=True)
        self.assertEqual(len(self.registry), 1)

    def test_selection_is_explicit_and_does_not_evaluate(self):
        self.registry.register(self.plugin)
        selected = self.registry.select("example.transmon", self.device)
        self.assertIs(selected, self.plugin)

    def test_selection_rejects_platform_or_parameter_mismatch(self):
        self.registry.register(self.plugin)
        wrong_platform = quenting.DeviceDigitalTwin("d2", "photonic", 1)
        with self.assertRaisesRegex(ValueError, "platform_mismatch"):
            self.registry.select("example.transmon", wrong_platform)
        missing_parameter = quenting.DeviceDigitalTwin(
            "d3", "superconducting", 1
        )
        with self.assertRaisesRegex(ValueError, "missing_parameter:frequency"):
            self.registry.select("example.transmon", missing_parameter)

    def test_plugin_specific_rejection_is_reported(self):
        class RejectingPlugin:
            capabilities = self.capabilities

            def validate(self, device):
                return quenting.PlatformModelValidationReport(
                    self.capabilities.model_id, device.device_id, ("plugin_policy",)
                )

            def evaluate(self, device):
                raise NotImplementedError

        self.registry.register(RejectingPlugin())
        with self.assertRaisesRegex(ValueError, "plugin_policy"):
            self.registry.select("example.transmon", self.device)

    def test_unregistration_and_unknown_model(self):
        self.registry.register(self.plugin)
        self.assertIs(self.registry.unregister("example.transmon"), self.plugin)
        self.assertEqual(len(self.registry), 0)
        with self.assertRaises(KeyError):
            self.registry.get("example.transmon")
        with self.assertRaises(KeyError):
            self.registry.unregister("example.transmon")

    def test_invalid_plugins_and_arguments_are_rejected(self):
        with self.assertRaises(TypeError):
            self.registry.register(object())
        with self.assertRaises(TypeError):
            self.registry.register(self.plugin, replace=1)
        with self.assertRaises(TypeError):
            self.registry.select("example.transmon", object())
        with self.assertRaises(ValueError):
            self.registry.get(" ")

    def test_plugin_validation_report_identity_must_match_selection(self):
        class WrongIdentityPlugin:
            capabilities = self.capabilities

            def validate(self, device):
                return quenting.PlatformModelValidationReport(
                    "another.model", device.device_id
                )

            def evaluate(self, device):
                raise NotImplementedError

        self.registry.register(WrongIdentityPlugin())
        with self.assertRaisesRegex(ValueError, "identity does not match"):
            self.registry.select("example.transmon", self.device)

    def test_plugin_must_return_validation_report(self):
        class BadPlugin:
            capabilities = self.capabilities

            def validate(self, device):
                return True

            def evaluate(self, device):
                raise NotImplementedError

        self.registry.register(BadPlugin())
        with self.assertRaisesRegex(TypeError, "PlatformModelValidationReport"):
            self.registry.select("example.transmon", self.device)


if __name__ == "__main__":
    unittest.main()
