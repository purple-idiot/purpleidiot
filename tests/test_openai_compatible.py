import json
import socket
import unittest
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from idiot.ai import OpenAICompatibleProvider, TextGenerationRequest
from idiot.exceptions import ProviderMalformedResponseError, ProviderRateLimitError, ProviderRequestError


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


class OpenAICompatibleProviderTests(unittest.TestCase):
    def test_request_and_response_mapping(self):
        response_payload = {
            "model": "test-model",
            "choices": [{"message": {"content": "Generated result"}}],
            "usage": {"total_tokens": 12},
        }
        provider = OpenAICompatibleProvider(
            "test-model",
            api_key="test-secret",
            base_url="https://models.example/v1",
        )
        request = TextGenerationRequest(
            prompt="Create a short concept",
            system_prompt="Be concise",
            temperature=0.2,
            max_tokens=64,
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(response_payload),
        ) as open_url:
            result = provider.generate_text(request)
        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(sent.full_url, "https://models.example/v1/chat/completions")
        self.assertEqual(sent.headers["Authorization"], "Bearer test-secret")
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertEqual(payload["max_tokens"], 64)
        self.assertEqual(result.text, "Generated result")
        self.assertEqual(result.usage["total_tokens"], 12)

    def test_local_endpoint_can_omit_api_key(self):
        provider = OpenAICompatibleProvider(
            "local-model",
            base_url="http://127.0.0.1:1234/v1",
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse({
                "choices": [{"message": {"content": "Local result"}}]
            }),
        ) as open_url:
            result = provider.generate_text(TextGenerationRequest("Hello"))
        sent = open_url.call_args.args[0]
        self.assertNotIn("Authorization", sent.headers)
        self.assertEqual(result.text, "Local result")

    def test_multimodal_text_content_is_joined(self):
        provider = OpenAICompatibleProvider("test-model")
        payload = {
            "choices": [{
                "message": {
                    "content": [
                        {"type": "text", "text": "Hello "},
                        {"type": "image", "image_url": "ignored"},
                        {"type": "text", "text": "world"},
                    ]
                }
            }]
        }
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(payload),
        ):
            result = provider.generate_text(TextGenerationRequest("Hello"))
        self.assertEqual(result.text, "Hello world")

    def test_http_errors_are_normalized_without_exposing_body(self):
        provider = OpenAICompatibleProvider("test-model")
        error = HTTPError(
            "https://example.test",
            429,
            "rate limited",
            hdrs=None,
            fp=None,
        )
        with patch("idiot.ai.providers.openai_compatible.urlopen", side_effect=error):
            with self.assertRaisesRegex(ProviderRateLimitError, "HTTP 429"):
                provider.generate_text(TextGenerationRequest("Hello"))

    def test_connection_and_timeout_errors_are_normalized(self):
        provider = OpenAICompatibleProvider("test-model")
        cases = (
            (URLError("offline"), "connection failed"),
            (socket.timeout("timed out"), "request timed out"),
            (OSError("socket failed"), "connection failed"),
        )
        for error, message in cases:
            with self.subTest(error=error):
                with patch("idiot.ai.providers.openai_compatible.urlopen", side_effect=error):
                    with self.assertRaisesRegex(ProviderRequestError, message):
                        provider.generate_text(TextGenerationRequest("Hello"))

    def test_invalid_json_and_non_object_payloads_are_rejected(self):
        provider = OpenAICompatibleProvider("test-model")
        for payload in (b"not-json", b"[]", b"null"):
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_text(TextGenerationRequest("Hello"))

    def test_malformed_completion_and_metadata_are_rejected(self):
        provider = OpenAICompatibleProvider("test-model")
        payloads = (
            {"choices": []},
            {"choices": [{"message": {"content": [{"type": "text", "text": 4}]}}]},
            {"choices": [{"message": {"content": "ok"}}], "usage": []},
            {"choices": [{"message": {"content": "ok"}}], "model": 42},
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderRequestError):
                        provider.generate_text(TextGenerationRequest("Hello"))

    def test_provider_configuration_is_validated(self):
        invalid = (
            {"model": ""},
            {"model": "m", "base_url": "file:///tmp/model"},
            {"model": "m", "base_url": "https://user:pass@example.test/v1"},
            {"model": "m", "base_url": "https://example.test/v1?key=x"},
            {"model": "m", "timeout": 0},
            {"model": "m", "timeout": True},
            {"model": "m", "timeout": float("inf")},
            {"model": "m", "api_key_env": ""},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    OpenAICompatibleProvider(**kwargs)

    def test_request_type_is_checked(self):
        provider = OpenAICompatibleProvider("test-model")
        with self.assertRaises(TypeError):
            provider.generate_text("not a request")


if __name__ == "__main__":
    unittest.main()
