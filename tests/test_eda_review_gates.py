import hashlib
import unittest

from idiot.eda import (
    ArtifactRef, EvidenceToolVersion, NormalizedFinding, ReviewDecisionEvent,
    ReviewDecisionLedger, ReviewDecisionRecord, RevisionNodeRef,
    VerificationCheckRef, VerificationExecutionRecord, VerificationResultSet,
    VerificationReviewException, VerificationReviewGate,
    build_evidence_bundle, evaluate_verification_review_gate,
)


class VerificationReviewGateTests(unittest.TestCase):
    def setUp(self):
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-1",
            content_digest="a" * 64,
        )
        check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="ERC", source_ref="tacto:erc", tool_ref="kicad", tool_version="9",
        )
        execution = VerificationExecutionRecord(
            execution_id="exec-1", check_ref=check, target_revision=self.revision,
            status="passed", recorded_at="2026-12-09T10:10:00+05:30",
            started_at="2026-12-09T10:00:00+05:30",
            completed_at="2026-12-09T10:05:00+05:30", evidence_digest="b" * 64,
        )
        finding = NormalizedFinding(
            finding_id="finding-1", execution=execution, code="erc",
            severity="info", message="ERC completed", source_refs=("report:erc",),
        )
        result_set = VerificationResultSet("results-1", execution, (finding,), ())
        data = b"verification report"
        artifact = ArtifactRef(
            "report-1", "report", "text/plain", "host://report",
            hashlib.sha256(data).hexdigest(), len(data),
        )
        from idiot.eda import verify_evidence_artifact
        self.bundle = build_evidence_bundle(
            "bundle-1", result_set, "c" * 64, "d" * 64, (artifact,),
            (verify_evidence_artifact(artifact, data),),
            (EvidenceToolVersion("provider", "adapter", "1", "tool", "9"),),
            "2026-12-09T10:15:00+05:30",
        )
        self.gate = VerificationReviewGate.from_bundle(
            "gate-1", self.bundle, ("user:alice", "user:bob"),
            "2026-12-09T10:16:00+05:30",
        )
        self.ledger = ReviewDecisionLedger()

    def record(self, reviewer, decision="approved", scope="verification_gate",
               exception_id="", decision_id=None, rationale="Reviewed exact evidence"):
        metadata = {
            "verification_review_gate_id": self.gate.gate_id,
            "evidence_bundle_digest": self.gate.evidence_bundle_digest,
        }
        if exception_id:
            metadata["exception_id"] = exception_id
        record = ReviewDecisionRecord(
            decision_id=decision_id or "{}-{}-{}".format(scope, reviewer, exception_id or "gate"),
            target=self.revision, reviewer_ref=reviewer, decision=decision,
            decided_at="2026-12-09T10:20:00+05:30", rationale=rationale,
            review_scope=scope, metadata=metadata,
        )
        self.ledger.record_decision(record)
        return record

    def evaluate(self, exceptions=()):
        return evaluate_verification_review_gate(
            self.gate, self.ledger, "2026-12-09T10:30:00+05:30", exceptions,
        )

    def test_gate_is_bound_to_exact_bundle_and_revision(self):
        self.assertEqual(self.gate.target_revision, self.revision)
        self.assertEqual(self.gate.evidence_bundle_id, self.bundle.bundle_id)
        self.assertEqual(self.gate.evidence_bundle_digest, self.bundle.digest())
        self.assertEqual(len(self.gate.digest()), 64)

    def test_requires_all_named_human_reviewers(self):
        self.record("user:alice")
        self.assertEqual(self.evaluate().status, "pending")
        self.record("user:bob")
        report = self.evaluate()
        self.assertEqual(report.status, "approved")
        self.assertEqual(len(report.decision_digests), 2)
        self.assertEqual(len(report.digest()), 64)

    def test_rejection_and_changes_requested_block_gate(self):
        self.record("user:alice")
        self.record("user:bob", decision="rejected", rationale="Evidence incomplete")
        self.assertEqual(self.evaluate().status, "rejected")

    def test_wrong_bundle_decision_does_not_count(self):
        record = ReviewDecisionRecord(
            decision_id="wrong-bundle", target=self.revision,
            reviewer_ref="user:alice", decision="approved",
            decided_at="2026-12-09T10:20:00+05:30",
            rationale="Reviewed", review_scope="verification_gate",
            metadata={
                "verification_review_gate_id": self.gate.gate_id,
                "evidence_bundle_digest": "f" * 64,
            },
        )
        self.ledger.record_decision(record)
        self.assertEqual(self.evaluate().status, "pending")

    def test_exception_requires_rationale_and_separate_human_approval(self):
        exception = VerificationReviewException(
            exception_id="exception-1", gate_id=self.gate.gate_id,
            target_revision=self.revision,
            evidence_bundle_digest=self.gate.evidence_bundle_digest,
            subject_ref="check:erc-2", rationale="Vendor model is unavailable; alternative evidence attached",
            requested_by="user:engineer",
            requested_at="2026-12-09T10:17:00+05:30",
        )
        self.record("user:alice")
        self.record("user:bob")
        self.assertEqual(self.evaluate((exception,)).status, "exception_review_pending")
        self.record("user:alice", scope="verification_gate_exception", exception_id="exception-1")
        self.assertEqual(self.evaluate((exception,)).status, "exception_review_pending")
        self.record("user:bob", scope="verification_gate_exception", exception_id="exception-1")
        report = self.evaluate((exception,))
        self.assertEqual(report.status, "approved")
        self.assertEqual(report.exception_statuses[0]["status"], "approved")

    def test_revocation_is_reflected_in_audit_and_gate_status(self):
        alice = self.record("user:alice")
        self.record("user:bob")
        self.ledger.record_event(ReviewDecisionEvent(
            event_id="revoke-alice", decision_id=alice.decision_id,
            event_type="revoked", actor_ref="user:admin",
            occurred_at="2026-12-09T10:25:00+05:30",
            rationale="Evidence bundle was superseded",
        ))
        report = self.evaluate()
        self.assertEqual(report.status, "invalidated")
        self.assertEqual(len(report.event_digests), 1)

    def test_exception_cannot_cross_gate_or_bundle(self):
        wrong_gate = VerificationReviewException(
            exception_id="bad", gate_id="other", target_revision=self.revision,
            evidence_bundle_digest=self.gate.evidence_bundle_digest,
            subject_ref="check:x", rationale="Reason", requested_by="user:a",
            requested_at="2026-12-09T10:17:00+05:30",
        )
        with self.assertRaisesRegex(ValueError, "exact review gate"):
            self.evaluate((wrong_gate,))
        wrong_bundle = VerificationReviewException(
            exception_id="bad-bundle", gate_id=self.gate.gate_id,
            target_revision=self.revision, evidence_bundle_digest="f" * 64,
            subject_ref="check:x", rationale="Reason", requested_by="user:a",
            requested_at="2026-12-09T10:17:00+05:30",
        )
        with self.assertRaisesRegex(ValueError, "digest does not match"):
            self.evaluate((wrong_bundle,))

    def test_naive_as_of_and_duplicate_decisions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            evaluate_verification_review_gate(self.gate, self.ledger, "2026-12-09T10:30:00")
        self.record("user:alice", decision_id="alice-1")
        self.record("user:alice", decision_id="alice-2")
        with self.assertRaisesRegex(ValueError, "multiple decisions"):
            self.evaluate()


if __name__ == "__main__":
    unittest.main()
