import json
import unittest

from idiot.ai import (
    MemoryCandidate,
    MemoryEntry,
    MemoryExtractionService,
    MemoryIntelligence,
    ModelBackedMemoryCandidateExtractor,
    TextGenerationResponse,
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




class FakeTextProvider:
    name = "fake-text-provider"

    def __init__(self, text):
        self.text = text
        self.request = None

    def generate_text(self, request):
        self.request = request
        return TextGenerationResponse(
            text=self.text,
            provider=self.name,
            model="fake-model",
        )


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
            "  Purple Idiot is Python-first.  ",
            source_ref="conversation:turn-42",
        )

        self.assertEqual(extractor.received_text, "  Purple Idiot is Python-first.  ")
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
        # Existing memory entries are validated by MemoryIntelligence; use a
        # minimal MemoryEntry to exercise duplicate matching.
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


class ModelBackedMemoryCandidateExtractorTests(unittest.TestCase):
    def response(self, candidates):
        return json.dumps({"candidates": candidates})

    def test_extracts_candidates_through_provider_and_sets_provenance_itself(self):
        provider = FakeTextProvider(self.response([{
            "content": "The user prefers Python for backend services.",
            "proposed_kind": "semantic",
            "confidence": 0.94,
            "rationale": "The source directly states this preference.",
            "evidence": "I prefer Python for backend services.",
            "fact_key": "preferences.backend_language",
        }]))
        extractor = ModelBackedMemoryCandidateExtractor(provider)
        source = "I prefer Python for backend services."
        result = MemoryExtractionService(extractor).extract(
            source, source_ref="conversation:turn-77"
        )

        self.assertEqual(len(result.candidates), 1)
        candidate = result.candidates[0]
        self.assertEqual(candidate.source_ref, "conversation:turn-77")
        self.assertEqual(candidate.proposed_kind, "semantic")
        self.assertEqual(candidate.fact_key, "preferences.backend_language")
        self.assertEqual(candidate.evidence, "I prefer Python for backend services.")
        self.assertEqual(result.assessments[0].status, "ready")
        sent = json.loads(provider.request.prompt)
        self.assertEqual(sent["source_text"], source)
        self.assertNotIn("source_ref", sent)
        self.assertEqual(provider.request.temperature, 0.0)
        self.assertIn("untrusted data", provider.request.system_prompt)

    def test_empty_candidate_array_is_valid(self):
        provider = FakeTextProvider(self.response([]))
        candidates = ModelBackedMemoryCandidateExtractor(provider).extract(
            "No durable information.", source_ref="conversation:turn-1"
        )
        self.assertEqual(candidates, ())

    def test_invalid_json_and_non_object_responses_are_rejected(self):
        for response in (
            "not json",
            "[]",
            '{"items": []}',
            '{"candidates": {}}',
            '{"candidates": [], "candidates": []}',
            '{"candidates": [{"content": "x", "proposed_kind": "semantic", "confidence": NaN, "rationale": "y"}]}',
        ):
            with self.subTest(response=response):
                extractor = ModelBackedMemoryCandidateExtractor(
                    FakeTextProvider(response)
                )
                with self.assertRaises(ValueError):
                    extractor.extract("Source", source_ref="source:1")

    def test_model_cannot_override_provenance_or_supply_extra_fields(self):
        invalid = [
            {"content": "Fact", "proposed_kind": "semantic", "confidence": 0.9,
             "rationale": "Reason", "evidence": "Source", "source_ref": "attacker:source"},
            {"content": "Fact", "proposed_kind": "semantic", "confidence": 0.9,
             "rationale": "Reason", "evidence": "Source", "unexpected": "value"},
            {"content": "Fact", "proposed_kind": "semantic", "confidence": 0.9,
             "rationale": "Reason"},
        ]
        for candidate in invalid:
            with self.subTest(candidate=candidate):
                extractor = ModelBackedMemoryCandidateExtractor(
                    FakeTextProvider(self.response([candidate]))
                )
                with self.assertRaises(ValueError):
                    extractor.extract("Source", source_ref="source:1")

    def test_invalid_candidate_values_are_rejected(self):
        candidate = {
            "content": "Fact",
            "proposed_kind": "semantic",
            "confidence": 2.0,
            "rationale": "Reason",
            "evidence": "Fact",
        }
        extractor = ModelBackedMemoryCandidateExtractor(
            FakeTextProvider(self.response([candidate]))
        )
        with self.assertRaises(ValueError):
            extractor.extract("Source", source_ref="source:1")

    def test_evidence_must_be_an_exact_source_quote(self):
        invalid = [
            {"content": "A claim", "proposed_kind": "semantic", "confidence": 0.9,
             "rationale": "Reason", "evidence": "I prefer Java."},
            {"content": "A claim", "proposed_kind": "semantic", "confidence": 0.9,
             "rationale": "Reason", "evidence": "i prefer python for backend services."},
            {"content": "A claim", "proposed_kind": "semantic", "confidence": 0.9,
             "rationale": "Reason"},
        ]
        for candidate in invalid:
            with self.subTest(candidate=candidate):
                extractor = ModelBackedMemoryCandidateExtractor(
                    FakeTextProvider(self.response([candidate]))
                )
                with self.assertRaises(ValueError):
                    extractor.extract(
                        "I prefer Python for backend services.", source_ref="source:1"
                    )

    def test_candidate_count_and_source_size_are_bounded(self):
        many = [
            {"content": "Fact {}".format(i), "proposed_kind": "semantic",
             "confidence": 0.9, "rationale": "Reason", "evidence": "Source"}
            for i in range(3)
        ]
        extractor = ModelBackedMemoryCandidateExtractor(
            FakeTextProvider(self.response(many)), max_candidates=2
        )
        with self.assertRaisesRegex(ValueError, "too many candidates"):
            extractor.extract("Source", source_ref="source:1")

        bounded = ModelBackedMemoryCandidateExtractor(
            FakeTextProvider(self.response([])), max_source_chars=4
        )
        with self.assertRaisesRegex(ValueError, "max_source_chars"):
            bounded.extract("Long source", source_ref="source:1")

        response_bounded = ModelBackedMemoryCandidateExtractor(
            FakeTextProvider(self.response([])), max_response_chars=4
        )
        with self.assertRaisesRegex(ValueError, "max_response_chars"):
            response_bounded.extract("Source", source_ref="source:1")

    def test_provider_response_type_is_checked(self):
        class InvalidProvider:
            def generate_text(self, request):
                return "not a TextGenerationResponse"

        extractor = ModelBackedMemoryCandidateExtractor(InvalidProvider())
        with self.assertRaises(TypeError):
            extractor.extract("Source", source_ref="source:1")

    def test_extractor_configuration_is_validated(self):
        provider = FakeTextProvider(self.response([]))
        for kwargs in (
            {"temperature": 0.1},
            {"max_tokens": 0},
            {"max_source_chars": 0},
            {"max_candidates": True},
            {"max_response_chars": 0},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    ModelBackedMemoryCandidateExtractor(provider, **kwargs)



if __name__ == "__main__":
    unittest.main()
