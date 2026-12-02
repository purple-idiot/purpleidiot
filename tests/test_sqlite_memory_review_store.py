import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from idiot.ai import (
    MemoryCandidate,
    MemoryExtractionService,
    MemoryReviewService,
    MemoryService,
    SQLiteMemoryReviewStore,
    SQLiteMemoryStore,
)


class Extractor:
    def __init__(self, candidates):
        self.candidates = candidates

    def extract(self, text, *, source_ref):
        return self.candidates


class SQLiteMemoryReviewStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.review_path = os.path.join(self.directory.name, "reviews.sqlite3")
        self.memory_path = os.path.join(self.directory.name, "memory.sqlite3")
        self.memory_store = SQLiteMemoryStore(self.memory_path)
        self.memory = MemoryService(
            self.memory_store, owner_id="owner-a", namespace="workspace-a"
        )
        candidate = MemoryCandidate(
            content="The project uses Python.",
            proposed_kind="semantic",
            source_ref="conversation:turn-20",
            confidence=0.95,
            rationale="Explicit source statement.",
            candidate_id="candidate-20",
            evidence="We use Python.",
            metadata={"tags": ["project"]},
        )
        extraction = MemoryExtractionService(
            Extractor((candidate,))
        ).extract("We use Python.", source_ref="conversation:turn-20")
        self.item = MemoryReviewService().prepare(extraction)[0]
        self.store = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a"
        )

    def tearDown(self):
        self.store.close()
        self.memory_store.close()
        self.directory.cleanup()

    def test_enqueue_survives_store_restart_with_candidate_and_assessment(self):
        record = self.store.enqueue(self.item)
        review_id = record.review_id
        self.assertEqual(record.status, "pending")
        self.assertEqual(record.item.candidate, self.item.candidate)
        self.assertEqual(record.events[0].event_type, "enqueued")
        self.store.close()

        reopened = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a"
        )
        try:
            restored = reopened.get(review_id)
            self.assertEqual(restored.item.candidate, self.item.candidate)
            self.assertEqual(
                restored.item.assessment.memory_snapshot,
                self.item.assessment.memory_snapshot,
            )
            self.assertEqual(restored.status, "pending")
        finally:
            reopened.close()

    def test_decision_and_audit_event_survive_restart(self):
        record = self.store.enqueue(self.item)
        decision = MemoryReviewService().decide(
            self.item, action="approve", reviewer="trusted-session-user",
            reason="Checked against the evidence.",
        )
        decided = self.store.decide(record.review_id, decision)
        self.assertEqual(decided.status, "approved")
        self.assertEqual(decided.decision, decision)
        self.assertEqual(decided.events[-1].action, "approve")
        self.assertEqual(decided.events[-1].reviewer, "trusted-session-user")

        self.store.close()
        reopened = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a"
        )
        try:
            restored = reopened.get(record.review_id)
            self.assertEqual(restored.status, "approved")
            self.assertEqual(restored.decision, decision)
            self.assertEqual(len(restored.events), 2)
        finally:
            reopened.close()

    def test_decision_cannot_be_replayed(self):
        record = self.store.enqueue(self.item)
        decision = MemoryReviewService().decide(
            self.item, action="reject", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)
        with self.assertRaisesRegex(ValueError, "terminal decision"):
            self.store.decide(record.review_id, decision)

    def test_decision_must_match_exact_review_snapshot(self):
        record = self.store.enqueue(self.item)
        decision = MemoryReviewService().decide(
            self.item, action="approve", reviewer="trusted-session-user"
        )
        from idiot.ai import MemoryDecision
        tampered = MemoryDecision(
            candidate_id=decision.candidate_id,
            action=decision.action,
            reviewer=decision.reviewer,
            candidate_fingerprint=decision.candidate_fingerprint,
            memory_snapshot="0" * 64,
        )
        with self.assertRaisesRegex(ValueError, "memory snapshot"):
            self.store.decide(record.review_id, tampered)
        self.assertEqual(self.store.get(record.review_id).status, "pending")

    def test_scopes_are_isolated(self):
        record = self.store.enqueue(self.item)
        other = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-b", namespace="workspace-a"
        )
        try:
            self.assertIsNone(other.get(record.review_id))
            self.assertEqual(other.list(), ())
            with self.assertRaises(KeyError):
                other.decide(record.review_id, MemoryReviewService().decide(
                    self.item, action="reject", reviewer="reviewer"
                ))
        finally:
            other.close()

    def test_list_filters_by_state(self):
        pending = self.store.enqueue(self.item)
        decision = MemoryReviewService().decide(
            self.item, action="defer", reviewer="trusted-session-user"
        )
        self.store.decide(pending.review_id, decision)
        self.assertEqual(self.store.list(status="pending"), ())
        self.assertEqual(self.store.list(status="deferred")[0].review_id, pending.review_id)


    def test_expired_pending_item_is_retained_with_audit_event(self):
        queue = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a",
            pending_ttl_seconds=0,
        )
        try:
            record = queue.enqueue(self.item)
            expired = queue.get(record.review_id)
            self.assertEqual(expired.status, "expired")
            self.assertIsNotNone(expired.expires_at)
            self.assertEqual(
                [event.event_type for event in expired.events],
                ["enqueued", "expired"],
            )
            self.assertEqual(queue.list(status="expired")[0].review_id, record.review_id)
            self.assertEqual(queue.expire_pending(), 0)
        finally:
            queue.close()

    def test_expired_item_cannot_be_decided(self):
        queue = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a",
            pending_ttl_seconds=0,
        )
        try:
            record = queue.enqueue(self.item)
            decision = MemoryReviewService().decide(
                self.item, action="approve", reviewer="trusted-session-user"
            )
            with self.assertRaisesRegex(ValueError, "expired"):
                queue.decide(record.review_id, decision)
            self.assertEqual(queue.get(record.review_id).status, "expired")
        finally:
            queue.close()

    def test_retention_can_be_disabled_explicitly(self):
        queue = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a",
            pending_ttl_seconds=None,
        )
        try:
            record = queue.enqueue(self.item)
            self.assertIsNone(record.expires_at)
            self.assertEqual(queue.expire_pending(), 0)
            self.assertEqual(queue.get(record.review_id).status, "pending")
        finally:
            queue.close()

    def test_expiry_requires_non_negative_finite_ttl(self):
        for ttl in (-1, float("inf"), float("nan"), True):
            with self.subTest(ttl=ttl):
                with self.assertRaises(ValueError):
                    SQLiteMemoryReviewStore(
                        self.review_path, owner_id="owner-a",
                        namespace="workspace-a", pending_ttl_seconds=ttl,
                    )

    def test_approved_review_commit_is_idempotent_and_audited(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user",
            reason="Verified against the source.",
        )
        approved = self.store.decide(record.review_id, decision)

        saved = self.store.commit(record.review_id, review, self.memory)
        self.assertEqual(saved.id, "review:" + record.review_id)
        self.assertEqual(self.store.get(record.review_id).status, "committed")
        self.assertEqual(self.store.get(record.review_id).memory_id, saved.id)
        self.assertEqual(len(self.memory.list()), 1)

        retried = self.store.commit(record.review_id, review, self.memory)
        self.assertEqual(retried.id, saved.id)
        self.assertEqual(len(self.memory.list()), 1)
        events = self.store.get(record.review_id).events
        self.assertEqual([event.event_type for event in events], [
            "enqueued", "decision_recorded", "memory_committed"
        ])

    def test_commit_recovers_after_memory_write_before_queue_ack(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)

        # Simulate a process stopping after the memory transaction committed.
        saved = review.commit(
            record.item, decision, self.memory,
            memory_id="review:" + record.review_id,
        )
        self.assertEqual(self.store.get(record.review_id).status, "approved")

        recovered = self.store.commit(record.review_id, review, self.memory)
        self.assertEqual(recovered.id, saved.id)
        self.assertEqual(self.store.get(record.review_id).status, "committed")
        self.assertEqual(len(self.memory.list()), 1)

    def test_stale_approved_review_is_marked_stale_for_reassessment(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)
        self.memory.remember("An unrelated memory changed after assessment.")

        with self.assertRaisesRegex(ValueError, "memory changed after assessment"):
            self.store.commit(record.review_id, review, self.memory)
        stale = self.store.get(record.review_id)
        self.assertEqual(stale.status, "stale")
        self.assertEqual(stale.events[-1].event_type, "assessment_stale")
        self.assertEqual(len(self.memory.list()), 1)

    def test_commit_rejects_memory_service_from_different_owner(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)
        other_memory = MemoryService(
            self.memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        with self.assertRaisesRegex(ValueError, "scope must match"):
            self.store.commit(record.review_id, review, other_memory)
        self.assertEqual(self.store.get(record.review_id).status, "approved")
        self.assertEqual(self.memory.list(), ())
        self.assertEqual(other_memory.list(), ())

    def test_commit_rejects_memory_service_from_different_namespace(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)
        other_memory = MemoryService(
            self.memory_store, owner_id="owner-a", namespace="workspace-b"
        )
        with self.assertRaisesRegex(ValueError, "scope must match"):
            self.store.commit(record.review_id, review, other_memory)
        self.assertEqual(self.store.get(record.review_id).status, "approved")
        self.assertEqual(self.memory.list(), ())
        self.assertEqual(other_memory.list(), ())

    def test_unrelated_value_error_does_not_mark_review_stale(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)

        class FailingReviewService:
            def commit(self, *args, **kwargs):
                raise ValueError("unrelated validation failure")

        with self.assertRaisesRegex(ValueError, "unrelated validation"):
            self.store.commit(record.review_id, FailingReviewService(), self.memory)
        self.assertEqual(self.store.get(record.review_id).status, "approved")
        self.assertEqual(self.memory.list(), ())

    def test_committed_review_reports_missing_or_expired_memory(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)
        saved = self.store.commit(record.review_id, review, self.memory)
        self.assertTrue(self.memory.forget(saved.id))
        with self.assertRaisesRegex(RuntimeError, "no longer active"):
            self.store.commit(record.review_id, review, self.memory)

    def test_only_approved_reviews_can_be_committed(self):
        record = self.store.enqueue(self.item)
        with self.assertRaisesRegex(ValueError, "only approved"):
            self.store.commit(record.review_id, MemoryReviewService(), self.memory)
        self.assertEqual(self.memory.list(), ())

    def test_queue_does_not_write_memory(self):
        self.store.enqueue(self.item)
        self.assertEqual(self.memory.list(), ())


    def test_concurrent_decisions_from_separate_connections_record_exactly_one_winner(self):
        first = self.store.enqueue(self.item)
        second_store = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a"
        )
        barrier = Barrier(2)
        decisions = (
            MemoryReviewService().decide(
                first.item, action="approve", reviewer="reviewer-a"
            ),
            MemoryReviewService().decide(
                first.item, action="reject", reviewer="reviewer-b"
            ),
        )

        def decide(queue, decision):
            barrier.wait(timeout=5)
            try:
                queue.decide(first.review_id, decision)
                return "accepted"
            except ValueError:
                return "rejected"

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(
                    lambda args: decide(*args),
                    ((self.store, decisions[0]), (second_store, decisions[1])),
                ))
            self.assertEqual(sorted(outcomes), ["accepted", "rejected"])
            record = self.store.get(first.review_id)
            self.assertIn(record.status, ("approved", "rejected"))
            self.assertEqual(len(record.events), 2)
            self.assertEqual(record.events[-1].event_type, "decision_recorded")
            self.assertEqual(
                record.decision.action,
                "approve" if record.status == "approved" else "reject",
            )
        finally:
            second_store.close()

    def test_concurrent_idempotent_commits_from_separate_connections_write_once(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)
        second_store = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a"
        )
        barrier = Barrier(2)

        def commit(queue):
            barrier.wait(timeout=5)
            return queue.commit(record.review_id, review, self.memory)

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                saved_entries = list(pool.map(commit, (self.store, second_store)))
            self.assertEqual(
                {entry.id for entry in saved_entries},
                {"review:" + record.review_id},
            )
            self.assertEqual(len(self.memory.list()), 1)
            committed = self.store.get(record.review_id)
            self.assertEqual(committed.status, "committed")
            self.assertEqual(
                [event.event_type for event in committed.events],
                ["enqueued", "decision_recorded", "memory_committed"],
            )
        finally:
            second_store.close()

    def test_commit_recovery_after_review_store_reopen(self):
        record = self.store.enqueue(self.item)
        review = MemoryReviewService()
        decision = review.decide(
            record.item, action="approve", reviewer="trusted-session-user"
        )
        self.store.decide(record.review_id, decision)

        # Simulate a crash after the authoritative memory write but before
        # the review queue records its committed acknowledgement.
        saved = review.commit(
            record.item, decision, self.memory,
            memory_id="review:" + record.review_id,
        )
        self.store.close()

        reopened = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a"
        )
        try:
            recovered = reopened.commit(record.review_id, review, self.memory)
            self.assertEqual(recovered.id, saved.id)
            self.assertEqual(reopened.get(record.review_id).status, "committed")
            self.assertEqual(len(self.memory.list()), 1)
            self.assertEqual(
                [event.event_type for event in reopened.get(record.review_id).events],
                ["enqueued", "decision_recorded", "memory_committed"],
            )
        finally:
            reopened.close()


    def test_concurrent_expiry_and_decision_append_only_one_expiry_event(self):
        queue = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a",
            pending_ttl_seconds=0,
        )
        other = SQLiteMemoryReviewStore(
            self.review_path, owner_id="owner-a", namespace="workspace-a",
            pending_ttl_seconds=0,
        )
        try:
            record = queue.enqueue(self.item)
            decision = MemoryReviewService().decide(
                record.item, action="approve", reviewer="trusted-session-user"
            )
            barrier = Barrier(2)

            def decide():
                barrier.wait(timeout=5)
                try:
                    queue.decide(record.review_id, decision)
                    return "decided"
                except ValueError as exc:
                    self.assertIn("expired", str(exc))
                    return "expired"

            def expire():
                barrier.wait(timeout=5)
                return other.expire_pending()

            with ThreadPoolExecutor(max_workers=2) as pool:
                decision_result = pool.submit(decide)
                expiry_result = pool.submit(expire)
                self.assertIn(decision_result.result(), ("expired",))
                self.assertIn(expiry_result.result(), (0, 1))

            expired = queue.get(record.review_id)
            self.assertEqual(expired.status, "expired")
            self.assertEqual(
                [event.event_type for event in expired.events],
                ["enqueued", "expired"],
            )
        finally:
            other.close()
            queue.close()


if __name__ == "__main__":
    unittest.main()
