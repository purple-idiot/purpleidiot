import unittest

from idiot.eda import AdapterRegistry, EDAAdapter, ToolCapabilities


class FakeAdapter:
    def __init__(self, adapter_id, operations=("drc",), input_formats=(), output_formats=()):
        self._capabilities = ToolCapabilities(
            adapter_id, "1.0", "Example tool", "2026.1",
            operations, input_formats, output_formats,
        )

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, request):
        return None

    def submit(self, request):
        return "job-1"

    def status(self, job_id):
        return "queued"

    def cancel(self, job_id):
        return True


class IncompleteAdapter:
    @property
    def capabilities(self):
        return ToolCapabilities("incomplete", "1", "tool", "1", ("drc",))


class AdapterRegistryTests(unittest.TestCase):
    def test_explicit_registration_and_lookup(self):
        registry = AdapterRegistry()
        adapter = FakeAdapter("adapter.alpha")
        self.assertIs(registry.register(adapter), adapter)
        self.assertIs(registry.get("adapter.alpha"), adapter)
        self.assertIn("adapter.alpha", registry)
        self.assertEqual(len(registry), 1)

    def test_duplicate_registration_fails_unless_replacement_is_explicit(self):
        registry = AdapterRegistry()
        original = FakeAdapter("adapter.alpha")
        replacement = FakeAdapter("adapter.alpha", operations=("export",))
        registry.register(original)
        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(replacement)
        self.assertIs(registry.register(replacement, replace=True), replacement)
        self.assertIs(registry.get("adapter.alpha"), replacement)

    def test_registry_requires_complete_adapter_and_typed_capabilities(self):
        registry = AdapterRegistry()
        with self.assertRaisesRegex(TypeError, "implement"):
            registry.register(IncompleteAdapter())

        class BadCapabilities(FakeAdapter):
            @property
            def capabilities(self):
                return {"adapter_id": "bad"}

        with self.assertRaisesRegex(TypeError, "ToolCapabilities"):
            registry.register(BadCapabilities("adapter.bad"))

    def test_capability_matching_is_intersection_and_deterministic(self):
        registry = AdapterRegistry()
        zeta = FakeAdapter(
            "adapter.zeta", ("drc", "export"),
            ("application/json",), ("application/gds",),
        )
        alpha = FakeAdapter(
            "adapter.alpha", ("drc",),
            ("application/json",), ("text/plain",),
        )
        registry.register(zeta)
        registry.register(alpha)
        self.assertEqual(
            [item.capabilities.adapter_id for item in registry.find(operation="drc")],
            ["adapter.alpha", "adapter.zeta"],
        )
        self.assertEqual(
            [item.capabilities.adapter_id for item in registry.find(
                operation="drc", input_format="application/json",
                output_format="text/plain",
            )],
            ["adapter.alpha"],
        )
        self.assertEqual(registry.find(operation="simulate"), ())

    def test_capability_filters_validate_and_unregistration_is_explicit(self):
        registry = AdapterRegistry()
        registry.register(FakeAdapter("adapter.alpha"))
        with self.assertRaisesRegex(ValueError, "operation"):
            registry.find(operation=" ")
        with self.assertRaises(KeyError):
            registry.get("adapter.missing")
        self.assertEqual(registry.unregister("adapter.alpha").capabilities.adapter_id, "adapter.alpha")
        self.assertEqual(len(registry), 0)
        with self.assertRaises(KeyError):
            registry.unregister("adapter.alpha")

    def test_capabilities_are_listed_in_stable_order(self):
        registry = AdapterRegistry()
        registry.register(FakeAdapter("adapter.zeta"))
        registry.register(FakeAdapter("adapter.alpha"))
        self.assertEqual(
            [item.adapter_id for item in registry.list_capabilities()],
            ["adapter.alpha", "adapter.zeta"],
        )
        self.assertTrue(all(isinstance(item, ToolCapabilities) for item in registry.list_capabilities()))
        self.assertTrue(isinstance(registry.get("adapter.alpha"), EDAAdapter))


if __name__ == "__main__":
    unittest.main()
