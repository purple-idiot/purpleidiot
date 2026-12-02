import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from idiot.ai import (
    AIService,
    AnthropicProvider,
    ProviderRoute,
    ProviderRouter,
    RetryPolicy,
    StructuredGenerationResponse,
    TextGenerationResponse,
    ToolCallingMessage,
    ToolCallingResponse,
    ToolDefinition,
)
from idiot.exceptions import ProviderAuthenticationError, ProviderMalformedResponseError


SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
    "additionalProperties": False,
}
TOOL = ToolDefinition(
    "lookup",
    "Look up a record",
    {"type": "object", "properties": {}, "additionalProperties": False},
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


class FallbackProvider:
    name = "fallback"

    def __init__(self):
        self.calls = []

    def generate_text(self, request):
        self.calls.append("text")
        return TextGenerationResponse(
            text="fallback text",
            provider=self.name,
            model="fallback-model",
        )

    def generate_structured(self, request):
        self.calls.append("structured")
        return StructuredGenerationResponse(
            value={"answer": 42},
            provider=self.name,
            model="fallback-model",
        )

    def generate_with_tools(self, request):
        self.calls.append("tool_calling")
        return ToolCallingResponse(
            content="fallback tool response",
            provider=self.name,
            model="fallback-model",
        )


def make_service(fallback, events=None):
    retry = RetryPolicy(max_attempts=2, base_delay_seconds=0)
    routes = ProviderRouter((
        ProviderRoute("text", ("anthropic", "fallback"), fallback_enabled=True, retry_policy=retry),
        ProviderRoute("structured", ("anthropic", "fallback"), fallback_enabled=True, retry_policy=retry),
        ProviderRoute("tool_calling", ("anthropic", "fallback"), fallback_enabled=True, retry_policy=retry),
    ))
    service = AIService(
        provider_router=routes,
        retry_sleep=lambda delay: None,
        event_callback=events.append if events is not None else None,
    )
    service.register_provider(AnthropicProvider("claude-test-model", api_key=""))
    service.register_provider(fallback)
    return service


def http_error(status):
    return HTTPError(
        "https://example.test",
        status,
        "private provider response body",
        hdrs=None,
        fp=None,
    )


class AnthropicProviderReliabilityTests(unittest.TestCase):
    def test_rate_limit_fallback_works_for_all_three_operations(self):
        fallback = FallbackProvider()
        service = make_service(fallback)
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            side_effect=http_error(429),
        ):
            text_result = service.generate_text("hello")
            structured_result = service.generate_structured(
                "extract answer",
                schema=SCHEMA,
            )
            tool_result = service.generate_with_tools(
                (ToolCallingMessage(role="user", content="use lookup"),),
                tools=(TOOL,),
            )

        self.assertEqual(text_result.provider, "fallback")
        self.assertEqual(structured_result.value["answer"], 42)
        self.assertEqual(structured_result.provider, "fallback")
        self.assertEqual(tool_result.provider, "fallback")
        self.assertEqual(
            fallback.calls,
            ["text", "structured", "tool_calling"],
        )

    def test_authentication_failure_does_not_fallback_or_retry(self):
        fallback = FallbackProvider()
        service = make_service(fallback)
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            side_effect=http_error(401),
        ) as open_url:
            with self.assertRaises(ProviderAuthenticationError) as raised:
                service.generate_text("secret prompt")
        self.assertEqual(open_url.call_count, 1)
        self.assertEqual(fallback.calls, [])
        self.assertNotIn("private provider response body", str(raised.exception))

    def test_malformed_response_does_not_fallback_or_retry(self):
        fallback = FallbackProvider()
        service = make_service(fallback)
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(b"not-json"),
        ) as open_url:
            with self.assertRaises(ProviderMalformedResponseError):
                service.generate_text("hello")
        self.assertEqual(open_url.call_count, 1)
        self.assertEqual(fallback.calls, [])

    def test_provider_lifecycle_telemetry_does_not_expose_prompt_or_response(self):
        fallback = FallbackProvider()
        events = []
        service = make_service(fallback, events)
        payload = {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "text", "text": "safe response"}],
            "model": "claude-test-model",
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 3, "output_tokens": 2},
        }
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(payload),
        ):
            response = service.generate_text("private prompt content")

        self.assertEqual(response.text, "safe response")
        self.assertTrue(events)
        for event in events:
            self.assertFalse(hasattr(event, "prompt"))
            self.assertFalse(hasattr(event, "response"))
            self.assertFalse(hasattr(event, "content"))

    def test_default_token_budget_and_version_header_apply_to_all_operations(self):
        fallback = FallbackProvider()
        provider = AnthropicProvider(
            "claude-test-model",
            api_key="",
            api_version="2026-10-21",
            default_max_tokens=2048,
        )
        text_request = "hello"
        structured_request = ("extract", SCHEMA)
        tool_request = (
            (ToolCallingMessage(role="user", content="use lookup"),),
            (TOOL,),
        )
        payloads = (
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "text", "text": "text"}],
                "model": "claude-test-model",
                "stop_reason": "end_turn",
                "usage": {},
            },
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "text", "text": '{"answer": 42}'}],
                "model": "claude-test-model",
                "stop_reason": "end_turn",
                "usage": {},
            },
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "text", "text": "tool response"}],
                "model": "claude-test-model",
                "stop_reason": "end_turn",
                "usage": {},
            },
        )
        from idiot.ai import StructuredGenerationRequest, ToolCallingRequest

        requests = (
            lambda: provider.generate_text(
                __import__("idiot.ai", fromlist=["TextGenerationRequest"]).TextGenerationRequest(
                    prompt=text_request
                )
            ),
            lambda: provider.generate_structured(
                StructuredGenerationRequest(
                    prompt=structured_request[0],
                    schema=structured_request[1],
                )
            ),
            lambda: provider.generate_with_tools(
                ToolCallingRequest(
                    messages=tool_request[0],
                    tools=tool_request[1],
                )
            ),
        )
        for call, payload in zip(requests, payloads):
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ) as open_url:
                    call()
                sent = open_url.call_args.args[0]
                sent_payload = json.loads(sent.data.decode("utf-8"))
                self.assertEqual(sent_payload["max_tokens"], 2048)
                self.assertEqual(sent.get_header("Anthropic-version"), "2026-10-21")
                self.assertNotIn("temperature", sent_payload)


if __name__ == "__main__":
    unittest.main()
