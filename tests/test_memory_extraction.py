import unittest

from idiot.ai import (
    MemoryCandidate,
    MemoryExtractionService,
    MemoryIntelligence,
)


class FakeExtractor:
    def __init__(self, candidates=()):
        self.candidates = candidates
        self.received_text = None
        self.received_source_ref = None

    def extract(self, text, *, source_ref):
        self.received_text = text
        self.received_source_ref = source_ref
        return self.candidates


class MemoryExtractionTests(unittest.TestCase):
    def candidate(self, **overrides):
        values = {
            "content": "Purple Idiot is Python-first.",
            "proposed_kind": "semantic",
            "source_ref": "conversation:turn-42",
            "confidence": 0.92,
            "rationale": "The source explicitly states the project direction.",
            "candidate_id": "candidate-42",
            "fact_key": "project.language_strategy",
        }
        values.update(overrides)
        return MemoryCandidate(**values)

    def test_extract_passes_text_and_source_to_adapter_and_assesses_output(self):
        candidate = self.candidate()
        extractor = FakeExtractor([candidate])
        service = MemoryExtractionService(
            extractor, intelligence=MemoryIntelligence(minimum_confidence=0.7)
        )

        result = service.extract(
            "Purple Idiot is Python-first.",
            source_ref="conversation:turn-42",
        )

        self.assertEqual(extractor.received_text, "Purple Idiot is Python-first.")
        self.assertEqual(extractor.received_source_ref, "conversation:turn-42")
        self.assertEqual(result.candidates, (candidate,))
        self.assertEqual(len(result.assessments), 1)
        self.assertEqual(result.assessments[0].status, "ready")

    def test_empty_extraction_is_valid(self):
        result = MemoryExtractionService(FakeExtractor()).extract(
            "Nothing durable here.", source_ref="conversation:turn-1"
        )
        self.assertEqual(result.candidates, ())
        self.assertEqual(result.assessments, ())

    def test_invalid_input_is_rejected_before_adapter_call(self):
        extractor = FakeExtractor()
        service = MemoryExtractionService(extractor)
        with self.assertRaises(ValueError):
            service.extract(" ", source_ref="conversation:turn-1")
        with self.assertRaises(ValueError):
            service.extract("Some text", source_ref=" ")
        self.assertIsNone(extractor.received_text)

    def test_extractor_must_return_a_sequence(self):
        for output in ("candidate", b"candidate", iter(()), None):
            service = MemoryExtractionService(FakeExtractor(output))
            with self.assertRaises(TypeError):
                service.extract("Some text", source_ref="conversation:turn-1")

    def test_non_candidate_output_is_rejected(self):
        service = MemoryExtractionService(FakeExtractor([{"content": "guess"}]))
        with self.assertRaises(TypeError):
            service.extract("Some text", source_ref="conversation:turn-1")

    def test_source_provenance_must_match_requested_source(self):
        candidate = self.candidate(source_ref="conversation:other")
        service = MemoryExtractionService(FakeExtractor([candidate]))
        with self.assertRaises(ValueError):
            service.extract("Some text", source_ref="conversation:turn-42")

    def test_duplicate_candidate_ids_are_rejected(self):
        first = self.candidate()
        second = self.candidate(content="A different fact.")
        service = MemoryExtractionService(FakeExtractor([first, second]))
        with self.assertRaises(ValueError):
            service.extract("Some text", source_ref="conversation:turn-42")

    def test_existing_memories_are_used_for_duplicate_assessment(self):
        candidate = self.candidate()
        existing = MemoryCandidate(
            content="placeholder",
            proposed_kind="semantic",
            source_ref="conversation:old",
            confidence=0.9,
            rationale="test",
        )
        # Existing memory entries are validated by MemoryIntelligence; use a
        # minimal MemoryEntry to exercise duplicate matching.
        from idiot.ai import MemoryEntry
        entry = MemoryEntry(
            id="existing-1",
            owner_id="owner",
            namespace="workspace",
            kind="semantic",
            content=candidate.content,
        )
        service = MemoryExtractionService(FakeExtractor([candidate]))
        result = service.extract(
            "Some text",
            source_ref="conversation:turn-42",
            existing=(entry,),
        )
        self.assertEqual(result.assessments[0].status, "duplicate")

    def test_extraction_never_persists_candidates(self):
        candidate = self.candidate()
        service = MemoryExtractionService(FakeExtractor([candidate]))
        result = service.extract(
            "Some text", source_ref="conversation:turn-42"
        )
        self.assertEqual(result.candidates[0].candidate_id, candidate.candidate_id)
        # The extraction service has no memory-store or commit dependency.
        self.assertFalse(hasattr(service, "commit"))


if __name__ == "__main__":
    unittest.main()
