import asyncio
import os
import tempfile
import unittest
from datetime import datetime, timezone

from idiot.quenting.experiment_scheduler import (
    ExperimentScheduler,
    SQLiteExperimentStore,
)
from idiot.quenting.instrument import (
    InstrumentAdapterRunner,
    InstrumentCapabilities,
    InstrumentExecutionResult,
    InstrumentIdentity,
    InstrumentMeasurement,
    InstrumentRequest,
)


def make_request(request_id, value=1.0):
    return InstrumentRequest(
        request_id=request_id,
        operation="measure",
        parameters={"value": value, "unit": "K"},
        timeout_seconds=2.0,
        operator="operator-test",
        authorization_id="approval-test",
        safety_checks=("safety_ok",),
        provenance={"test_run": "q8.2"},
    )


class RecordingAdapter:
    def __init__(self, *, block=False, fail=False):
        self.capabilities = InstrumentCapabilities(
            "test.instrument", "test.provider", "test-model",
            ("measure",), ("safety_ok",), max_timeout_seconds=5.0,
        )
        self.block = block
        self.fail = fail
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.executed = []
        self.received_requests = []
        self.active_count = 0
        self.max_active = 0
        self.cancelled = []
        self.connected = False

    def get_capabilities(self):
        return self.capabilities

    async def connect(self):
        self.connected = True

    async def identify(self):
        return InstrumentIdentity("test.instrument", "Test", "test-model")

    async def configure(self, configuration):
        return None

    async def execute(self, request):
        self.started.set()
        self.executed.append(request.request_id)
        self.received_requests.append(request)
        self.active_count += 1
        self.max_active = max(self.max_active, self.active_count)
        try:
            if self.block:
                await self.release.wait()
            if self.fail:
                raise RuntimeError("provider diagnostic must not be persisted")
            now = datetime.now(timezone.utc).isoformat()
            return InstrumentExecutionResult(
                request.request_id,
                "test.instrument",
                "completed",
                (InstrumentMeasurement("temperature", request.parameters["value"], "K"),),
                now,
                now,
                {"source": "q8.2-test-adapter"},
            )
        finally:
            self.active_count -= 1

    async def cancel(self, request_id):
        self.cancelled.append(request_id)
        self.release.set()

    async def disconnect(self):
        self.connected = False


class ExperimentSchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = os.path.join(self.temp.name, "scheduler.sqlite3")
        self.adapter = RecordingAdapter()
        self.runner = InstrumentAdapterRunner(self.adapter)
        await self.runner.connect()
        self.store = SQLiteExperimentStore(self.database)
        self.scheduler = ExperimentScheduler(self.runner, self.store)

    async def asyncTearDown(self):
        if not self.scheduler._closed:
            await self.scheduler.shutdown(wait=False)
        if not self.store._closed:
            self.scheduler.close_store()
        await self.runner.disconnect()
        self.temp.cleanup()

    async def test_priority_order_and_fifo_ties(self):
        low = await self.scheduler.submit(make_request("low"), priority=10)
        first = await self.scheduler.submit(make_request("first"), priority=2)
        second = await self.scheduler.submit(make_request("second"), priority=2)
        middle = await self.scheduler.submit(make_request("middle"), priority=5)
        await self.scheduler.start()
        for job_id in (low, first, second, middle):
            job = await self.scheduler.wait(job_id)
            self.assertEqual(job.status, "completed")
        self.assertEqual(self.adapter.executed, ["first", "second", "middle", "low"])

    async def test_single_worker_serializes_instrument_operations(self):
        job_ids = [
            await self.scheduler.submit(make_request("serial-{}".format(index)))
            for index in range(4)
        ]
        await self.scheduler.start()
        jobs = [await self.scheduler.wait(job_id) for job_id in job_ids]
        self.assertTrue(all(job.status == "completed" for job in jobs))
        self.assertEqual(self.adapter.max_active, 1)

    async def test_q81_authorization_and_safety_metadata_are_forwarded(self):
        job_id = await self.scheduler.submit(make_request("metadata-forward"))
        await self.scheduler.start()
        await self.scheduler.wait(job_id)
        forwarded = self.adapter.received_requests[0]
        self.assertEqual(forwarded.authorization_id, "approval-test")
        self.assertEqual(forwarded.operator, "operator-test")
        self.assertEqual(forwarded.safety_checks, ("safety_ok",))
        self.assertEqual(forwarded.provenance["test_run"], "q8.2")

    async def test_state_transitions_only_apply_to_expected_state(self):
        job_id = await self.scheduler.submit(make_request("transitions"))
        self.assertTrue(self.store.mark_running(job_id))
        self.assertFalse(self.store.mark_running(job_id))
        self.assertTrue(self.store.fail(job_id, "test failure"))
        self.assertFalse(self.store.cancel_queued(job_id))
        now = datetime.now(timezone.utc).isoformat()
        result = InstrumentExecutionResult(
            "transitions", "test.instrument", "completed",
            (InstrumentMeasurement("x", 1.0, "K"),), now, now, {"source": "test"},
        )
        self.assertFalse(self.store.complete(job_id, result))
        self.assertEqual(self.store.get_job(job_id).status, "failed")

    async def test_result_is_durably_persisted_and_reloaded(self):
        job_id = await self.scheduler.submit(make_request("durable", 17.25))
        await self.scheduler.start()
        job = await self.scheduler.wait(job_id)
        self.assertEqual(job.result.measurements[0].value, 17.25)
        await self.scheduler.shutdown()
        self.scheduler.close_store()
        self.store = SQLiteExperimentStore(self.database)
        persisted = self.store.get_job(job_id)
        self.assertEqual(persisted.status, "completed")
        self.assertEqual(persisted.result.measurements[0].value, 17.25)
        self.assertEqual(persisted.request.authorization_id, "approval-test")
        self.assertEqual(persisted.request.operator, "operator-test")
        self.assertEqual(persisted.request.safety_checks, ("safety_ok",))
        self.assertEqual(persisted.result.provenance["source"], "q8.2-test-adapter")

    async def test_queued_job_survives_scheduler_restart(self):
        job_id = await self.scheduler.submit(make_request("recover-queued"))
        await self.scheduler.shutdown()
        self.scheduler.close_store()
        self.store = SQLiteExperimentStore(self.database)
        self.scheduler = ExperimentScheduler(self.runner, self.store)
        await self.scheduler.start()
        job = await self.scheduler.wait(job_id)
        self.assertEqual(job.status, "completed")
        self.assertEqual(self.adapter.executed, ["recover-queued"])

    async def test_interrupted_running_job_is_not_replayed(self):
        job_id = await self.scheduler.submit(make_request("interrupted"))
        self.store.mark_running(job_id)
        await self.scheduler.shutdown()
        self.scheduler.close_store()
        self.store = SQLiteExperimentStore(self.database)
        self.scheduler = ExperimentScheduler(self.runner, self.store)
        await self.scheduler.start()
        job = await self.scheduler.get_job(job_id)
        self.assertEqual(job.status, "failed")
        self.assertIn("not automatically replayed", job.error)
        self.assertEqual(self.adapter.executed, [])

    async def test_queued_job_can_be_cancelled_before_start(self):
        job_id = await self.scheduler.submit(make_request("cancel-queued"))
        job = await self.scheduler.cancel(job_id)
        self.assertEqual(job.status, "cancelled")
        await self.scheduler.start()
        self.assertEqual(self.adapter.executed, [])

    async def test_active_job_cancellation_reaches_adapter(self):
        await self.runner.disconnect()
        self.adapter = RecordingAdapter(block=True)
        self.runner = InstrumentAdapterRunner(self.adapter)
        await self.runner.connect()
        self.scheduler = ExperimentScheduler(self.runner, self.store)
        job_id = await self.scheduler.submit(make_request("cancel-running"))
        await self.scheduler.start()
        await asyncio.wait_for(self.adapter.started.wait(), timeout=1.0)
        job = await asyncio.wait_for(self.scheduler.cancel(job_id), timeout=1.0)
        self.assertEqual(job.status, "cancelled")
        self.assertEqual(self.adapter.cancelled, ["cancel-running"])

    async def test_execution_failure_is_persisted_without_provider_diagnostic(self):
        await self.runner.disconnect()
        self.adapter = RecordingAdapter(fail=True)
        self.runner = InstrumentAdapterRunner(self.adapter)
        await self.runner.connect()
        self.scheduler = ExperimentScheduler(self.runner, self.store)
        job_id = await self.scheduler.submit(make_request("fails"))
        await self.scheduler.start()
        job = await self.scheduler.wait(job_id)
        self.assertEqual(job.status, "failed")
        self.assertIn("RuntimeError", job.error)
        self.assertNotIn("provider diagnostic", job.error)

    async def test_scheduler_requires_explicit_q8_1_runner(self):
        with self.assertRaises(TypeError):
            ExperimentScheduler(None)

    async def test_scheduler_does_not_connect_or_discover_instruments(self):
        await self.runner.disconnect()
        job_id = await self.scheduler.submit(make_request("no-connection"))
        await self.scheduler.start()
        job = await self.scheduler.wait(job_id)
        self.assertEqual(job.status, "failed")
        self.assertFalse(self.adapter.connected)

    async def test_duplicate_request_ids_are_rejected(self):
        await self.scheduler.submit(make_request("duplicate"))
        with self.assertRaises(ValueError):
            await self.scheduler.submit(make_request("duplicate"))

    async def test_invalid_priority_is_rejected(self):
        with self.assertRaises(TypeError):
            await self.scheduler.submit(make_request("bad-priority"), priority=True)

    async def test_job_listing_filters_by_state(self):
        job_id = await self.scheduler.submit(make_request("list-me"))
        queued = await self.scheduler.list_jobs(status="queued")
        self.assertEqual([job.job_id for job in queued], [job_id])
        self.assertEqual((await self.scheduler.get_job(job_id)).status, "queued")

    async def test_store_rejects_operations_after_close(self):
        await self.scheduler.shutdown()
        self.scheduler.close_store()
        with self.assertRaises(RuntimeError):
            self.store.list_jobs()


if __name__ == "__main__":
    unittest.main()
