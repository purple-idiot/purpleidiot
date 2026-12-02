import json
import os
import tempfile
import unittest

from idiot.ai import (
    MemoryCandidate,
    MemoryExtractionResult,
    MemoryExtractionService,
    MemoryReviewItem,
    MemoryReviewService,
    MemoryService,
    SQLiteMemoryStore,
)


class Extractor:
    def __init__(self, candidates):
        self.candidates = candidates

    def extract(self, text, *, source_ref):
        return self.candidates


class MemoryReviewServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteMemoryStore(
            os.path.join(self.directory.name, "memory.sqlite3")
        )
        self.memory = MemoryService(
            self.store, owner_id="owner-a", namespace="workspace-a"
        )
        self.candidate = MemoryCandidate(
            content="The project uses Python.",
            proposed_kind="semantic",
            source_ref="conversation:turn-10",
            confidence=0.95,
            rationale="The source explicitly states this.",
            candidate_id="candidate-10",
            fact_key="project.language",
            evidence="We use Python for this project.",
            metadata={"labels": ["project"], "source": {"kind": "chat"}},
        )
        extraction = MemoryExtractionService(
            Extractor((self.candidate,))
        ).extract(
            "We use Python for this project.",
            source_ref="conversation:turn-10",
        )
        self.review = MemoryReviewService()
        self.items = self.review.prepare(extraction)

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_prepare_returns_immutable_review_items(self):
        self.assertEqual(len(self.items), 1)
        self.assertIsInstance(self.items[0], MemoryReviewItem)
        with self.assertRaises(AttributeError):
            self.items.append(self.items[0])

    def test_projection_is_json_serializable_and_includes_evidence(self):
        projection = self.items[0].to_dict()
        encoded = json.dumps(projection)
        self.assertIn("We use Python for this project.", encoded)
        self.assertEqual(
            projection["candidate"]["metadata"]["labels"], ["project"]
        )
        self.assertEqual(projection["assessment"]["status"], "ready")
        self.assertTrue(projection["actions"]["approve"])
        self.assertTrue(projection["actions"]["reject"])
        self.assertTrue(projection["actions"]["defer"])

    def test_prepare_rejects_mismatched_candidate_assessment(self):
        other = MemoryCandidate(
            content="Different fact.",
            proposed_kind="semantic",
            source_ref="conversation:turn-10",
            confidence=0.95,
            rationale="Different claim.",
            candidate_id="candidate-other",
        )
        with self.assertRaisesRegex(ValueError, "does not belong"):
            MemoryReviewItem(other, self.items[0].assessment)

    def test_decision_and_commit_use_existing_approval_guards(self):
        item = self.items[0]
        decision = self.review.decide(
            item,
            action="approve",
            reviewer="authenticated-user",
            reason="Verified against the source.",
        )
        saved = self.review.commit(item, decision, self.memory)
        self.assertEqual(saved.content, self.candidate.content)
        self.assertEqual(saved.metadata["evidence"], self.candidate.evidence)
        self.assertEqual(saved.metadata["approved_by"], "authenticated-user")

    def test_reject_and_defer_never_write_memory(self):
        item = self.items[0]
        for action in ("reject", "defer"):
            decision = self.review.decide(
                item, action=action, reviewer="authenticated-user"
            )
            with self.assertRaisesRegex(ValueError, "only approved"):
                self.review.commit(item, decision, self.memory)
        self.assertEqual(self.memory.list(), ())

    def test_stale_snapshot_is_rejected_at_commit(self):
        item = self.items[0]
        decision = self.review.decide(
            item, action="approve", reviewer="authenticated-user"
        )
        self.memory.remember("A concurrent update.", kind="semantic")
        with self.assertRaisesRegex(ValueError, "memory changed after assessment"):
            self.review.commit(item, decision, self.memory)
        self.assertEqual(len(self.memory.list()), 1)

    def test_non_ready_items_expose_override_requirement(self):
        low_confidence = MemoryCandidate(
            content="A tentative fact.",
            proposed_kind="semantic",
            source_ref="conversation:turn-11",
            confidence=0.2,
            rationale="Weakly supported.",
            candidate_id="candidate-low",
        )
        extraction = MemoryExtractionService(
            Extractor((low_confidence,))
        ).extract("A tentative fact.", source_ref="conversation:turn-11")
        item = self.review.prepare(extraction)[0]
        actions = item.to_dict()["actions"]
        self.assertTrue(actions["approve"])
        self.assertTrue(actions["approval_requires_override"])
        with self.assertRaises(ValueError):
            self.review.decide(
                item, action="approve", reviewer="authenticated-user"
            )
        decision = self.review.decide(
            item,
            action="approve",
            reviewer="authenticated-user",
            reason="Manually verified.",
            override_review=True,
        )
        self.assertEqual(decision.action, "approve")


if __name__ == "__main__":
    unittest.main()
