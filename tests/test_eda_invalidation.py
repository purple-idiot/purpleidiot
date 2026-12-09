import unittest

from idiot.eda import (
    EvidenceDependencyRef, EvidenceInvalidationDecision,
    EvidenceInvalidationLedger, RevisionImpactEdge, RevisionImpactGraph,
    RevisionNodeRef, assess_evidence_invalidation,
)


class EvidenceInvalidationTests(unittest.TestCase):
    def setUp(self):
        self.changed = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-1",
            content_digest="a" * 64,
        )
        self.replacement = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-2",
            content_digest="b" * 64,
        )
        self.layout = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="layout", object_id="layout-1", revision="rev-1",
            content_digest="c" * 64,
        )
        self.unrelated = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="other-board", revision="rev-1",
            content_digest="d" * 64,
        )
        self.graph = RevisionImpactGraph()
        for node in (self.changed, self.layout, self.unrelated):
            self.graph.register_node(node)
        self.graph.add_edge(RevisionImpactEdge(
            edge_id="edge-1", source=self.changed, target=self.layout,
            relationship="generated_from", recorded_at="2026-12-09T10:00:00+05:30",
        ))
        self.dependencies = (
            EvidenceDependencyRef(
                evidence_kind="verification_execution", evidence_id="erc-run-1",
                evidence_digest="e" * 64, target_revision=self.changed,
                recorded_at="2026-12-09T10:01:00+05:30",
            ),
            EvidenceDependencyRef(
                evidence_kind="review_decision", evidence_id="review-1",
                evidence_digest="f" * 64, target_revision=self.layout,
                recorded_at="2026-12-09T10:02:00+05:30",
            ),
            EvidenceDependencyRef(
                evidence_kind="native_artifact", evidence_id="other-artifact",
                evidence_digest="1" * 64, target_revision=self.unrelated,
                recorded_at="2026-12-09T10:03:00+05:30",
            ),
        )

    def assess(self, dependencies=None):
        return assess_evidence_invalidation(
            change_id="change-1", changed_revision=self.changed,
            replacement_revision=self.replacement, impact_graph=self.graph,
            dependencies=self.dependencies if dependencies is None else dependencies,
            recorded_at="2026-12-09T10:04:00+05:30",
        )

    def test_direct_and_transitive_evidence_become_candidates(self):
        report = self.assess()
        self.assertEqual(len(report.candidates), 2)
        self.assertEqual({item.dependency.evidence_id for item in report.candidates},
                         {"erc-run-1", "review-1"})
        self.assertEqual(
            {item.depth for item in report.candidates}, {0, 1}
        )
        self.assertEqual(len(report.digest()), 64)
        self.assertTrue(all(item.status == "potentially_stale" for item in report.candidates))

    def test_unrelated_revision_is_not_included(self):
        report = self.assess()
        self.assertNotIn("other-artifact", {item.dependency.evidence_id for item in report.candidates})

    def test_domain_crossing_is_rejected(self):
        foreign = RevisionNodeRef(
            project_id="project-1", domain="quenting.quantum",
            object_kind="layout", object_id="q-layout", revision="r1",
            content_digest="2" * 64,
        )
        dependency = EvidenceDependencyRef(
            evidence_kind="verification_execution", evidence_id="foreign-run",
            evidence_digest="3" * 64, target_revision=foreign,
            recorded_at="2026-12-09T10:01:00+05:30",
        )
        with self.assertRaisesRegex(ValueError, "changed project and domain"):
            self.assess((dependency,))

    def test_replacement_must_be_new_revision_and_digest(self):
        same_digest = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-2",
            content_digest="a" * 64,
        )
        with self.assertRaisesRegex(ValueError, "distinct"):
            assess_evidence_invalidation(
                "change-2", self.changed, same_digest, self.graph,
                self.dependencies, "2026-12-09T10:04:00+05:30",
            )

    def test_revalidated_disposition_requires_new_evidence_digest(self):
        decision = EvidenceInvalidationDecision(
            decision_id="decision-1", evidence_kind="verification_execution",
            evidence_id="erc-run-1", evidence_digest="e" * 64,
            change_id="change-1", decision="revalidated",
            actor_ref="user:reviewer", recorded_at="2026-12-09T10:05:00+05:30",
            rationale="Reran check against the new revision",
            replacement_evidence_digest="4" * 64,
        )
        ledger = EvidenceInvalidationLedger()
        ledger.record(decision)
        self.assertEqual(ledger.get("decision-1").digest(), decision.digest())
        self.assertEqual(len(ledger.list_for_evidence(
            "verification_execution", "erc-run-1", "e" * 64
        )), 1)

    def test_confirmed_stale_can_transition_to_revalidated(self):
        ledger = EvidenceInvalidationLedger()
        first = EvidenceInvalidationDecision(
            decision_id="stale-1", evidence_kind="verification_execution",
            evidence_id="erc-run-1", evidence_digest="e" * 64,
            change_id="change-1", decision="confirmed_stale",
            actor_ref="user:reviewer", recorded_at="2026-12-09T10:05:00+05:30",
            rationale="Design input changed",
        )
        second = EvidenceInvalidationDecision(
            decision_id="revalidated-1", evidence_kind="verification_execution",
            evidence_id="erc-run-1", evidence_digest="e" * 64,
            change_id="change-1", decision="revalidated",
            actor_ref="user:reviewer", recorded_at="2026-12-09T10:15:00+05:30",
            rationale="Verification rerun completed on replacement revision",
            replacement_evidence_digest="6" * 64,
        )
        ledger.record(first)
        ledger.record(second)
        self.assertEqual(
            [item.decision for item in ledger.list_for_evidence(
                "verification_execution", "erc-run-1", "e" * 64
            )],
            ["confirmed_stale", "revalidated"],
        )

    def test_evidence_dependency_must_match_registered_revision_digest(self):
        mismatched = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="layout", object_id="layout-1", revision="rev-1",
            content_digest="7" * 64,
        )
        dependency = EvidenceDependencyRef(
            evidence_kind="verification_execution", evidence_id="mismatched-run",
            evidence_digest="8" * 64, target_revision=mismatched,
            recorded_at="2026-12-09T10:01:00+05:30",
        )
        with self.assertRaisesRegex(ValueError, "exact registered immutable revision"):
            self.assess((dependency,))

    def test_disposition_requires_rationale_and_is_append_only(self):
        ledger = EvidenceInvalidationLedger()
        decision = EvidenceInvalidationDecision(
            decision_id="decision-1", evidence_kind="review_decision",
            evidence_id="review-1", evidence_digest="f" * 64,
            change_id="change-1", decision="confirmed_stale",
            actor_ref="user:reviewer", recorded_at="2026-12-09T10:05:00+05:30",
            rationale="Underlying design revision changed",
        )
        ledger.record(decision)
        with self.assertRaisesRegex(ValueError, "cannot transition"):
            ledger.record(EvidenceInvalidationDecision(
                decision_id="decision-2", evidence_kind="review_decision",
                evidence_id="review-1", evidence_digest="f" * 64,
                change_id="change-1", decision="not_affected",
                actor_ref="user:reviewer", recorded_at="2026-12-09T10:06:00+05:30",
                rationale="Second contradictory disposition",
            ))
        with self.assertRaisesRegex(ValueError, "require a rationale"):
            EvidenceInvalidationDecision(
                decision_id="decision-3", evidence_kind="review_decision",
                evidence_id="review-2", evidence_digest="5" * 64,
                change_id="change-1", decision="not_affected",
                actor_ref="user:reviewer", recorded_at="2026-12-09T10:06:00+05:30",
                rationale=" ",
            )


if __name__ == "__main__":
    unittest.main()
