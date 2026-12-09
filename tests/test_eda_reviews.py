import unittest

from idiot.eda import (
    ReviewDecisionEvent, ReviewDecisionLedger, ReviewDecisionRecord,
    RevisionNodeRef,
)


class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.target = RevisionNodeRef(
            project_id="project-1",
            domain="tacto.product",
            object_kind="design",
            object_id="board-1",
            revision="rev-7",
            content_digest="a" * 64,
        )

    def decision(self, **overrides):
        values = {
            "decision_id": "decision-1",
            "target": self.target,
            "reviewer_ref": "user:reviewer-42",
            "decision": "approved",
            "decided_at": "2026-12-09T09:00:00+05:30",
            "rationale": "Reviewed against the submitted evidence package",
            "expires_at": "2026-12-16T09:00:00+05:30",
            "review_scope": "revision",
            "metadata": {"review_round": 2},
        }
        values.update(overrides)
        return ReviewDecisionRecord(**values)

    def event(self, **overrides):
        values = {
            "event_id": "event-1",
            "decision_id": "decision-1",
            "event_type": "revoked",
            "actor_ref": "user:review-owner",
            "occurred_at": "2026-12-10T10:00:00+05:30",
            "rationale": "The underlying evidence was superseded",
        }
        values.update(overrides)
        return ReviewDecisionEvent(**values)

    def test_decision_is_immutable_digest_bound_and_revision_scoped(self):
        record = self.decision()
        self.assertEqual(record.target, self.target)
        self.assertEqual(len(record.digest()), 64)
        with self.assertRaises(Exception):
            record.decision = "rejected"

    def test_rejection_and_change_request_require_rationale(self):
        with self.assertRaisesRegex(ValueError, "require a rationale"):
            self.decision(decision="rejected", rationale="")
        with self.assertRaisesRegex(ValueError, "require a rationale"):
            self.decision(decision="changes_requested", rationale="  ")

    def test_timestamps_must_be_timezone_aware_and_expiry_after_decision(self):
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            self.decision(decided_at="2026-12-09T09:00:00")
        with self.assertRaisesRegex(ValueError, "later than decided_at"):
            self.decision(expires_at="2026-12-09T08:00:00+05:30")

    def test_ledger_records_immutable_decisions_and_unique_events(self):
        ledger = ReviewDecisionLedger()
        decision = ledger.record_decision(self.decision())
        self.assertEqual(ledger.get_decision("decision-1"), decision)
        ledger.record_event(self.event())
        self.assertEqual(len(ledger.get_events("decision-1")), 1)
        with self.assertRaisesRegex(ValueError, "already recorded"):
            ledger.record_decision(self.decision())
        with self.assertRaisesRegex(ValueError, "already recorded"):
            ledger.record_event(self.event())

    def test_status_at_resolves_approval_expiry_and_revocation(self):
        ledger = ReviewDecisionLedger()
        ledger.record_decision(self.decision())
        self.assertEqual(
            ledger.status_at("decision-1", "2026-12-09T10:00:00+05:30"),
            "approved",
        )
        self.assertEqual(
            ledger.status_at("decision-1", "2026-12-16T09:00:00+05:30"),
            "expired",
        )
        ledger.record_event(self.event())
        self.assertEqual(
            ledger.status_at("decision-1", "2026-12-10T10:00:00+05:30"),
            "revoked",
        )
        self.assertEqual(
            ledger.status_at("decision-1", "2026-12-10T09:00:00+05:30"),
            "approved",
        )

    def test_expiry_event_requires_configured_expiry_and_correct_time(self):
        ledger = ReviewDecisionLedger()
        ledger.record_decision(self.decision(expires_at=""))
        with self.assertRaisesRegex(ValueError, "no expiry"):
            ledger.record_event(self.event(event_type="expired"))
        ledger = ReviewDecisionLedger()
        ledger.record_decision(self.decision())
        with self.assertRaisesRegex(ValueError, "cannot predate expires_at"):
            ledger.record_event(self.event(
                event_type="expired",
                occurred_at="2026-12-15T09:00:00+05:30",
            ))

    def test_expired_decision_cannot_be_revoked_after_expiry(self):
        ledger = ReviewDecisionLedger()
        ledger.record_decision(self.decision())
        with self.assertRaisesRegex(ValueError, "cannot be revoked"):
            ledger.record_event(self.event(
                occurred_at="2026-12-17T09:00:00+05:30"
            ))

    def test_only_one_terminal_event_is_allowed(self):
        ledger = ReviewDecisionLedger()
        ledger.record_decision(self.decision())
        ledger.record_event(self.event())
        with self.assertRaisesRegex(ValueError, "terminal review event"):
            ledger.record_event(self.event(
                event_id="event-2",
                event_type="expired",
                occurred_at="2026-12-17T09:00:00+05:30",
            ))

    def test_review_event_cannot_predate_decision_and_needs_rationale(self):
        with self.assertRaisesRegex(ValueError, "require a rationale"):
            self.event(rationale="")
        ledger = ReviewDecisionLedger()
        ledger.record_decision(self.decision())
        with self.assertRaisesRegex(ValueError, "cannot predate"):
            ledger.record_event(self.event(
                occurred_at="2026-12-08T09:00:00+05:30"
            ))

    def test_invalid_schema_and_event_type_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "schema"):
            self.decision(schema_version="2.0")
        with self.assertRaisesRegex(ValueError, "event_type"):
            self.event(event_type="approved")


if __name__ == "__main__":
    unittest.main()
