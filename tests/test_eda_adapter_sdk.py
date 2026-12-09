import unittest

from idiot.eda import (
    AdapterBase, AdapterRegistry, EDAAdapter, EDARequest, DesignRef,
    ToolCapabilities,
)
from examples.eda_adapter import ExampleAdapter


class MinimalAdapter(AdapterBase):
    def submit(self, request):
        return "provider-job-1"

    def status(self, job_id):
        return "queued"

    def cancel(self, job_id):
        return True


class AdapterAuthoringSdkTests(unittest.TestCase):
    def capabilities(self, operations=("inspect",), input_formats=("application/json",)):
        return ToolCapabilities(
            "test.adapter", "1.2.0", "Test Tool", "2026.1",
            operations, input_formats, ("application/json",),
        )

    def request(self, operation="inspect", media_type="application/json"):
        import hashlib
        artifact = None
        if media_type is not None:
            from idiot.eda import ArtifactRef
            artifact = ArtifactRef(
                "input-1", "input", media_type, "host://input",
                hashlib.sha256(b"input").hexdigest(), 5,
            )
        return EDARequest(
            request_id="request-1",
            project_id="project-1",
            design_ref=DesignRef("example", "design-1", "rev-1"),
            operation=operation,
            input_artifacts=() if artifact is None else (artifact,),
        )

    def test_base_requires_typed_capabilities(self):
        with self.assertRaisesRegex(TypeError, "ToolCapabilities"):
            MinimalAdapter({"adapter_id": "bad"})

    def test_base_is_abstract_until_lifecycle_methods_are_implemented(self):
        with self.assertRaises(TypeError):
            AdapterBase(self.capabilities())

    def test_base_validates_request_type_operation_and_input_formats(self):
        adapter = MinimalAdapter(self.capabilities())
        with self.assertRaisesRegex(TypeError, "EDARequest"):
            adapter.validate({})
        with self.assertRaisesRegex(ValueError, "operation"):
            adapter.validate(self.request(operation="unsupported"))
        with self.assertRaisesRegex(ValueError, "input format"):
            adapter.validate(self.request(media_type="application/octet-stream"))
        self.assertIsNone(adapter.validate(self.request()))

    def test_adapter_satisfies_existing_protocol_and_registers_explicitly(self):
        adapter = MinimalAdapter(self.capabilities())
        self.assertIsInstance(adapter, EDAAdapter)
        registry = AdapterRegistry()
        self.assertIs(registry.register(adapter), adapter)
        self.assertIs(registry.get("test.adapter"), adapter)

    def test_reference_template_completes_synthetic_lifecycle(self):
        adapter = ExampleAdapter()
        request = self.request(operation="inspect_example")
        self.assertIsInstance(adapter, EDAAdapter)
        adapter.validate(request)
        job_id = adapter.submit(request)
        self.assertEqual(adapter.status(job_id), "queued")
        self.assertTrue(adapter.cancel("  {}  ".format(job_id)))
        self.assertEqual(adapter.status(job_id), "cancelled")

    def test_template_rejects_unsupported_operation(self):
        adapter = ExampleAdapter()
        with self.assertRaisesRegex(ValueError, "operation"):
            adapter.validate(self.request(operation="delete_everything"))


if __name__ == "__main__":
    unittest.main()
