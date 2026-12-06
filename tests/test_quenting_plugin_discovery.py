import unittest
from unittest.mock import patch

from idiot import quenting
from idiot.quenting import plugin_discovery


class EntryPoint:
    def __init__(self, name, value, group, loaded=None, dist=None):
        self.name = name
        self.value = value
        self.group = group
        self._loaded = loaded
        self.dist = dist
        self.load_calls = 0

    def load(self):
        self.load_calls += 1
        return self._loaded


class Distribution:
    metadata = {"Name": "example-quantum-plugin"}
    version = "1.2.3"


class PlatformPluginDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.capabilities = quenting.PlatformModelCapabilities(
            "example.model", "1.0", "photonic", (),
            (quenting.ModelOutputSpec("loss", "dB"),),
        )

        class Plugin:
            capabilities = self.capabilities

            def validate(self, device):
                return quenting.PlatformModelValidationReport(
                    self.capabilities.model_id, device.device_id
                )

            def evaluate(self, device):
                raise NotImplementedError

        self.plugin = Plugin()
        self.entry_point = EntryPoint(
            "example", "example_plugin:plugin",
            plugin_discovery.PLATFORM_MODEL_ENTRY_POINT_GROUP,
            self.plugin, Distribution(),
        )
        self.catalog = quenting.PlatformPluginCatalog()

    def test_discovery_returns_metadata_without_loading(self):
        with patch.object(plugin_discovery, "entry_points", return_value={
            self.entry_point.group: [self.entry_point]
        }):
            found = self.catalog.discover()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].name, "example")
        self.assertEqual(found[0].value, "example_plugin:plugin")
        self.assertEqual(found[0].distribution, "example-quantum-plugin")
        self.assertEqual(found[0].version, "1.2.3")
        self.assertEqual(self.entry_point.load_calls, 0)

    def test_load_requires_explicit_approval(self):
        with patch.object(plugin_discovery, "entry_points", return_value={
            self.entry_point.group: [self.entry_point]
        }):
            candidate = self.catalog.discover()[0]
        with self.assertRaises(PermissionError):
            self.catalog.load(candidate)
        self.assertEqual(self.entry_point.load_calls, 0)

    def test_approved_load_calls_entry_point_and_checks_contract(self):
        with patch.object(plugin_discovery, "entry_points", return_value={
            self.entry_point.group: [self.entry_point]
        }):
            candidate = self.catalog.discover()[0]
        loaded = self.catalog.load(candidate, approved=True)
        self.assertIs(loaded, self.plugin)
        self.assertEqual(self.entry_point.load_calls, 1)

    def test_wrong_group_and_fabricated_candidates_are_rejected(self):
        candidate = plugin_discovery.InstalledPlatformPlugin(
            "fake", "fake:plugin", "other.group"
        )
        with self.assertRaises(ValueError):
            self.catalog.load(candidate, approved=True)
        with self.assertRaises(TypeError):
            self.catalog.load(object(), approved=True)

    def test_invalid_loaded_object_is_rejected(self):
        self.entry_point._loaded = object()
        with patch.object(plugin_discovery, "entry_points", return_value={
            self.entry_point.group: [self.entry_point]
        }):
            candidate = self.catalog.discover()[0]
        with self.assertRaises(TypeError):
            self.catalog.load(candidate, approved=True)

    def test_catalog_group_must_be_non_empty(self):
        with self.assertRaises(ValueError):
            quenting.PlatformPluginCatalog(" ")


if __name__ == "__main__":
    unittest.main()
