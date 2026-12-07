"""Acceptance tests for Quenting Q8.4 hardware-in-the-loop testing."""
import asyncio
import unittest

from idiot.quenting.hardware_in_loop import (
    HARDWARE_IN_LOOP_SCHEMA_VERSION,
    LIVE_HARDWARE_ACKNOWLEDGEMENT,
    HILMeasurementExpectation,
    HardwareInLoopTestCase,
    HardwareInLoopTestSuite,
)
from idiot.quenting.instrument import (
    DeterministicInstrumentSimulator,
    InstrumentAdapterRunner,
    InstrumentExecutionResult,
    InstrumentMeasurement,
    InstrumentRequest,
)


def make_request(request_id):
    return InstrumentRequest(
        request_id=request_id,
        operation="measure",
        parameters={"value": 0.75, "unit": "arb"},
        operator="test-operator",
        authorization_id="test-authorization",
        safety_checks=("simulator_selected",),
        provenance={"test": "q8.4", "source": "unit-test"},
    )


class ClassifiedSimulator(DeterministicInstrumentSimulator):
    def __init__(self, classification="software_simulation", value=0.75, unit="arb",
                 fail=False):
        super().__init__()
        self.classification = classification
        self.value = value
        self.unit = unit
        self.fail = fail
        self.connect_calls = 0
        self.execute_calls = 0

    async def connect(self):
        self.connect_calls += 1
        await super().connect()

    async def execute(self, request):
        self.execute_calls += 1
        if self.fail:
            raise RuntimeError("secret provider diagnostic must not be retained")
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        return InstrumentExecutionResult(
            request_id=request.request_id,
            instrument_id="simulator.instrument",
            status="completed",
            measurements=(InstrumentMeasurement("signal", self.value, self.unit),),
            started_at_utc=now,
            completed_at_utc=now,
            provenance={"execution": self.classification, "test": "fixture"},
        )



class BlockingSimulator(ClassifiedSimulator):
    def __init__(self):
        super().__init__()
        self.started = asyncio.Event()
        self.cancel_calls = 0

    async def execute(self, request):
        self.execute_calls += 1
        self.started.set()
        await asyncio.Event().wait()

    async def cancel(self, request_id):
        self.cancel_calls += 1


class HardwareInLoopTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.adapter = ClassifiedSimulator()
        self.runner = InstrumentAdapterRunner(self.adapter)
        await self.runner.connect()
        self.case = HardwareInLoopTestCase(
            "measurement-range",
            make_request("request-1"),
            (HILMeasurementExpectation("signal", "arb", 0.5, 1.0),),
        )

    async def asyncTearDown(self):
        await self.runner.disconnect()

    def suite(self, mode="simulator", cases=None):
        return HardwareInLoopTestSuite(
            "suite-1", self.runner, "quenting.simulator", "simulator.instrument",
            mode, cases or (self.case,),
        )

    async def test_simulator_contract_suite_passes_with_classified_evidence(self):
        report = await self.suite().run()
        self.assertEqual(report.status, "passed")
        self.assertEqual(report.passed_count, 1)
        self.assertEqual(report.failed_count, 0)
        self.assertEqual(report.evidence_classification, "software_simulation")
        self.assertEqual(self.adapter.execute_calls, 1)

    async def test_suite_does_not_connect_implicitly(self):
        await self.runner.disconnect()
        with self.assertRaisesRegex(RuntimeError, "already be connected"):
            await self.suite().run()
        self.assertEqual(self.adapter.connect_calls, 1)

    async def test_provider_sandbox_requires_opt_in(self):
        with self.assertRaises(PermissionError):
            await self.suite("provider_sandbox").run()
        self.assertEqual(self.adapter.execute_calls, 0)

    async def test_provider_sandbox_accepts_explicit_opt_in_and_classification(self):
        self.adapter.classification = "provider_sandbox"
        report = await self.suite("provider_sandbox").run(allow_sandbox=True)
        self.assertEqual(report.status, "passed")
        self.assertEqual(report.evidence_classification, "provider_sandbox")

    async def test_live_hardware_requires_opt_in_and_exact_acknowledgement(self):
        suite = self.suite("live_hardware")
        with self.assertRaises(PermissionError):
            await suite.run()
        with self.assertRaises(PermissionError):
            await suite.run(allow_live_hardware=True, live_acknowledgement="yes")
        self.assertEqual(self.adapter.execute_calls, 0)

    async def test_live_hardware_runs_only_after_explicit_acknowledgement(self):
        self.adapter.classification = "live_hardware"
        report = await self.suite("live_hardware").run(
            allow_live_hardware=True,
            live_acknowledgement=LIVE_HARDWARE_ACKNOWLEDGEMENT,
        )
        self.assertEqual(report.status, "passed")
        self.assertEqual(report.evidence_classification, "live_hardware")

    async def test_wrong_execution_classification_fails_closed(self):
        report = await self.suite("provider_sandbox").run(allow_sandbox=True)
        self.assertEqual(report.status, "failed")
        self.assertIn("classification", report.cases[0].error)

    async def test_missing_measurement_fails(self):
        case = HardwareInLoopTestCase(
            "missing", make_request("request-missing"),
            (HILMeasurementExpectation("other", "arb"),),
        )
        report = await self.suite(cases=(case,)).run()
        self.assertEqual(report.status, "failed")
        self.assertIn("missing", report.cases[0].error)

    async def test_unit_mismatch_fails(self):
        self.adapter.unit = "volts"
        report = await self.suite().run()
        self.assertEqual(report.status, "failed")
        self.assertIn("unit", report.cases[0].error)

    async def test_measurement_outside_declared_bounds_fails(self):
        self.adapter.value = 1.5
        report = await self.suite().run()
        self.assertEqual(report.status, "failed")
        self.assertIn("exceeds", report.cases[0].error)

    async def test_lower_bound_is_inclusive(self):
        self.adapter.value = 0.5
        report = await self.suite().run()
        self.assertEqual(report.status, "passed")

    async def test_suite_continues_after_one_case_fails(self):
        self.adapter.value = 1.5
        second = HardwareInLoopTestCase(
            "second", make_request("request-2"),
            (HILMeasurementExpectation("signal", "arb", 1.0, 2.0),),
        )
        report = await self.suite(cases=(self.case, second)).run()
        self.assertEqual(report.status, "failed")
        self.assertEqual(report.failed_count, 1)
        self.assertEqual(report.passed_count, 1)
        self.assertEqual(self.adapter.execute_calls, 2)

    async def test_suite_cancellation_reaches_selected_adapter(self):
        await self.runner.disconnect()
        self.adapter = BlockingSimulator()
        self.runner = InstrumentAdapterRunner(self.adapter)
        await self.runner.connect()
        task = asyncio.create_task(self.suite().run())
        await asyncio.wait_for(self.adapter.started.wait(), timeout=1.0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self.adapter.cancel_calls, 1)

    async def test_provider_exception_text_is_redacted(self):
        self.adapter.fail = True
        report = await self.suite().run()
        self.assertEqual(report.status, "failed")
        self.assertNotIn("secret provider diagnostic", report.cases[0].error)
        self.assertIn("diagnostics omitted", report.cases[0].error)

    async def test_selection_must_match_connected_runner(self):
        with self.assertRaisesRegex(ValueError, "provider_id"):
            bad = HardwareInLoopTestSuite(
                "bad", self.runner, "other.provider", "simulator.instrument",
                "simulator", (self.case,),
            )
            await bad.run()

    async def test_case_and_request_ids_must_be_unique(self):
        duplicate = HardwareInLoopTestCase(
            "measurement-range", make_request("request-2"),
            (HILMeasurementExpectation("signal", "arb"),),
        )
        with self.assertRaisesRegex(ValueError, "case IDs"):
            self.suite(cases=(self.case, duplicate))
        duplicate_request = HardwareInLoopTestCase(
            "second", self.case.request,
            (HILMeasurementExpectation("signal", "arb"),),
        )
        with self.assertRaisesRegex(ValueError, "request IDs"):
            self.suite(cases=(self.case, duplicate_request))

    async def test_expectation_validation_and_schema_constant(self):
        self.assertEqual(HARDWARE_IN_LOOP_SCHEMA_VERSION, "1.0")
        with self.assertRaises(ValueError):
            HILMeasurementExpectation("signal", "arb", 2.0, 1.0)
        with self.assertRaises(ValueError):
            HILMeasurementExpectation("signal", "arb", float("nan"), None)
        with self.assertRaises(ValueError):
            HardwareInLoopTestCase("empty", make_request("empty"), ())


if __name__ == "__main__":
    unittest.main()
