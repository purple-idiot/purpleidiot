import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from idiot.ai import (
    AIService,
    OpenAICompatibleProvider,
    ToolCall,
    ToolCallingMessage,
    ToolCallingRequest,
    ToolCallingResponse,
    ToolDefinition,
)
from idiot.exceptions import ProviderRequestError, ToolCallingProtocolError


PARAMETERS = {
    "type": "object",
    "properties": {"query": {"type": "string"}},
    "required": ["query"],
    "additionalProperties": False,
}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


def tool_completion(tool_calls, content=None, finish_reason="tool_calls", **kwargs):
    result = {
        "model": "tool-model",
        "choices": [{
            "finish_reason": finish_reason,
            "message": {"content": content, "tool_calls": tool_calls},
        }],
        "usage": {"total_tokens": 15},
    }
    result.update(kwargs)
    return result


def raw_call(call_id, name="search_docs", arguments='{"query": "memory"}'):
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


class OpenAICompatibleNativeToolCallingTests(unittest.TestCase):
    def setUp(self):
        self.provider = OpenAICompatibleProvider(
            "tool-model",
            api_key="test-secret",
            base_url="https://models.example/v1",
        )
        self.definition = ToolDefinition(
            "search_docs", "Search the documentation index", PARAMETERS
        )

    def test_request_maps_tools_and_all_normalized_message_roles(self):
        previous = ToolCall("call_previous", "search_docs", {"query": "old topic"})
        messages = (
            ToolCallingMessage(role="system", content="Be concise"),
            ToolCallingMessage(role="user", content="Search for memory"),
            ToolCallingMessage(role="assistant", tool_calls=(previous,)),
            ToolCallingMessage(
                role="tool",
                tool_call_id="call_previous",
                content="Old search result",
            ),
        )
        request = ToolCallingRequest(
            messages=messages,
            tools=(self.definition,),
            temperature=0.25,
            max_tokens=128,
        )
        response = tool_completion([
            raw_call("call_1"),
            raw_call("call_2", arguments='{"query": "vector store"}'),
        ])
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(response),
        ) as open_url:
            result = self.provider.generate_with_tools(request)

        http_request = open_url.call_args.args[0]
        payload = json.loads(http_request.data.decode("utf-8"))
        self.assertEqual(http_request.full_url, "https://models.example/v1/chat/completions")
        self.assertEqual(http_request.headers["Authorization"], "Bearer test-secret")
        self.assertEqual(payload["tool_choice"], "auto")
        self.assertEqual(payload["temperature"], 0.25)
        self.assertEqual(payload["max_tokens"], 128)
        self.assertEqual(payload["tools"][0]["type"], "function")
        self.assertEqual(payload["tools"][0]["function"]["name"], "search_docs")
        self.assertEqual(payload["tools"][0]["function"]["parameters"], PARAMETERS)
        self.assertEqual([m["role"] for m in payload["messages"]], [
            "system", "user", "assistant", "tool"
        ])
        self.assertEqual(payload["messages"][2]["tool_calls"][0]["id"], "call_previous")
        self.assertEqual(
            json.loads(payload["messages"][2]["tool_calls"][0]["function"]["arguments"]),
            {"query": "old topic"},
        )
        self.assertEqual(payload["messages"][3]["tool_call_id"], "call_previous")
        self.assertEqual(len(result.tool_calls), 2)
        self.assertEqual(result.tool_calls[1].arguments["query"], "vector store")
        self.assertEqual(result.finish_reason, "tool_calls")
        self.assertEqual(result.model, "tool-model")
        self.assertEqual(result.usage["total_tokens"], 15)

    def test_ai_service_validates_and_returns_provider_tool_calls(self):
        service = AIService()
        service.register_provider(self.provider, default=True)
        response = tool_completion([raw_call("call_1")])
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(response),
        ):
            result = service.generate_with_tools(
                (ToolCallingMessage(role="user", content="Search memory"),),
                tools=(self.definition,),
            )
        self.assertEqual(result.tool_calls[0].name, "search_docs")
        self.assertEqual(result.tool_calls[0].arguments["query"], "memory")

    def test_content_only_completion_is_normalized(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Hello"),),
            tools=(self.definition,),
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(tool_completion([], content="No tool is needed", finish_reason="stop")),
        ):
            result = self.provider.generate_with_tools(request)
        self.assertEqual(result.content, "No tool is needed")
        self.assertEqual(result.tool_calls, ())

    def test_refusal_is_returned_as_assistant_content(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Do something"),),
            tools=(self.definition,),
        )
        payload = {
            "choices": [{
                "finish_reason": "stop",
                "message": {"content": None, "refusal": "I cannot help with that request"},
            }]
        }
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(payload),
        ):
            result = self.provider.generate_with_tools(request)
        self.assertEqual(result.content, "I cannot help with that request")
        self.assertEqual(result.tool_calls, ())

    def test_malformed_tool_arguments_fail_closed(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Search"),),
            tools=(self.definition,),
        )
        invalid = (
            "not-json",
            '{"query": "memory"} trailing text',
            '{"query": NaN}',
            '{"query": "a", "query": "b"}',
            '["not", "an", "object"]',
        )
        for arguments in invalid:
            with self.subTest(arguments=arguments):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(tool_completion([raw_call("call_1", arguments=arguments)])),
                ):
                    with self.assertRaises(ProviderRequestError):
                        self.provider.generate_with_tools(request)

    def test_malformed_tool_call_envelopes_fail_closed(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Search"),),
            tools=(self.definition,),
        )
        invalid_calls = (
            {"id": "call_1", "type": "other", "function": {"name": "search_docs", "arguments": "{}"}},
            {"id": "", "type": "function", "function": {"name": "search_docs", "arguments": "{}"}},
            {"id": "call_1", "type": "function", "function": {"name": "invalid name", "arguments": "{}"}},
            {"id": "call_1", "type": "function", "function": {"name": "search_docs", "arguments": []}},
        )
        for call in invalid_calls:
            with self.subTest(call=call):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(tool_completion([call])),
                ):
                    with self.assertRaises(ProviderRequestError):
                        self.provider.generate_with_tools(request)

    def test_duplicate_call_ids_and_incomplete_responses_fail_closed(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Search"),),
            tools=(self.definition,),
        )
        payloads = (
            tool_completion([raw_call("call_1"), raw_call("call_1")]),
            tool_completion([raw_call("call_1")], finish_reason="length"),
            tool_completion([], content=None, finish_reason="stop"),
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderRequestError):
                        self.provider.generate_with_tools(request)

    def test_multiple_completion_choices_are_rejected(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Search"),),
            tools=(self.definition,),
        )
        payload = tool_completion([raw_call("call_1")])
        payload["choices"].append(payload["choices"][0])
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(payload),
        ):
            with self.assertRaisesRegex(ProviderRequestError, "exactly one completion choice"):
                self.provider.generate_with_tools(request)

    def test_http_errors_are_normalized(self):
        request = ToolCallingRequest(
            messages=(ToolCallingMessage(role="user", content="Search"),),
            tools=(self.definition,),
        )
        error = HTTPError("https://example.test", 400, "bad request", hdrs=None, fp=None)
        with patch("idiot.ai.providers.openai_compatible.urlopen", side_effect=error):
            with self.assertRaisesRegex(ProviderRequestError, "HTTP 400"):
                self.provider.generate_with_tools(request)

    def test_request_type_is_checked(self):
        with self.assertRaises(TypeError):
            self.provider.generate_with_tools("not a request")


if __name__ == "__main__":
    unittest.main()
