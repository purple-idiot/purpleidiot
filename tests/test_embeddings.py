import unittest

from idiot.ai import (
    AIService,
    EmbeddingRequest,
    EmbeddingResponse,
    EmbeddingService,
)
from idiot.exceptions import ProviderNotConfiguredError


class FakeEmbeddingProvider:
    name = "fake-embeddings"

    def __init__(self, vectors=None):
        self.vectors = vectors
        self.last_request = None

    def embed(self, request):
        self.last_request = request
        vectors = self.vectors
        if vectors is None:
            vectors = [[0.1, 0.2, 0.3] for _ in request.texts]
        return EmbeddingResponse(
            vectors=vectors,
            provider=self.name,
            model=request.model or "fake-model",
        )


class EmbeddingContractTests(unittest.TestCase):
    def test_request_normalizes_texts_to_immutable_tuple(self):
        request = EmbeddingRequest(texts=["first", "second"])
        self.assertEqual(request.texts, ("first", "second"))

    def test_request_rejects_string_instead_of_sequence(self):
        with self.assertRaises(TypeError):
            EmbeddingRequest(texts="not a batch")

    def test_request_rejects_empty_batch_and_empty_text(self):
        with self.assertRaises(ValueError):
            EmbeddingRequest(texts=[])
        with self.assertRaises(ValueError):
            EmbeddingRequest(texts=["valid", "  "])

    def test_request_validates_dimensions_and_metadata(self):
        with self.assertRaises(ValueError):
            EmbeddingRequest(texts=["text"], dimensions=0)
        with self.assertRaises(ValueError):
            EmbeddingRequest(texts=["text"], dimensions=True)
        with self.assertRaises(TypeError):
            EmbeddingRequest(texts=["text"], metadata=[])

    def test_request_metadata_is_immutable(self):
        metadata = {"purpose": "search"}
        request = EmbeddingRequest(texts=["text"], metadata=metadata)
        metadata["purpose"] = "changed"
        self.assertEqual(request.metadata["purpose"], "search")
        with self.assertRaises(TypeError):
            request.metadata["purpose"] = "changed"

    def test_response_normalizes_vectors_and_exposes_dimensions(self):
        response = EmbeddingResponse(
            vectors=[[1, 2.5], [3, 4]],
            provider="fake",
        )
        self.assertEqual(response.vectors, ((1.0, 2.5), (3.0, 4.0)))
        self.assertEqual(response.dimensions, 2)

    def test_response_rejects_empty_or_ragged_vectors(self):
        with self.assertRaises(ValueError):
            EmbeddingResponse(vectors=[], provider="fake")
        with self.assertRaises(ValueError):
            EmbeddingResponse(vectors=[[1, 2], [3]], provider="fake")
        with self.assertRaises(ValueError):
            EmbeddingResponse(vectors=[[]], provider="fake")

    def test_response_rejects_non_finite_and_boolean_values(self):
        for value in (float("nan"), float("inf"), True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    EmbeddingResponse(vectors=[[value]], provider="fake")

    def test_response_requires_provider_name(self):
        with self.assertRaises(ValueError):
            EmbeddingResponse(vectors=[[0.1]], provider=" ")

    def test_response_usage_is_immutable(self):
        response = EmbeddingResponse(
            vectors=[[0.1]],
            provider="fake",
            usage={"total_tokens": 2},
        )
        with self.assertRaises(TypeError):
            response.usage["total_tokens"] = 3


class EmbeddingServiceTests(unittest.TestCase):
    def test_embedding_requires_registered_provider(self):
        with self.assertRaises(ProviderNotConfiguredError):
            EmbeddingService().embed(["text"])

    def test_register_and_generate_embeddings(self):
        service = EmbeddingService()
        provider = FakeEmbeddingProvider()
        service.register_provider(provider)
        response = service.embed(["one", "two"], model="custom", dimensions=3)

        self.assertEqual(service.provider_names, ("fake-embeddings",))
        self.assertEqual(service.default_provider, "fake-embeddings")
        self.assertEqual(len(response.vectors), 2)
        self.assertEqual(response.dimensions, 3)
        self.assertEqual(provider.last_request.model, "custom")

    def test_provider_can_be_selected(self):
        service = EmbeddingService()
        service.register_provider(FakeEmbeddingProvider())
        self.assertIs(service.use_provider("fake-embeddings"), service)

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ProviderNotConfiguredError):
            EmbeddingService().use_provider("missing")

    def test_provider_result_count_must_match_input_count(self):
        service = EmbeddingService()
        service.register_provider(FakeEmbeddingProvider(vectors=[[0.1, 0.2]]))
        with self.assertRaisesRegex(ValueError, "vectors for 2 input texts"):
            service.embed(["one", "two"])

    def test_provider_result_dimensions_must_match_request(self):
        service = EmbeddingService()
        service.register_provider(FakeEmbeddingProvider())
        with self.assertRaisesRegex(ValueError, "3 dimensions; 4 were requested"):
            service.embed(["one"], dimensions=4)

    def test_provider_must_return_embedding_response(self):
        class InvalidProvider:
            name = "invalid"

            def embed(self, request):
                return [[0.1, 0.2]]

        service = EmbeddingService()
        service.register_provider(InvalidProvider())
        with self.assertRaises(TypeError):
            service.embed(["one"])

    def test_ai_service_exposes_independent_embedding_service(self):
        service = AIService()
        provider = FakeEmbeddingProvider()
        service.embeddings.register_provider(provider)
        response = service.embeddings.embed(["text"])
        self.assertEqual(response.provider, provider.name)


if __name__ == "__main__":
    unittest.main()
