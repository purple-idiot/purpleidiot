import asyncio
import unittest
from datetime import datetime, timezone

from idiot.quenting.instrument import (
    DeterministicInstrumentSimulator,
    InstrumentAdapterError,
    InstrumentAdapterRunner,
    InstrumentCapabilities,
    InstrumentExecutionResult,
    InstrumentIdentity,
    InstrumentMeasurement,
    InstrumentRequest,
    InstrumentTimeoutError,
)


def request(**overrides):
    values = {
        "request_id": "request-001",
        "operation": "measure",
        "parameters": {"value": 12.5, "unit": "K"},
        "timeout_seconds": 1.0,
        "operator": "operator-1",
        "authorization_id": "approval-001",
        "safety_checks": ("interlock_confirmed",),
        "provenance": {"work_order": "WO-001"},
    }
    values.update(overrides)
    return InstrumentRequest(**values)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class FakeInstrument:
    def __init__(self, *, delay=0.0, identity=None, result=None):
        self.capabilities = InstrumentCapabilities(
            instrument_id="lab.instrument-1",
            provider="test.fake",
            model="fake-model",
            operations=("measure", "configure"),
            required_safety_checks=("interlock_confirmed",),
            max_timeout_seconds=5.0,
        )
        self.delay = delay
        self.identity = identity or InstrumentIdentity(
            "lab.instrument-1", "Test Manufacturer", "fake-model", "SERIAL-1", "FW-1"
        )
        self.result = result
        self.connected = False
        self.cancelled = []
        self.configuration = None

    def get_capabilities(self):
        return self.capabilities

    async def connect(self):
        self.connected = True

    async def identify(self):
        return self.identity

    async def configure(self, configuration):
        self.configuration = configuration

    async def execute(self, submitted):
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.result is not None:
            return self.result
        now = timestamp()
        return InstrumentExecutionResult(
            submitted.request_id,
            self.capabilities.instrument_id,
            "completed",
            (InstrumentMeasurement("temperature", 12.5, "K"),),
            now,
            now,
            {"source": "fake-test-adapter"},
        )

    async def cancel(self, request_id):
        self.cancelled.append(request_id)

    async def disconnect(self):
        self.connected = False


class InstrumentSDKModelTests(unittest.TestCase):
    def test_capabilities_require_non_empty_operations(self):
        with self.assertRaises(ValueError):
            InstrumentCapabilities("id", "provider", "model", ())

    def test_capabilities_reject_duplicate_operations(self):
        with self.assertRaises(ValueError):
            InstrumentCapabilities("id", "provider", "model", ("measure", "measure"))

    def test_capabilities_reject_invalid_timeout_and_schema(self):
        with self.assertRaises(ValueError):
            InstrumentCapabilities("id", "provider", "model", ("measure",), max_timeout_seconds=float("inf"))
        with self.assertRaises(ValueError):
            InstrumentCapabilities("id", "provider", "model", ("measure",), schema_version="9")

    def test_request_requires_explicit_operator_and_authorization(self):
        with self.assertRaises(ValueError):
            request(operator="")
        with self.assertRaises(ValueError):
            request(authorization_id="")

    def test_request_rejects_non_finite_parameters(self):
        with self.assertRaises(ValueError):
            request(parameters={"value": float("nan")})

    def test_request_rejects_invalid_timeout_and_duplicate_safety_checks(self):
        with self.assertRaises(ValueError):
            request(timeout_seconds=0)
        with self.assertRaises(ValueError):
            request(safety_checks=("interlock_confirmed", "interlock_confirmed"))

    def test_measurement_rejects_negative_uncertainty(self):
        with self.assertRaises(ValueError):
            InstrumentMeasurement("temperature", 1.0, "K", uncertainty=-0.1)

    def test_measurement_rejects_non_finite_value(self):
        with self.assertRaises(ValueError):
            InstrumentMeasurement("temperature", float("nan"), "K")


class InstrumentSDKRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_adapter_fails_closed(self):
        with self.assertRaises(InstrumentAdapterError):
            await InstrumentAdapterRunner().connect()

    async def test_lifecycle_connect_configure_execute_disconnect(self):
        adapter = FakeInstrument()
        runner = InstrumentAdapterRunner(adapter)
        identity = await runner.connect()
        self.assertEqual(identity.instrument_id, adapter.capabilities.instrument_id)
        await runner.configure({"range": "low", "averaging": 4})
        self.assertEqual(adapter.configuration["averaging"], 4)
        result = await runner.execute(request())
        self.assertEqual(result.request_id, "request-001")
        self.assertEqual(result.measurements[0].value, 12.5)
        await runner.disconnect()
        self.assertFalse(runner.connected)
        self.assertFalse(adapter.connected)

    async def test_execution_before_connect_is_rejected(self):
        with self.assertRaises(InstrumentAdapterError):
            await InstrumentAdapterRunner(FakeInstrument()).execute(request())

    async def test_identity_mismatch_disconnects_and_fails(self):
        adapter = FakeInstrument(identity=InstrumentIdentity(
            "different-id", "Test Manufacturer", "fake-model"
        ))
        runner = InstrumentAdapterRunner(adapter)
        with self.assertRaises(InstrumentAdapterError):
            await runner.connect()
        self.assertFalse(adapter.connected)
        self.assertFalse(runner.connected)

    async def test_unsupported_operation_is_rejected_before_adapter_call(self):
        adapter = FakeInstrument()
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request(operation="calibrate"))
        await runner.disconnect()

    async def test_required_safety_checks_are_enforced(self):
        adapter = FakeInstrument()
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request(safety_checks=()))
        await runner.disconnect()

    async def test_timeout_cannot_exceed_adapter_declaration(self):
        adapter = FakeInstrument()
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request(timeout_seconds=6.0))
        await runner.disconnect()

    async def test_timeout_requests_cancellation(self):
        adapter = FakeInstrument(delay=0.2)
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentTimeoutError):
            await runner.execute(request(timeout_seconds=0.01))
        self.assertEqual(adapter.cancelled, ["request-001"])
        await runner.disconnect()

    async def test_mismatched_result_request_id_is_rejected(self):
        now = timestamp()
        wrong = InstrumentExecutionResult(
            "different-request", "lab.instrument-1", "completed",
            (InstrumentMeasurement("temperature", 12.5, "K"),), now, now,
            {"source": "test"},
        )
        adapter = FakeInstrument(result=wrong)
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request())
        await runner.disconnect()


    async def test_mismatched_result_instrument_id_is_rejected(self):
        now = timestamp()
        wrong = InstrumentExecutionResult(
            "request-001", "different-instrument", "completed",
            (InstrumentMeasurement("temperature", 12.5, "K"),), now, now,
            {"source": "test"},
        )
        adapter = FakeInstrument(result=wrong)
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request())
        await runner.disconnect()

    async def test_completed_result_requires_measurements(self):
        now = timestamp()
        empty = InstrumentExecutionResult(
            "request-001", "lab.instrument-1", "completed", (), now, now,
            {"source": "test"},
        )
        adapter = FakeInstrument(result=empty)
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request())
        await runner.disconnect()

    async def test_non_completed_result_is_rejected(self):
        now = timestamp()
        failed = InstrumentExecutionResult(
            "request-001", "lab.instrument-1", "failed", (), now, now, {"source": "test"},
        )
        adapter = FakeInstrument(result=failed)
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        with self.assertRaises(InstrumentAdapterError):
            await runner.execute(request())
        await runner.disconnect()

    async def test_deterministic_simulator_is_explicitly_software_only(self):
        runner = InstrumentAdapterRunner(DeterministicInstrumentSimulator())
        await runner.connect()
        result = await runner.execute(request(
            safety_checks=("simulator_selected",)
        ))
        self.assertEqual(result.provenance["execution"], "software_simulation")
        self.assertEqual(result.measurements[0].value, 12.5)
        await runner.disconnect()

    async def test_disconnect_is_idempotent(self):
        adapter = FakeInstrument()
        runner = InstrumentAdapterRunner(adapter)
        await runner.connect()
        await runner.disconnect()
        await runner.disconnect()
        self.assertFalse(runner.connected)


if __name__ == "__main__":
    unittest.main()
