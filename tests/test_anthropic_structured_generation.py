import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from idiot.ai import (
    AIService,
    AnthropicProvider,
    StructuredGenerationRequest,
)
from idiot.exceptions import (
    ProviderInvalidRequestError,
    ProviderMalformedResponseError,
    ProviderRequestError,
    StructuredOutputValidationError,
)


SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
    "additionalProperties": False,
}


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


def message(content='{"answer": 42}', **kwargs):
    content_blocks = (
        [{"type": "text", "text": content}]
        if isinstance(content, str)
        else content
    )
    result = {
        "type": "message",
        "role": "assistant",
        "content": content_blocks,
        "model": "claude-test-model",
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 20, "output_tokens": 8},
    }
    result.update(kwargs)
    return result


class AnthropicStructuredGenerationTests(unittest.TestCase):
    def test_json_schema_request_and_response_mapping(self):
        provider = AnthropicProvider(
            "claude-test-model",
            api_key="test-secret",
            base_url="https://anthropic.example",
        )
        request = StructuredGenerationRequest(
            prompt="Calculate the answer",
            system_prompt="Be concise",
            schema=SCHEMA,
            temperature=0.2,
            max_tokens=80,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message()),
        ) as open_url:
            response = provider.generate_structured(request)

        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(sent.full_url, "https://anthropic.example/v1/messages")
        self.assertEqual(sent.get_header("X-api-key"), "test-secret")
        self.assertEqual(payload["max_tokens"], 80)
        self.assertEqual(payload["system"], "Be concise")
        self.assertEqual(
            payload["output_config"],
            {"format": {"type": "json_schema", "schema": SCHEMA}},
        )
        self.assertNotIn("temperature", payload)
        self.assertEqual(payload["messages"], [
            {"role": "user", "content": "Calculate the answer"}
        ])
        self.assertEqual(response.value["answer"], 42)
        self.assertEqual(response.provider, "anthropic")
        self.assertEqual(response.model, "claude-test-model")
        self.assertEqual(response.usage["output_tokens"], 8)

    def test_ai_service_validates_provider_result_against_original_schema(self):
        service = AIService()
        service.register_provider(
            AnthropicProvider("claude-test-model"),
            default=True,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message('{"answer": 42}')),
        ):
            response = service.generate_structured(
                "Return an integer answer",
                schema=SCHEMA,
            )
        self.assertEqual(response.value["answer"], 42)

    def test_ai_service_rejects_value_that_does_not_match_original_schema(self):
        service = AIService()
        service.register_provider(
            AnthropicProvider("claude-test-model"),
            default=True,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message('{"answer": "forty-two"}')),
        ):
            with self.assertRaises(StructuredOutputValidationError):
                service.generate_structured(
                    "Return an integer answer",
                    schema=SCHEMA,
                )

    def test_default_token_budget_is_used_when_request_omits_max_tokens(self):
        provider = AnthropicProvider(
            "claude-test-model",
            default_max_tokens=1536,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message()),
        ) as open_url:
            provider.generate_structured(
                StructuredGenerationRequest(prompt="Return JSON", schema=SCHEMA)
            )
        payload = json.loads(open_url.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(payload["max_tokens"], 1536)

    def test_non_text_blocks_are_ignored_and_text_blocks_are_joined(self):
        provider = AnthropicProvider("claude-test-model")
        payload = message(content=[
            {"type": "text", "text": '{"answer": '},
            {"type": "thinking", "thinking": "not JSON output"},
            {"type": "text", "text": '42}'},
        ])
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(payload),
        ):
            response = provider.generate_structured(
                StructuredGenerationRequest(prompt="Return JSON", schema=SCHEMA)
            )
        self.assertEqual(response.value["answer"], 42)

    def test_invalid_json_and_ambiguous_json_are_rejected(self):
        provider = AnthropicProvider("claude-test-model")
        invalid = (
            "not-json",
            '{"answer": 42} trailing commentary',
            '```json\n{"answer": 42}\n```',
            '{"answer": NaN}',
            '{"answer": 1, "answer": 2}',
        )
        for content in invalid:
            with self.subTest(content=content):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(message(content)),
                ):
                    with self.assertRaisesRegex(
                        ProviderMalformedResponseError,
                        "invalid structured JSON",
                    ):
                        provider.generate_structured(
                            StructuredGenerationRequest(prompt="Return JSON", schema=SCHEMA)
                        )

    def test_refusal_and_incomplete_responses_fail_closed(self):
        provider = AnthropicProvider("claude-test-model")
        payloads = (
            message(stop_reason="refusal"),
            message(stop_reason="max_tokens"),
            message(stop_reason="pause_turn"),
            message(stop_reason="model_context_window_exceeded"),
            message(content=[]),
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_structured(
                            StructuredGenerationRequest(prompt="Return JSON", schema=SCHEMA)
                        )

    def test_malformed_response_and_usage_are_rejected(self):
        provider = AnthropicProvider("claude-test-model")
        payloads = (
            [],
            {"type": "message", "role": "assistant"},
            message(model=42),
            message(usage=[]),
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
                        provider.generate_structured(
                            StructuredGenerationRequest(prompt="Return JSON", schema=SCHEMA)
                        )

    def test_provider_rejects_invalid_request_type(self):
        with self.assertRaises(TypeError):
            AnthropicProvider("claude-test-model").generate_structured("not a request")

    def test_unsupported_provider_schema_is_a_typed_invalid_request(self):
        provider = AnthropicProvider("claude-test-model")
        error = HTTPError(
            "https://example.test",
            400,
            "schema contains unsupported keyword",
            hdrs=None,
            fp=None,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            side_effect=error,
        ):
            with self.assertRaises(ProviderInvalidRequestError):
                provider.generate_structured(
                    StructuredGenerationRequest(
                        prompt="Return JSON",
                        schema={
                            "type": "object",
                            "properties": {"answer": {"type": "integer", "minimum": 1}},
                            "required": ["answer"],
                            "additionalProperties": False,
                        },
                    )
                )


if __name__ == "__main__":
    unittest.main()
