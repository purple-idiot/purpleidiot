import unittest
from concurrent.futures import ThreadPoolExecutor

from idiot.eda import (
    EDAJob, IdempotencyConflictError, IdempotencyCapacityError,
    MemoryIdempotencyStore,
    RetryPolicy, evaluate_retry, ProviderJobObservation,
    reconcile_interrupted_job,
)


NOW = "2026-12-09T12:00:00+00:00"
REQUEST_DIGEST = "a" * 64
RESULT_DIGEST = "b" * 64


def make_job(state="running", provider_job_id="provider-42"):
    return EDAJob(
        "job-42", "request-42", REQUEST_DIGEST, "adapter.test",
        state, "2026-12-09T11:00:00+00:00", "2026-12-09T11:30:00+00:00",
        provider_job_id=provider_job_id,
    )


class IdempotencyLedgerTests(unittest.TestCase):
    def test_first_claim_authorizes_execution_and_hides_raw_key(self):
        store = MemoryIdempotencyStore()
        decision = store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
        self.assertEqual(decision.action, "execute")
        self.assertNotIn("client-key-1", str(decision.record.as_dict()))
        self.assertEqual(len(decision.record.key_digest), 64)

    def test_same_key_and_digest_never_authorizes_second_execution(self):
        store = MemoryIdempotencyStore()
        first = store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
        second = store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-2", NOW)
        self.assertEqual(first.action, "execute")
        self.assertEqual(second.action, "reconcile_existing")
        self.assertEqual(second.record.job_id, "job-1")

    def test_completed_and_failed_records_reuse_existing_result(self):
        for final_state in ("completed", "failed"):
            store = MemoryIdempotencyStore()
            store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
            store.update_state("client-key-1", "job-1", "dispatched")
            store.update_state("client-key-1", "job-1", final_state)
            again = store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-2", NOW)
            self.assertEqual(again.action, "reuse_existing")
            self.assertEqual(again.record.job_id, "job-1")

    def test_same_key_with_different_request_digest_is_conflict(self):
        store = MemoryIdempotencyStore()
        store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
        with self.assertRaises(IdempotencyConflictError):
            store.claim("client-key-1", "c" * 64, "adapter.test", "job-2", NOW)

    def test_same_key_with_different_adapter_is_conflict(self):
        store = MemoryIdempotencyStore()
        store.claim("client-key-1", REQUEST_DIGEST, "adapter.one", "job-1", NOW)
        with self.assertRaises(IdempotencyConflictError):
            store.claim("client-key-1", REQUEST_DIGEST, "adapter.two", "job-2", NOW)

    def test_idempotency_state_transitions_are_monotonic(self):
        store = MemoryIdempotencyStore()
        store.claim("client-key-1", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
        store.update_state("client-key-1", "job-1", "dispatched")
        store.update_state("client-key-1", "job-1", "indeterminate")
        store.update_state("client-key-1", "job-1", "completed")
        with self.assertRaises(ValueError):
            store.update_state("client-key-1", "job-1", "dispatched")
        with self.assertRaises(ValueError):
            store.update_state("client-key-1", "wrong-job", "completed")

    def test_concurrent_claims_produce_exactly_one_execute_decision(self):
        store = MemoryIdempotencyStore()
        def claim(index):
            return store.claim("shared-key", REQUEST_DIGEST, "adapter.test", "job-{}".format(index), NOW)
        with ThreadPoolExecutor(max_workers=12) as pool:
            decisions = list(pool.map(claim, range(40)))
        self.assertEqual(sum(item.action == "execute" for item in decisions), 1)
        self.assertEqual(len({item.record.job_id for item in decisions}), 1)

    def test_invalid_keys_and_record_states_are_rejected(self):
        store = MemoryIdempotencyStore()
        with self.assertRaises(ValueError):
            store.claim("", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
        with self.assertRaises(ValueError):
            store.claim("key with spaces", REQUEST_DIGEST, "adapter.test", "job-1", NOW)

    def test_bounded_store_refuses_new_claims_without_evicting_existing(self):
        store = MemoryIdempotencyStore(max_records=1)
        first = store.claim("key-one", REQUEST_DIGEST, "adapter.test", "job-1", NOW)
        with self.assertRaises(IdempotencyCapacityError):
            store.claim("key-two", REQUEST_DIGEST, "adapter.test", "job-2", NOW)
        replay = store.claim("key-one", REQUEST_DIGEST, "adapter.test", "job-3", NOW)
        self.assertEqual(replay.record, first.record)
        self.assertEqual(replay.action, "reconcile_existing")


class RetryPolicyTests(unittest.TestCase):
    def setUp(self):
        self.policy = RetryPolicy(
            max_attempts=4, retryable_error_codes=("provider_timeout", "busy"),
            initial_backoff_seconds=2, backoff_multiplier=3,
            max_backoff_seconds=10,
        )

    def test_retry_backoff_is_deterministic_and_capped(self):
        first = evaluate_retry(self.policy, "provider_timeout", 1, NOW)
        second = evaluate_retry(self.policy, "provider_timeout", 2, NOW)
        third = evaluate_retry(self.policy, "provider_timeout", 3, NOW)
        self.assertEqual((first.delay_seconds, second.delay_seconds, third.delay_seconds), (2, 6, 10))
        self.assertEqual(first.next_attempt_at, "2026-12-09T12:00:02+00:00")

    def test_retry_allowlist_and_attempt_ceiling_are_enforced(self):
        denied_code = evaluate_retry(self.policy, "invalid_request", 1, NOW)
        denied_limit = evaluate_retry(self.policy, "busy", 4, NOW)
        self.assertFalse(denied_code.allowed)
        self.assertEqual(denied_code.reason_code, "error_not_retryable")
        self.assertFalse(denied_limit.allowed)
        self.assertEqual(denied_limit.reason_code, "attempt_limit_reached")

    def test_retry_policy_rejects_unbounded_or_invalid_configuration(self):
        with self.assertRaises(ValueError):
            RetryPolicy(21, ("busy",))
        with self.assertRaises(ValueError):
            RetryPolicy(3, ("not safe!",))
        with self.assertRaises(ValueError):
            RetryPolicy(3, ("busy",), 10, 2, 5)

    def test_retry_evaluation_requires_valid_attempt_and_timezone(self):
        with self.assertRaises(ValueError):
            evaluate_retry(self.policy, "busy", 0, NOW)
        with self.assertRaises(ValueError):
            evaluate_retry(self.policy, "busy", 1, "2026-12-09T12:00:00")


class InterruptedJobRecoveryTests(unittest.TestCase):
    def observation(self, state, **kwargs):
        values = {
            "job_id": "job-42", "provider_job_id": "provider-42",
            "provider_state": state, "observed_at": NOW,
        }
        values.update(kwargs)
        return ProviderJobObservation(**values)

    def test_running_observation_resumes_polling_without_provider_call(self):
        decision = reconcile_interrupted_job(
            make_job("queued"), self.observation("running"), NOW
        )
        self.assertEqual(decision.action, "resume_polling")
        self.assertEqual(decision.job.state, "running")

    def test_success_requires_digest_and_is_accepted_with_evidence(self):
        with self.assertRaises(ValueError):
            self.observation("succeeded")
        decision = reconcile_interrupted_job(
            make_job(), self.observation("succeeded", result_digest=RESULT_DIGEST), NOW
        )
        self.assertEqual(decision.action, "accept_result")
        self.assertEqual(decision.job.result_digest, RESULT_DIGEST)
        self.assertEqual(decision.job.state, "succeeded")

    def test_failed_observation_is_sanitized_and_normalized(self):
        observation = self.observation(
            "failed", error_code="provider_timeout",
            error_message="authorization=Bearer top-secret",
        )
        self.assertNotIn("top-secret", observation.error_message)
        decision = reconcile_interrupted_job(make_job(), observation, NOW)
        self.assertEqual(decision.action, "accept_failure")
        self.assertEqual(decision.job.error_code, "provider_timeout")
        self.assertNotIn("top-secret", decision.job.error_message)

    def test_stale_and_future_observations_require_manual_review(self):
        stale = self.observation(
            "succeeded", observed_at="2026-12-09T11:00:00+00:00",
            result_digest=RESULT_DIGEST,
        )
        future = self.observation(
            "succeeded", observed_at="2026-12-09T13:00:00+00:00",
            result_digest=RESULT_DIGEST,
        )
        old = reconcile_interrupted_job(make_job(), stale, NOW, 30)
        ahead = reconcile_interrupted_job(make_job(), future, NOW)
        self.assertEqual(old.reason_code, "provider_observation_stale")
        self.assertEqual(ahead.reason_code, "provider_observation_future")
        self.assertEqual(old.job.state, "running")
        self.assertEqual(ahead.job.state, "running")

    def test_missing_or_mismatched_observation_never_changes_job(self):
        job = make_job()
        missing = reconcile_interrupted_job(job, None, NOW)
        self.assertEqual(missing.action, "manual_review")
        with self.assertRaises(ValueError):
            reconcile_interrupted_job(
                job, self.observation("running", job_id="other-job"), NOW
            )
        with self.assertRaises(ValueError):
            reconcile_interrupted_job(
                make_job(provider_job_id=""), self.observation("running"), NOW
            )

    def test_cancel_requested_never_regresses_and_waits_for_cancellation(self):
        decision = reconcile_interrupted_job(
            make_job("cancel_requested"), self.observation("running"), NOW
        )
        self.assertEqual(decision.action, "await_cancellation")
        self.assertEqual(decision.job.state, "cancel_requested")
        cancelled = reconcile_interrupted_job(
            make_job("cancel_requested"), self.observation("cancelled"), NOW
        )
        self.assertEqual(cancelled.job.state, "cancelled")

    def test_provider_cancel_requested_is_not_treated_as_terminal(self):
        decision = reconcile_interrupted_job(
            make_job("running"), self.observation("cancel_requested"), NOW
        )
        self.assertEqual(decision.action, "await_cancellation")
        self.assertEqual(decision.job.state, "cancel_requested")

    def test_terminal_jobs_are_immutable_under_reconciliation(self):
        terminal = make_job("succeeded")
        decision = reconcile_interrupted_job(
            terminal, self.observation("failed", error_code="provider_timeout"), NOW
        )
        self.assertEqual(decision.action, "already_terminal")
        self.assertEqual(decision.job, terminal)

    def test_provider_state_regression_requires_manual_review(self):
        decision = reconcile_interrupted_job(
            make_job("running"), self.observation("queued"), NOW
        )
        self.assertEqual(decision.action, "manual_review")
        self.assertEqual(decision.reason_code, "provider_state_regression")
        self.assertEqual(decision.job.state, "running")

    def test_unknown_provider_state_is_preserved_as_terminal_unknown(self):
        decision = reconcile_interrupted_job(
            make_job(), self.observation("unknown"), NOW
        )
        self.assertEqual(decision.action, "mark_unknown")
        self.assertEqual(decision.job.state, "unknown")


if __name__ == "__main__":
    unittest.main()
