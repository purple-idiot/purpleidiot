import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from idiot.ai import (
    AIService,
    AnthropicProvider,
    ToolCall,
    ToolCallingMessage,
    ToolDefinition,
    ToolCallingRequest,
)
from idiot.exceptions import (
    ProviderMalformedResponseError,
    ProviderRequestError,
    ToolCallingProtocolError,
)


TOOL = ToolDefinition(
    "lookup",
    "Look up a record by query",
    {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
        "additionalProperties": False,
    },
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


def message(content=None, stop_reason="end_turn", **kwargs):
    result = {
        "type": "message",
        "role": "assistant",
        "content": (
            [{"type": "text", "text": "Found it"}]
            if content is None else content
        ),
        "model": "claude-test-model",
        "stop_reason": stop_reason,
        "usage": {"input_tokens": 18, "output_tokens": 9},
    }
    result.update(kwargs)
    return result


class AnthropicToolCallingTests(unittest.TestCase):
    def test_request_maps_system_tools_assistant_calls_and_tool_results(self):
        provider = AnthropicProvider(
            "claude-test-model",
            api_key="test-secret",
            base_url="https://anthropic.example",
        )
        history = (
            ToolCallingMessage(role="system", content="System rule one"),
            ToolCallingMessage(role="system", content="System rule two"),
            ToolCallingMessage(role="user", content="Look up two records"),
            ToolCallingMessage(
                role="assistant",
                content="I will look these up.",
                tool_calls=(
                    ToolCall("toolu-1", "lookup", {"query": "first"}),
                    ToolCall("toolu-2", "lookup", {"query": "second"}),
                ),
            ),
            ToolCallingMessage(
                role="tool",
                tool_call_id="toolu-1",
                content='{"record": 1}',
            ),
            ToolCallingMessage(
                role="tool",
                tool_call_id="toolu-2",
                content='{"record": 2}',
            ),
            ToolCallingMessage(role="user", content="Summarize the results"),
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(message(stop_reason="end_turn")),
        ) as open_url:
            response = provider.generate_with_tools(
                ToolCallingRequest(
                    messages=history,
                    tools=(TOOL,),
                    temperature=0.4,
                    max_tokens=96,
                )
            )

        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(sent.full_url, "https://anthropic.example/v1/messages")
        self.assertEqual(sent.get_header("X-api-key"), "test-secret")
        self.assertEqual(payload["system"], "System rule one\n\nSystem rule two")
        self.assertEqual(payload["max_tokens"], 96)
        self.assertEqual(payload["tool_choice"], {"type": "auto"})
        self.assertEqual(payload["tools"], [{
            "name": "lookup",
            "description": "Look up a record by query",
            "input_schema": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        }])
        self.assertNotIn("temperature", payload)
        self.assertEqual(payload["messages"][0], {
            "role": "user",
            "content": "Look up two records",
        })
        assistant = payload["messages"][1]
        self.assertEqual(assistant["role"], "assistant")
        self.assertEqual(assistant["content"][0], {
            "type": "text",
            "text": "I will look these up.",
        })
        self.assertEqual(assistant["content"][1], {
            "type": "tool_use",
            "id": "toolu-1",
            "name": "lookup",
            "input": {"query": "first"},
        })
        results = payload["messages"][2]
        self.assertEqual(results["role"], "user")
        self.assertEqual(len(results["content"]), 2)
        self.assertEqual(results["content"][0], {
            "type": "tool_result",
            "tool_use_id": "toolu-1",
            "content": '{"record": 1}',
        })
        self.assertEqual(results["content"][1]["tool_use_id"], "toolu-2")
        self.assertEqual(payload["messages"][3]["content"], "Summarize the results")
        self.assertEqual(response.content, "Found it")
        self.assertEqual(response.finish_reason, "end_turn")

    def test_response_maps_multiple_tool_use_blocks(self):
        provider = AnthropicProvider("claude-test-model")
        payload = message(
            content=[
                {"type": "text", "text": "I will search."},
                {
                    "type": "tool_use",
                    "id": "toolu-1",
                    "name": "lookup",
                    "input": {"query": "first"},
                },
                {
                    "type": "tool_use",
                    "id": "toolu-2",
                    "name": "lookup",
                    "input": {"query": "second"},
                },
            ],
            stop_reason="tool_use",
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(payload),
        ):
            response = provider.generate_with_tools(
                __import__("idiot.ai", fromlist=["ToolCallingRequest"]).ToolCallingRequest(
                    messages=(ToolCallingMessage(role="user", content="Look up both"),),
                    tools=(TOOL,),
                )
            )
        self.assertEqual(response.content, "I will search.")
        self.assertEqual(response.finish_reason, "tool_use")
        self.assertEqual([call.id for call in response.tool_calls], ["toolu-1", "toolu-2"])
        self.assertEqual(response.tool_calls[1].arguments["query"], "second")

    def test_ai_service_validates_tool_calls_before_returning_them(self):
        service = AIService()
        service.register_provider(AnthropicProvider("claude-test-model"), default=True)
        payload = message(
            content=[{
                "type": "tool_use",
                "id": "toolu-1",
                "name": "lookup",
                "input": {"query": "safe"},
            }],
            stop_reason="tool_use",
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            return_value=FakeResponse(payload),
        ):
            response = service.generate_with_tools(
                (ToolCallingMessage(role="user", content="Look this up"),),
                tools=(TOOL,),
            )
        self.assertEqual(response.tool_calls[0].name, "lookup")
        self.assertEqual(response.tool_calls[0].arguments["query"], "safe")

    def test_ai_service_rejects_unknown_tool_and_invalid_arguments(self):
        service = AIService()
        service.register_provider(AnthropicProvider("claude-test-model"), default=True)
        invalid_payloads = (
            message(
                content=[{
                    "type": "tool_use",
                    "id": "toolu-1",
                    "name": "unknown",
                    "input": {"query": "safe"},
                }],
                stop_reason="tool_use",
            ),
            message(
                content=[{
                    "type": "tool_use",
                    "id": "toolu-2",
                    "name": "lookup",
                    "input": {"query": 42},
                }],
                stop_reason="tool_use",
            ),
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ToolCallingProtocolError):
                        service.generate_with_tools(
                            (ToolCallingMessage(role="user", content="Look this up"),),
                            tools=(TOOL,),
                        )

    def test_malformed_tool_use_blocks_and_inconsistent_stop_reasons_fail_closed(self):
        provider = AnthropicProvider("claude-test-model")
        payloads = (
            message(content=[{
                "type": "tool_use",
                "id": "toolu-1",
                "name": "lookup",
                "input": [],
            }], stop_reason="tool_use"),
            message(content=[{
                "type": "tool_use",
                "id": "toolu-1",
                "name": "lookup",
                "input": {"query": "x"},
            }], stop_reason="end_turn"),
            message(content=[{"type": "text", "text": "No call"}], stop_reason="tool_use"),
            message(content=[{
                "type": "tool_use",
                "id": "",
                "name": "lookup",
                "input": {"query": "x"},
            }], stop_reason="tool_use"),
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_with_tools(
                            __import__("idiot.ai", fromlist=["ToolCallingRequest"]).ToolCallingRequest(
                                messages=(ToolCallingMessage(role="user", content="Call lookup"),),
                                tools=(TOOL,),
                            )
                        )

    def test_refusal_and_incomplete_tool_responses_fail_closed(self):
        provider = AnthropicProvider("claude-test-model")
        for stop_reason in ("refusal", "max_tokens", "pause_turn", "model_context_window_exceeded"):
            with self.subTest(stop_reason=stop_reason):
                with patch(
                    "idiot.ai.providers.anthropic.urlopen",
                    return_value=FakeResponse(message(stop_reason=stop_reason)),
                ):
                    with self.assertRaises(ProviderMalformedResponseError):
                        provider.generate_with_tools(
                            __import__("idiot.ai", fromlist=["ToolCallingRequest"]).ToolCallingRequest(
                                messages=(ToolCallingMessage(role="user", content="Call lookup"),),
                                tools=(TOOL,),
                            )
                        )

    def test_http_invalid_request_is_typed(self):
        provider = AnthropicProvider("claude-test-model")
        error = HTTPError(
            "https://example.test",
            400,
            "private provider detail",
            hdrs=None,
            fp=None,
        )
        with patch(
            "idiot.ai.providers.anthropic.urlopen",
            side_effect=error,
        ):
            with self.assertRaises(ProviderRequestError):
                provider.generate_with_tools(
                    __import__("idiot.ai", fromlist=["ToolCallingRequest"]).ToolCallingRequest(
                        messages=(ToolCallingMessage(role="user", content="Call lookup"),),
                        tools=(TOOL,),
                    )
                )


if __name__ == "__main__":
    unittest.main()
