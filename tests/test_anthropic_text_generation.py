import json
import os
import unittest
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from idiot.ai import AIService, AnthropicProvider, TextGenerationRequest
from idiot.exceptions import (
    ProviderAuthenticationError,
    ProviderMalformedResponseError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = (
            payload if isinstance(payload, bytes)
            else json.dumps(payload).encode("utf-8")
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


def message(text="Hello from Claude", **kwargs):
    result = {
        "type": "message",
        "role": "assistant",
        "content": [{"type": "text", "text": text}],
        "model": "claude-test-model",
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 12, "output_tokens": 7},
    }
    result.update(kwargs)
    return result


class AnthropicTextGenerationTests(unittest.TestCase):
    def test_request_headers_payload_and_response_mapping(self):
        provider = AnthropicProvider(
            "claude-test-model",
            api_key="test-secret",
            base_url="https://anthropic.example",
        )
        request = TextGenerationRequest(
            prompt="Say hello",
            system_prompt="Be concise",
            temperature=0.2,
            max_tokens=64,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message()),
        ) as open_url:
            response = provider.generate_text(request)

        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(sent.full_url, "https://anthropic.example/v1/messages")
        self.assertEqual(sent.get_header("X-api-key"), "test-secret")
        self.assertEqual(sent.get_header("Anthropic-version"), "2026-10-21")
        self.assertEqual(payload["model"], "claude-test-model")
        self.assertEqual(payload["max_tokens"], 64)
        self.assertEqual(payload["system"], "Be concise")
        self.assertEqual(payload["messages"], [
            {"role": "user", "content": "Say hello"}
        ])
        self.assertNotIn("temperature", payload)
        self.assertEqual(response.text, "Hello from Claude")
        self.assertEqual(response.provider, "anthropic")
        self.assertEqual(response.model, "claude-test-model")
        self.assertEqual(response.usage["input_tokens"], 12)

    def test_default_token_budget_and_custom_configuration(self):
        provider = AnthropicProvider(
            "claude-test-model",
            api_key="",
            api_version="2026-10-21",
            default_max_tokens=2048,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message()),
        ) as open_url:
            provider.generate_text(TextGenerationRequest(prompt="hello"))
        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(payload["max_tokens"], 2048)
        self.assertNotIn("X-api-key", sent.headers)

    def test_text_blocks_are_concatenated_and_non_text_is_ignored(self):
        provider = AnthropicProvider("claude-test-model")
        payload = message(content=[
            {"type": "text", "text": "First "},
            {"type": "thinking", "thinking": "not user-visible"},
            {"type": "text", "text": "second"},
        ])
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(payload),
        ):
            response = provider.generate_text(TextGenerationRequest(prompt="hello"))
        self.assertEqual(response.text, "First second")

    def test_ai_service_can_register_and_use_provider(self):
        service = AIService()
        service.register_provider(AnthropicProvider("claude-test-model"), default=True)
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message()),
        ):
            response = service.generate_text("hello")
        self.assertEqual(response.provider, "anthropic")

    def test_incomplete_refused_and_empty_responses_fail_closed(self):
        provider = AnthropicProvider("claude-test-model")
        payloads = (
            message(stop_reason="max_tokens"),
            message(stop_reason="refusal"),
            message(stop_reason="pause_turn"),
            message(stop_reason="model_context_window_exceeded"),
            message(content=[]),
            message(content=[{"type": "text", "text": "  "}]),
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_text(TextGenerationRequest(prompt="hello"))

    def test_malformed_response_shapes_are_rejected(self):
        provider = AnthropicProvider("claude-test-model")
        payloads = (
            [],
            {},
            {"type": "message", "role": "assistant"},
            message(model=42),
            message(usage=[]),
            message(content="not-a-list"),
            message(content=[{"type": "text", "text": 42}]),
            message(stop_reason="unknown"),
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_text(TextGenerationRequest(prompt="hello"))

    def test_invalid_json_encoding_constants_and_duplicate_keys_are_rejected(self):
        provider = AnthropicProvider("claude-test-model")
        invalid_payloads = (
            b"not-json",
            b'{"type":"message","type":"message"}',
            b'{"value":NaN}',
            b"\xff",
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_text(TextGenerationRequest(prompt="hello"))

    def test_http_errors_use_safe_typed_classification(self):
        provider = AnthropicProvider(
            "claude-test-model",
            api_key="never-print-this-secret",
        )
        cases = (
            (401, ProviderAuthenticationError),
            (429, ProviderRateLimitError),
            (500, ProviderUnavailableError),
            (408, ProviderTimeoutError),
        )
        for status, error_type in cases:
            error = HTTPError(
                "https://example.test",
                status,
                "secret response body",
                hdrs=None,
                fp=None,
            )
            with self.subTest(status=status):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    side_effect=error,
                ):
                    with self.assertRaises(error_type) as raised:
                        provider.generate_text(TextGenerationRequest(prompt="hello"))
                    self.assertNotIn("never-print-this-secret", str(raised.exception))
                    self.assertNotIn("secret response body", str(raised.exception))

    def test_transport_errors_are_normalized(self):
        provider = AnthropicProvider("claude-test-model")
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            side_effect=URLError("private transport details"),
        ):
            with self.assertRaises(ProviderRequestError) as raised:
                provider.generate_text(TextGenerationRequest(prompt="hello"))
        self.assertNotIn("private transport details", str(raised.exception))

    def test_configuration_and_request_types_are_validated(self):
        invalid = (
            {"model": ""},
            {"model": "model", "base_url": "ftp://example.test"},
            {"model": "model", "base_url": "https://user:pass@example.test"},
            {"model": "model", "base_url": "https://example.test?secret=value"},
            {"model": "model", "timeout": 0},
            {"model": "model", "api_version": ""},
            {"model": "model", "default_max_tokens": 0},
            {"model": "model", "default_max_tokens": True},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                model = kwargs.pop("model")
                with self.assertRaises((TypeError, ValueError)):
                    AnthropicProvider(model, **kwargs)
        with self.assertRaises(TypeError):
            AnthropicProvider("model").generate_text("not a request")


if __name__ == "__main__":
    unittest.main()
