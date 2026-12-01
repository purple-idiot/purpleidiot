import json
import unittest
from unittest.mock import patch

from idiot.ai import EmbeddingRequest, OpenAICompatibleEmbeddingProvider
from idiot.exceptions import ProviderRequestError


class FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def response_payload(data=None, **overrides):
    payload = {
        "object": "list",
        "data": data if data is not None else [
            {"object": "embedding", "index": 0, "embedding": [0.1, 0.2]},
            {"object": "embedding", "index": 1, "embedding": [0.3, 0.4]},
        ],
        "model": "test-embedding-model",
        "usage": {"prompt_tokens": 5, "total_tokens": 5},
    }
    payload.update(overrides)
    return payload


class OpenAICompatibleEmbeddingProviderTests(unittest.TestCase):
    def setUp(self):
        self.provider = OpenAICompatibleEmbeddingProvider(
            "configured-model",
            api_key="test-key",
            base_url="https://example.test/v1/",
            timeout=3,
        )

    def _mock_response(self, payload):
        return patch(
            "idiot.ai.providers.openai_embeddings.urlopen",
            return_value=FakeHTTPResponse(json.dumps(payload).encode("utf-8")),
        )

    def test_posts_batch_and_returns_ordered_embedding_response(self):
        payload = response_payload(data=[
            {"index": 1, "embedding": [0.3, 0.4]},
            {"index": 0, "embedding": [0.1, 0.2]},
        ])
        with self._mock_response(payload) as mocked:
            response = self.provider.embed(EmbeddingRequest(
                texts=["first", "second"], dimensions=2
            ))

        self.assertEqual(response.vectors, ((0.1, 0.2), (0.3, 0.4)))
        self.assertEqual(response.provider, self.provider.name)
        self.assertEqual(response.model, "test-embedding-model")
        self.assertEqual(response.usage["total_tokens"], 5)
        request = mocked.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.test/v1/embeddings")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        sent = json.loads(request.data.decode("utf-8"))
        self.assertEqual(sent["model"], "configured-model")
        self.assertEqual(sent["input"], ["first", "second"])
        self.assertEqual(sent["dimensions"], 2)

    def test_request_model_overrides_configured_model(self):
        with self._mock_response(response_payload(data=[
            {"index": 0, "embedding": [0.1, 0.2]},
        ])) as mocked:
            self.provider.embed(EmbeddingRequest(texts=["one"], model="override"))
        sent = json.loads(mocked.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(sent["model"], "override")

    def test_omits_authorization_without_api_key(self):
        provider = OpenAICompatibleEmbeddingProvider(
            "model", api_key="", base_url="http://localhost:8000/v1"
        )
        payload = response_payload(data=[{"index": 0, "embedding": [0.1]}])
        with self._mock_response(payload) as mocked:
            provider.embed(EmbeddingRequest(texts=["one"]))
        self.assertIsNone(mocked.call_args.args[0].get_header("Authorization"))

    def test_requires_embedding_request(self):
        with self.assertRaises(TypeError):
            self.provider.embed(["text"])

    def test_rejects_invalid_configuration(self):
        for kwargs in (
            {"model": ""},
            {"name": " "},
            {"base_url": "file:///tmp/model"},
            {"base_url": "https://user:pass@example.test/v1"},
            {"base_url": "https://example.test/v1?token=x"},
            {"timeout": True},
            {"timeout": float("inf")},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    OpenAICompatibleEmbeddingProvider("model", **kwargs)

    def test_rejects_non_object_and_malformed_json(self):
        for raw in (b"[]", b"{"):
            with self.subTest(raw=raw):
                with patch(
                    "idiot.ai.providers.openai_embeddings.urlopen",
                    return_value=FakeHTTPResponse(raw),
                ):
                    with self.assertRaises(ProviderRequestError):
                        self.provider.embed(EmbeddingRequest(texts=["one"]))

    def test_rejects_wrong_count_duplicate_or_missing_indexes(self):
        cases = (
            response_payload(data=[]),
            response_payload(data=[
                {"index": 0, "embedding": [0.1]},
            ]),
            response_payload(data=[
                {"index": 0, "embedding": [0.1]},
                {"index": 0, "embedding": [0.2]},
            ]),
        )
        for payload in cases:
            with self.subTest(payload=payload):
                with self._mock_response(payload):
                    with self.assertRaises(ProviderRequestError):
                        self.provider.embed(EmbeddingRequest(texts=["one", "two"]))

    def test_rejects_invalid_vectors_and_usage(self):
        cases = (
            response_payload(data=[{"index": 0, "embedding": "not-a-vector"}]),
            response_payload(data=[{"index": 0, "embedding": [float("nan")]}]),
            response_payload(data=[{"index": 0, "embedding": [True]}]),
            response_payload(data=[{"index": 0, "embedding": [0.1]}], usage=[]),
            response_payload(data=[{"index": 0, "embedding": [0.1]}], model=4),
        )
        for payload in cases:
            with self.subTest(payload=payload):
                with self._mock_response(payload):
                    with self.assertRaises(ProviderRequestError):
                        self.provider.embed(EmbeddingRequest(texts=["one"]))

    def test_normalizes_http_and_connection_errors(self):
        from urllib.error import URLError

        with patch(
            "idiot.ai.providers.openai_embeddings.urlopen",
            side_effect=URLError("secret internal detail"),
        ):
            with self.assertRaisesRegex(ProviderRequestError, "connection failed"):
                self.provider.embed(EmbeddingRequest(texts=["one"]))


if __name__ == "__main__":
    unittest.main()
