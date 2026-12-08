import unittest

from idiot.eda import (
    AdapterRegistry,
    ArtifactRef,
    DesignRef,
    EDAJob,
    EDARequest,
    EDAService,
    MemoryJobStore,
    normalize_adapter_error,
    ToolCapabilities,
    transition_job,
)


SHA = "b" * 64


class FakeAdapter:
    def __init__(self, status="queued", submit_id="provider-1", cancel=True, failure=None):
        self._capabilities = ToolCapabilities(
            "adapter.test", "1.0", "Test EDA", "1.0",
            ("drc", "export"), ("application/json",), ("text/plain",),
        )
        self.provider_status = status
        self.submit_id = submit_id
        self.cancel_result = cancel
        self.failure = failure
        self.validated = 0

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, request):
        self.validated += 1
        if self.failure == "validate":
            raise ValueError("request is invalid")

    def submit(self, request):
        if self.failure == "submit":
            raise RuntimeError("provider unavailable")
        return self.submit_id

    def status(self, job_id):
        if self.failure == "status":
            raise RuntimeError("status endpoint unavailable")
        return self.provider_status

    def cancel(self, job_id):
        if self.failure == "cancel":
            raise RuntimeError("cancel endpoint unavailable")
        return self.cancel_result


def make_request():
    artifact = ArtifactRef(
        "source-1", "input", "application/json", "workspace://source", SHA, 12
    )
    return EDARequest(
        "request-1", "project-1",
        DesignRef("tacto.electronics", "design-1", "rev-1"),
        "drc", (artifact,),
    )


def make_service(adapter):
    registry = AdapterRegistry()
    registry.register(adapter)
    store = MemoryJobStore()
    clock_values = iter([
        "2026-12-08T10:00:00+00:00",
        "2026-12-08T10:00:01+00:00",
        "2026-12-08T10:00:02+00:00",
        "2026-12-08T10:00:03+00:00",
        "2026-12-08T10:00:04+00:00",
    ])
    return EDAService(registry, store, clock=lambda: next(clock_values)), store


class EDAJobLifecycleTests(unittest.TestCase):
    def test_adapter_error_redacts_credentials_and_bounds_message(self):
        code, message = normalize_adapter_error(
            RuntimeError("authorization=Bearer super-secret api_key=private-key https://provider.example/report?sig=signed-secret")
        )
        self.assertEqual(code, "adapter_error")
        self.assertNotIn("super-secret", message)
        self.assertNotIn("private-key", message)
        self.assertNotIn("signed-secret", message)
        self.assertIn("[REDACTED]", message)

    def test_job_state_transitions_and_terminal_immutability(self):
        job = EDAJob(
            "job-1", "request-1", "a" * 64, "adapter.test",
            "queued", "2026-12-08T10:00:00+00:00", "2026-12-08T10:00:00+00:00",
        )
        running = transition_job(job, "running")
        succeeded = transition_job(running, "succeeded")
        self.assertTrue(succeeded.terminal)
        with self.assertRaisesRegex(ValueError, "invalid job transition"):
            transition_job(succeeded, "running")

    def test_invalid_state_and_failed_job_without_code_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported job state"):
            EDAJob("j", "r", "a" * 64, "a", "started", "t", "t")
        with self.assertRaisesRegex(ValueError, "error_code"):
            EDAJob("j", "r", "a" * 64, "a", "failed", "t", "t")

    def test_submit_validates_and_records_provider_job(self):
        adapter = FakeAdapter()
        service, store = make_service(adapter)
        job = service.submit(make_request(), "adapter.test", "job-1")
        self.assertEqual(job.state, "queued")
        self.assertEqual(job.provider_job_id, "provider-1")
        self.assertEqual(adapter.validated, 1)
        self.assertEqual(store.get("job-1"), job)

    def test_submit_rejects_unsupported_operation_before_job_creation(self):
        adapter = FakeAdapter()
        service, store = make_service(adapter)
        request = EDARequest(
            "request-2", "project-1",
            DesignRef("tacto.electronics", "design-1", "rev-1"),
            "simulate",
        )
        with self.assertRaisesRegex(ValueError, "operation"):
            service.submit(request, "adapter.test", "job-2")
        self.assertEqual(len(store._jobs), 0)

    def test_submit_captures_provider_failure_as_failed_job(self):
        adapter = FakeAdapter(failure="submit")
        service, store = make_service(adapter)
        job = service.submit(make_request(), "adapter.test", "job-1")
        self.assertEqual(job.state, "failed")
        self.assertEqual(job.error_code, "adapter_error")
        self.assertIn("provider unavailable", job.error_message)
        self.assertEqual(store.get("job-1"), job)

    def test_submit_rejects_empty_provider_job_id_as_failure(self):
        adapter = FakeAdapter(submit_id=" ")
        service, store = make_service(adapter)
        job = service.submit(make_request(), "adapter.test", "job-1")
        self.assertEqual(job.state, "failed")
        self.assertEqual(job.error_code, "adapter_error")

    def test_refresh_tracks_running_then_success(self):
        adapter = FakeAdapter(status="running")
        service, store = make_service(adapter)
        service.submit(make_request(), "adapter.test", "job-1")
        running = service.refresh("job-1")
        self.assertEqual(running.state, "running")
        adapter.provider_status = "succeeded"
        succeeded = service.refresh("job-1")
        self.assertEqual(succeeded.state, "succeeded")
        self.assertTrue(succeeded.terminal)

    def test_refresh_normalizes_provider_failure_and_invalid_status(self):
        adapter = FakeAdapter(status="failed")
        service, store = make_service(adapter)
        service.submit(make_request(), "adapter.test", "job-1")
        failed = service.refresh("job-1")
        self.assertEqual(failed.state, "failed")
        self.assertEqual(failed.error_code, "provider_failed")

        adapter2 = FakeAdapter(status="not-a-state")
        service2, store2 = make_service(adapter2)
        service2.submit(make_request(), "adapter.test", "job-2")
        failed2 = service2.refresh("job-2")
        self.assertEqual(failed2.state, "failed")
        self.assertEqual(failed2.error_code, "adapter_error")

    def test_cancel_is_request_not_terminal_completion(self):
        adapter = FakeAdapter(status="running", cancel=True)
        service, store = make_service(adapter)
        service.submit(make_request(), "adapter.test", "job-1")
        running = service.refresh("job-1")
        self.assertEqual(running.state, "running")
        cancel_requested = service.cancel("job-1")
        self.assertEqual(cancel_requested.state, "cancel_requested")
        self.assertFalse(cancel_requested.terminal)
        adapter.provider_status = "cancelled"
        cancelled = service.refresh("job-1")
        self.assertEqual(cancelled.state, "cancelled")
        self.assertTrue(cancelled.terminal)

    def test_cancel_rejection_keeps_current_state(self):
        adapter = FakeAdapter(cancel=False)
        service, store = make_service(adapter)
        queued = service.submit(make_request(), "adapter.test", "job-1")
        self.assertEqual(service.cancel("job-1"), queued)

    def test_cancel_error_is_normalized(self):
        adapter = FakeAdapter(failure="cancel")
        service, store = make_service(adapter)
        service.submit(make_request(), "adapter.test", "job-1")
        failed = service.cancel("job-1")
        self.assertEqual(failed.state, "failed")
        self.assertEqual(failed.error_code, "adapter_error")

    def test_cancel_requested_does_not_regress_to_running(self):
        adapter = FakeAdapter(status="running", cancel=True)
        service, store = make_service(adapter)
        service.submit(make_request(), "adapter.test", "job-1")
        service.cancel("job-1")
        adapter.provider_status = "running"
        still_cancelling = service.refresh("job-1")
        self.assertEqual(still_cancelling.state, "cancel_requested")

    def test_job_store_rejects_identity_mutation(self):
        store = MemoryJobStore()
        job = EDAJob(
            "job-1", "request-1", "a" * 64, "adapter.test",
            "queued", "t", "t",
        )
        store.create(job)
        mutated = EDAJob(
            "job-1", "request-2", "a" * 64, "adapter.test",
            "queued", "t", "t",
        )
        with self.assertRaisesRegex(ValueError, "identity"):
            store.update(mutated)


if __name__ == "__main__":
    unittest.main()
