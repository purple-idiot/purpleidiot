"""Q3.12 end-to-end integration and release-gate acceptance tests.

All providers are synthetic contract fixtures. These tests verify software
integration only; they do not qualify physical models or execute real hardware.
"""
import unittest
from unittest.mock import patch

from idiot import quenting
from idiot.quenting import plugin_discovery


class _EntryPoint:
    def __init__(self, plugin):
        self.name = "synthetic-model"
        self.value = "synthetic_plugin:plugin"
        self.group = plugin_discovery.PLATFORM_MODEL_ENTRY_POINT_GROUP
        self.dist = None
        self.plugin = plugin
        self.load_calls = 0

    def load(self):
        self.load_calls += 1
        return self.plugin


class _SyntheticPlatformPlugin:
    def __init__(self):
        self.capabilities = quenting.PlatformModelCapabilities(
            model_id="q3.synthetic.reference",
            version="1.0.0",
            platform="superconducting",
            required_parameters=(quenting.ParameterRequirement("frequency", "GHz"),),
            outputs=(quenting.ModelOutputSpec("frequency_model", "GHz"),),
        )

    def validate(self, device):
        return quenting.validate_platform_model_inputs(self.capabilities, device)

    def evaluate(self, device):
        frequency = next(
            item.value for item in device.parameters
            if item.name == "frequency" and item.qubit is None
        )
        return quenting.PlatformModelResult(
            model_id=self.capabilities.model_id,
            model_version=self.capabilities.version,
            device_id=device.device_id,
            platform=device.platform,
            outputs=(quenting.PlatformModelOutput(
                "frequency_model", frequency + 0.01, "GHz", uncertainty=0.005
            ),),
            uncertainty_semantics="standard_uncertainty",
            diagnostics=(("fixture", "synthetic"),),
        )


class _SyntheticHardwareBackend:
    def __init__(self, capabilities):
        self.capabilities = capabilities
        self.submissions = []

    def get_capabilities(self):
        return self.capabilities

    def run(self, qasm, shots, options):
        self.submissions.append((qasm, shots, options))
        return quenting.HardwareExecutionResult(
            job_id="synthetic-job-001",
            backend_name="synthetic-qpu",
            shots=shots,
            counts={"0": shots},
            timestamp_utc="2026-12-07T00:00:00Z",
        )


class Q3IntegrationReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.device = quenting.DeviceDigitalTwin(
            device_id="q3-device-001",
            platform="superconducting",
            qubits=1,
            parameters=(quenting.DeviceParameter(
                "frequency", 5.1, "GHz", "synthetic integration fixture",
                uncertainty=0.01, qubit=None,
            ),),
        )
        self.dataset = quenting.ReferenceDataset(
            dataset_id="q3-reference-001",
            version="1.0.0",
            platform="superconducting",
            source="synthetic integration fixture",
            parameters=(quenting.DeviceParameter(
                "frequency_reference", 5.1, "GHz",
                "synthetic integration fixture", uncertainty=0.02,
            ),),
            uncertainty_semantics="standard_uncertainty",
            metadata=(("evidence_kind", "synthetic"),),
        )
        self.plugin = _SyntheticPlatformPlugin()
        self.entry_point = _EntryPoint(self.plugin)

    def test_end_to_end_platform_and_hardware_paths(self):
        # Versioned device and reference data survive serialization.
        device = quenting.DeviceDigitalTwin.from_dict(self.device.as_dict())
        dataset = quenting.ReferenceDataset.from_dict(self.dataset.as_dict())
        self.assertEqual(device.as_dict(), self.device.as_dict())
        self.assertEqual(dataset.as_dict(), self.dataset.as_dict())

        # Discover metadata, explicitly approve loading, then select exact model ID.
        with patch.object(plugin_discovery, "entry_points", return_value={
            self.entry_point.group: [self.entry_point]
        }):
            catalog = quenting.PlatformPluginCatalog()
            candidates = catalog.discover()
            self.assertEqual(self.entry_point.load_calls, 0)
            plugin = catalog.load(candidates[0], approved=True)
        self.assertEqual(self.entry_point.load_calls, 1)

        registry = quenting.PlatformModelRegistry()
        registry.register(plugin)
        selected = registry.select("q3.synthetic.reference", device)
        self.assertIs(selected, plugin)

        # Evaluate and validate declared model outputs.
        model_result = selected.evaluate(device)
        output_report = quenting.validate_platform_model_result(
            selected.capabilities, device, model_result
        )
        self.assertTrue(output_report.valid)

        # Compare with complete explicit reference mapping and exact-unit tolerance.
        reference_report = quenting.validate_platform_model_against_reference(
            capabilities=selected.capabilities,
            device=device,
            result=model_result,
            dataset=dataset,
            mappings=(quenting.ReferenceOutputMapping(
                "frequency_reference", "frequency_model", "GHz",
                absolute_tolerance=0.02,
            ),),
        )
        self.assertTrue(reference_report.valid)
        self.assertTrue(reference_report.tolerance_passed)
        self.assertEqual(
            reference_report.reference_uncertainty_semantics, "standard_uncertainty"
        )
        self.assertEqual(
            reference_report.model_uncertainty_semantics, "standard_uncertainty"
        )

        # Execute through a separately configured, contract-compliant fake QPU.
        capabilities = quenting.HardwareBackendCapabilities(
            backend_id="q3.synthetic.qpu",
            provider="synthetic",
            display_name="Synthetic QPU",
            program_formats=("openqasm",),
            supported_platforms=(device.platform,),
            max_shots=128,
        )
        self.assertIn(device.platform, capabilities.supported_platforms)
        backend = _SyntheticHardwareBackend(capabilities)
        runner = quenting.HardwareRunner(backend)
        self.assertEqual(runner.get_capabilities(), capabilities)
        execution = runner.run(quenting.Circuit(1), shots=32, target_platform=device.platform)
        self.assertEqual(execution.job_id, "synthetic-job-001")
        self.assertEqual(execution.shots, 32)
        self.assertEqual(sum(execution.counts.values()), 32)
        self.assertEqual(len(backend.submissions), 1)

        evidence = {
            "schema_version": "1.0",
            "device_id": device.device_id,
            "platform": device.platform,
            "model_id": selected.capabilities.model_id,
            "reference_dataset_id": dataset.dataset_id,
            "reference_valid": reference_report.valid,
            "reference_tolerance_passed": reference_report.tolerance_passed,
            "hardware_backend_id": capabilities.backend_id,\n            "target_platform": device.platform,
            "hardware_job_id": execution.job_id,
            "hardware_shots": execution.shots,
            "execution_kind": "synthetic_adapter_contract_test",
        }
        import json
        json.dumps(evidence, allow_nan=False)
        self.assertEqual(evidence["execution_kind"], "synthetic_adapter_contract_test")

    def test_plugin_discovery_and_loading_are_explicit(self):
        with patch.object(plugin_discovery, "entry_points", return_value={
            self.entry_point.group: [self.entry_point]
        }):
            catalog = quenting.PlatformPluginCatalog()
            candidates = catalog.discover()
            self.assertEqual(self.entry_point.load_calls, 0)
            with self.assertRaises(PermissionError):
                catalog.load(candidates[0])
            self.assertEqual(self.entry_point.load_calls, 0)
            self.assertIs(catalog.load(candidates[0], approved=True), self.plugin)
            self.assertEqual(self.entry_point.load_calls, 1)

    def test_incompatible_device_fails_before_plugin_evaluation(self):
        incompatible = quenting.DeviceDigitalTwin(
            "other-device", "photonic", 1,
            parameters=(quenting.DeviceParameter("frequency", 5.1, "GHz", "fixture"),),
        )
        registry = quenting.PlatformModelRegistry()
        registry.register(self.plugin)
        with self.assertRaisesRegex(ValueError, "platform_mismatch"):
            registry.select(self.plugin.capabilities.model_id, incompatible)

    def test_hardware_platform_mismatch_fails_before_submission(self):
        capabilities = quenting.HardwareBackendCapabilities(
            "q3.synthetic.superconducting", "synthetic", "Superconducting fixture",
            program_formats=("openqasm",),
            supported_platforms=("superconducting",),
            max_shots=128,
        )
        backend = _SyntheticHardwareBackend(capabilities)
        runner = quenting.HardwareRunner(backend)
        with self.assertRaisesRegex(ValueError, "not supported"):
            runner.run(quenting.Circuit(1), shots=8, target_platform="photonic")
        self.assertEqual(backend.submissions, [])

    def test_hardware_path_fails_closed_without_backend(self):
        runner = quenting.HardwareRunner()
        self.assertIsNone(runner.get_capabilities())
        with self.assertRaisesRegex(RuntimeError, "no quantum hardware backend"):
            runner.run(quenting.Circuit(1), shots=8)

    def test_hardware_capability_limits_reject_before_submission(self):
        capabilities = quenting.HardwareBackendCapabilities(
            "q3.synthetic.limited", "synthetic", "Limited QPU",
            program_formats=("openqasm",),
            supported_platforms=("superconducting",),
            max_shots=8,
        )
        backend = _SyntheticHardwareBackend(capabilities)
        runner = quenting.HardwareRunner(backend)
        with self.assertRaisesRegex(ValueError, "max_shots"):
            runner.run(quenting.Circuit(1), shots=9, target_platform="superconducting")
        self.assertEqual(backend.submissions, [])


if __name__ == "__main__":
    unittest.main()
