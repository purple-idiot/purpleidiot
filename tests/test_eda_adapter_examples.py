import unittest

from idiot.eda import (
    AdapterRegistry, DesignRef, EDARequest, check_adapter_conformance,
)
from examples.eda_adapter import ExampleAdapter


class AdapterDeveloperExampleTests(unittest.TestCase):
    def request(self):
        return EDARequest(
            request_id="example-request-1",
            project_id="example-project",
            design_ref=DesignRef("example", "design-1", "revision-1"),
            operation="inspect_example",
        )

    def test_reference_adapter_passes_disposable_conformance_request(self):
        adapter = ExampleAdapter()
        report = check_adapter_conformance(adapter, self.request())
        self.assertTrue(report.passed)
        self.assertEqual(report.failed_checks, ())

    def test_reference_adapter_registers_only_when_host_explicitly_registers(self):
        adapter = ExampleAdapter()
        registry = AdapterRegistry()
        self.assertEqual(len(registry), 0)
        registry.register(adapter)
        self.assertEqual(len(registry), 1)
        self.assertIs(registry.get("example.synthetic"), adapter)


if __name__ == "__main__":
    unittest.main()
