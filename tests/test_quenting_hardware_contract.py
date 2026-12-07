"""Q3.11 provider-neutral hardware adapter contract tests."""
import unittest

from idiot import quenting


class _FakeBackend:
    def __init__(self, capabilities=None):
        self.capabilities = capabilities
        self.calls = []

    def get_capabilities(self):
        return self.capabilities

    def run(self, qasm, shots, options):
        self.calls.append((qasm, shots, options))
        return quenting.HardwareExecutionResult(
            job_id="job-1",
            backend_name="fake-backend",
            shots=shots,
            counts={"0": shots},
            timestamp_utc="2026-12-07T00:00:00Z",
        )


class QuentingHardwareAdapterContractTests(unittest.TestCase):
    def make_capabilities(self, **overrides):
        values = {
            "backend_id": "example.qpu",
            "provider": "Example Provider",
            "display_name": "Example QPU",
            "program_formats": ("openqasm",),
            "supported_platforms": ("superconducting",),
            "max_shots": 4096,
        }
        values.update(overrides)
        return quenting.HardwareBackendCapabilities(**values)

    def test_capabilities_are_public_versioned_and_serializable(self):
        capabilities = self.make_capabilities()
        self.assertEqual(capabilities.schema_version,
                         quenting.HARDWARE_CAPABILITIES_SCHEMA_VERSION)
        self.assertEqual(capabilities.as_dict()["backend_id"], "example.qpu")
        self.assertEqual(capabilities.as_dict()["program_formats"], ["openqasm"])

    def test_capabilities_reject_invalid_schema_and_limits(self):
        with self.assertRaises(ValueError):
            self.make_capabilities(schema_version="99")
        with self.assertRaises(ValueError):
            self.make_capabilities(max_shots=0)
        with self.assertRaises(ValueError):
            self.make_capabilities(program_formats=("openqasm", "openqasm"))
        with self.assertRaises(TypeError):
            self.make_capabilities(program_formats=["openqasm"])

    def test_runner_exposes_explicit_backend_capabilities(self):
        backend = _FakeBackend(self.make_capabilities())
        runner = quenting.HardwareRunner(backend)
        self.assertEqual(runner.get_capabilities(), backend.capabilities)

    def test_runner_rejects_unsupported_format_before_submission(self):
        backend = _FakeBackend(self.make_capabilities(program_formats=("qiskit",)))
        runner = quenting.HardwareRunner(backend)
        with self.assertRaisesRegex(ValueError, "does not declare openqasm support"):
            runner.run(quenting.Circuit(1), shots=10)
        self.assertEqual(backend.calls, [])

    def test_runner_enforces_declared_shot_limit_before_submission(self):
        backend = _FakeBackend(self.make_capabilities(max_shots=10))
        runner = quenting.HardwareRunner(backend)
        with self.assertRaisesRegex(ValueError, "max_shots"):
            runner.run(quenting.Circuit(1), shots=11, target_platform="superconducting")
        self.assertEqual(backend.calls, [])

    def test_runner_requires_and_enforces_declared_platform_before_submission(self):
        backend = _FakeBackend(self.make_capabilities())
        runner = quenting.HardwareRunner(backend)
        with self.assertRaisesRegex(ValueError, "target_platform is required"):
            runner.run(quenting.Circuit(1), shots=10)
        with self.assertRaisesRegex(ValueError, "not supported"):
            runner.run(quenting.Circuit(1), shots=10, target_platform="photonic")
        self.assertEqual(backend.calls, [])

    def test_runner_accepts_an_explicit_supported_platform(self):
        backend = _FakeBackend(self.make_capabilities())
        result = quenting.HardwareRunner(backend).run(
            quenting.Circuit(1), shots=10, target_platform="superconducting"
        )
        self.assertEqual(result.shots, 10)
        self.assertEqual(len(backend.calls), 1)

    def test_runner_preserves_legacy_adapter_compatibility(self):
        backend = _FakeBackend()
        backend.get_capabilities = None
        result = quenting.HardwareRunner(backend).run(
            quenting.Circuit(1), shots=12, options={"tag": "compat"}
        )
        self.assertEqual(result.shots, 12)
        self.assertEqual(backend.calls[0][1:], (12, {"tag": "compat"}))

    def test_invalid_capability_provider_fails_closed(self):
        backend = _FakeBackend()
        backend.get_capabilities = lambda: {"max_shots": 100}
        with self.assertRaisesRegex(TypeError, "HardwareBackendCapabilities"):
            quenting.HardwareRunner(backend).get_capabilities()


if __name__ == "__main__":
    unittest.main()
