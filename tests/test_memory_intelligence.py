import os
import tempfile
import unittest

from idiot.ai import (
    MemoryCandidate,
    MemoryDecision,
    MemoryIntelligence,
    MemoryService,
    SQLiteMemoryStore,
)


class MemoryIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteMemoryStore(os.path.join(self.directory.name, "memory.sqlite3"))
        self.memory = MemoryService(
            self.store, owner_id="user-a", namespace="workspace-a"
        )
        self.intelligence = MemoryIntelligence(minimum_confidence=0.7)

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def candidate(self, **overrides):
        values = {
            "content": "The project uses Python.",
            "proposed_kind": "semantic",
            "source_ref": "conversation:turn-12",
            "confidence": 0.9,
            "rationale": "Explicitly stated by the user.",
            "candidate_id": "candidate-1",
            "fact_key": "project.language",
        }
        values.update(overrides)
        return MemoryCandidate(**values)

    def test_candidate_validates_required_fields_and_confidence(self):
        with self.assertRaises(ValueError):
            self.candidate(confidence=1.1)
        with self.assertRaises(ValueError):
            self.candidate(confidence=float("nan"))
        with self.assertRaises(ValueError):
            self.candidate(confidence=10 ** 10000)
        with self.assertRaises(ValueError):
            self.candidate(source_ref=" ")
        with self.assertRaises(ValueError):
            self.candidate(proposed_kind="unknown")

    def test_evidence_is_bound_to_review_fingerprint(self):
        candidate = self.candidate(evidence="The project uses Python.")
        assessment = self.intelligence.assess(candidate)
        decision = self.intelligence.decide(
            assessment, action="approve", reviewer="owner"
        )
        altered = self.candidate(evidence="The project uses Java.")
        with self.assertRaisesRegex(ValueError, "reviewed candidate contents"):
            self.intelligence.commit(altered, decision, self.memory)

    def test_evidence_is_persisted_with_approved_memory(self):
        candidate = self.candidate(evidence="The project uses Python.")
        decision = self.intelligence.decide(
            self.intelligence.assess(candidate), action="approve", reviewer="owner"
        )
        saved = self.intelligence.commit(candidate, decision, self.memory)
        self.assertEqual(saved.metadata["evidence"], "The project uses Python.")

    def test_candidate_positional_constructor_remains_compatible(self):
        candidate = MemoryCandidate(
            "A fact.", "semantic", "source:1", 0.9, "Reason", "legacy-id"
        )
        self.assertEqual(candidate.candidate_id, "legacy-id")
        self.assertIsNone(candidate.evidence)

    def test_candidate_metadata_is_recursively_immutable(self):
        source = {"nested": {"labels": ["one"]}}
        candidate = self.candidate(metadata=source)
        source["nested"]["labels"].append("two")
        self.assertEqual(candidate.metadata["nested"]["labels"], ("one",))
        with self.assertRaises(TypeError):
            candidate.metadata["nested"]["new"] = "blocked"

    def test_assessment_is_ready_without_matching_existing_memory(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate)
        self.assertEqual(assessment.status, "ready")
        self.assertEqual(assessment.candidate_id, candidate.candidate_id)

    def test_assessment_detects_normalized_duplicate(self):
        existing = self.memory.remember(
            "  THE project   uses Python. ",
            kind="semantic",
            memory_id="existing-1",
        )
        assessment = self.intelligence.assess(
            self.candidate(), existing=(existing,)
        )
        self.assertEqual(assessment.status, "duplicate")
        self.assertEqual(assessment.duplicate_of, ("existing-1",))

    def test_assessment_detects_fact_key_conflict(self):
        existing = self.memory.remember(
            "The project uses Java.",
            kind="semantic",
            memory_id="existing-2",
            metadata={"fact_key": "project.language"},
        )
        assessment = self.intelligence.assess(
            self.candidate(), existing=(existing,)
        )
        self.assertEqual(assessment.status, "conflict")
        self.assertEqual(assessment.conflicts_with, ("existing-2",))

    def test_duplicate_and_conflict_detection_are_deterministic(self):
        a = self.memory.remember(
            "The project uses Java.",
            kind="semantic",
            memory_id="a",
            metadata={"fact_key": "project.language"},
        )
        b = self.memory.remember(
            "The project uses Python.",
            kind="semantic",
            memory_id="b",
        )
        assessment = self.intelligence.assess(
            self.candidate(), existing=(b, a)
        )
        self.assertEqual(assessment.status, "duplicate")
        self.assertEqual(assessment.duplicate_of, ("b",))
        self.assertEqual(assessment.conflicts_with, ("a",))

    def test_low_confidence_candidate_is_flagged(self):
        assessment = self.intelligence.assess(self.candidate(confidence=0.4))
        self.assertEqual(assessment.status, "low_confidence")

    def test_decisions_require_reviewer_and_valid_action(self):
        assessment = self.intelligence.assess(self.candidate())
        decision = self.intelligence.decide(
            assessment, action="approve", reviewer="account-owner"
        )
        self.assertEqual(decision.action, "approve")
        with self.assertRaises(ValueError):
            self.intelligence.decide(
                assessment, action="maybe", reviewer="account-owner"
            )
        with self.assertRaises(ValueError):
            self.intelligence.decide(
                assessment, action="approve", reviewer=" "
            )

    def test_non_ready_candidate_requires_explicit_override_and_reason(self):
        assessment = self.intelligence.assess(self.candidate(confidence=0.2))
        with self.assertRaises(ValueError):
            self.intelligence.decide(
                assessment, action="approve", reviewer="owner"
            )
        with self.assertRaises(ValueError):
            self.intelligence.decide(
                assessment,
                action="approve",
                reviewer="owner",
                override_review=True,
            )
        decision = self.intelligence.decide(
            assessment,
            action="approve",
            reviewer="owner",
            reason="Manually verified against source.",
            override_review=True,
        )
        self.assertTrue(decision.override_review)

    def test_duplicate_candidate_cannot_be_approved(self):
        existing = self.memory.remember(
            "The project uses Python.", kind="semantic"
        )
        assessment = self.intelligence.assess(
            self.candidate(), existing=(existing,)
        )
        with self.assertRaises(ValueError):
            self.intelligence.decide(
                assessment,
                action="approve",
                reviewer="owner",
                reason="Still duplicate",
                override_review=True,
            )

    def test_rejected_or_deferred_candidates_cannot_be_committed(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate)
        for action in ("reject", "defer"):
            decision = self.intelligence.decide(
                assessment, action=action, reviewer="owner"
            )
            with self.assertRaises(ValueError):
                self.intelligence.commit(candidate, decision, self.memory)
        self.assertEqual(self.memory.list(), ())

    def test_approved_candidate_commits_with_provenance_and_decision_metadata(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate)
        decision = self.intelligence.decide(
            assessment,
            action="approve",
            reviewer="owner",
            reason="Confirmed.",
        )
        saved = self.intelligence.commit(candidate, decision, self.memory)
        self.assertEqual(saved.content, candidate.content)
        self.assertEqual(saved.kind, "semantic")
        self.assertEqual(saved.source, "conversation:turn-12")
        self.assertEqual(saved.metadata["candidate_id"], candidate.candidate_id)
        self.assertEqual(saved.metadata["approved_by"], "owner")
        self.assertEqual(saved.metadata["confidence"], 0.9)
        self.assertEqual(len(self.memory.list()), 1)


    def test_conflict_requires_explicit_override_and_reason_to_approve(self):
        existing = self.memory.remember(
            "The project uses Java.",
            kind="semantic",
            metadata={"fact_key": "project.language"},
        )
        assessment = self.intelligence.assess(
            self.candidate(), existing=(existing,)
        )
        with self.assertRaises(ValueError):
            self.intelligence.decide(
                assessment, action="approve", reviewer="owner"
            )
        decision = self.intelligence.decide(
            assessment,
            action="approve",
            reviewer="owner",
            reason="Verified that the project migrated to Python.",
            override_review=True,
        )
        saved = self.intelligence.commit(
            self.candidate(), decision, self.memory
        )
        self.assertEqual(saved.content, "The project uses Python.")

    def test_decision_cannot_be_reused_for_another_candidate(self):
        candidate = self.candidate()
        other = self.candidate(candidate_id="candidate-2")
        decision = self.intelligence.decide(
            self.intelligence.assess(candidate),
            action="approve",
            reviewer="owner",
        )
        with self.assertRaises(ValueError):
            self.intelligence.commit(other, decision, self.memory)

    def test_personal_sensitive_and_secret_memory_policy(self):
        for sensitivity, kwargs in (
            ("personal", {}),
            ("sensitive", {}),
            ("secret", {"allow_sensitive": True}),
        ):
            candidate = self.candidate(
                candidate_id="candidate-" + sensitivity,
                sensitivity=sensitivity,
            )
            decision = self.intelligence.decide(
                self.intelligence.assess(candidate),
                action="approve",
                reviewer="owner",
            )
            with self.assertRaises(ValueError):
                self.intelligence.commit(candidate, decision, self.memory, **kwargs)

        personal = self.candidate(
            candidate_id="candidate-personal-allowed",
            sensitivity="personal",
        )
        decision = self.intelligence.decide(
            self.intelligence.assess(personal),
            action="approve",
            reviewer="owner",
        )
        saved = self.intelligence.commit(
            personal, decision, self.memory, allow_personal=True
        )
        self.assertEqual(saved.metadata["sensitivity"], "personal")

    def test_assessment_and_decision_do_not_write_to_memory(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate)
        self.intelligence.decide(
            assessment, action="approve", reviewer="owner"
        )
        self.assertEqual(self.memory.list(), ())


    def test_commit_rejects_memory_changed_after_assessment(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate, existing=self.memory.list())
        decision = self.intelligence.decide(
            assessment, action="approve", reviewer="owner"
        )
        self.memory.remember(
            "A new fact arrived after review.",
            kind="semantic",
            memory_id="concurrent-memory",
        )

        with self.assertRaisesRegex(ValueError, "memory changed after assessment"):
            self.intelligence.commit(candidate, decision, self.memory)
        self.assertEqual(len(self.memory.list()), 1)

    def test_decision_is_bound_to_candidate_contents_not_only_id(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate)
        decision = self.intelligence.decide(
            assessment, action="approve", reviewer="owner"
        )
        altered = self.candidate(content="A different statement with the same ID.")
        with self.assertRaisesRegex(ValueError, "reviewed candidate contents"):
            self.intelligence.commit(altered, decision, self.memory)
        self.assertEqual(self.memory.list(), ())

    def test_atomic_snapshot_write_succeeds_when_reviewed_state_is_unchanged(self):
        candidate = self.candidate()
        assessment = self.intelligence.assess(candidate, existing=self.memory.list())
        decision = self.intelligence.decide(
            assessment, action="approve", reviewer="owner"
        )
        saved = self.intelligence.commit(candidate, decision, self.memory)
        self.assertEqual(saved.content, candidate.content)
        self.assertEqual(len(self.memory.list()), 1)


if __name__ == "__main__":
    unittest.main()
