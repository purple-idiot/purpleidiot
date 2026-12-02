import unittest

from idiot.ai import (
    AIService,
    TextGenerationResponse,
    ToolCall,
    ToolCallingMessage,
    ToolCallingRequest,
    ToolCallingResponse,
    ToolDefinition,
)
from idiot.exceptions import (
    ProviderCapabilityError,
    StructuredOutputValidationError,
    ToolCallingProtocolError,
)


PARAMETERS = {
    "type": "object",
    "properties": {"query": {"type": "string"}},
    "required": ["query"],
    "additionalProperties": False,
}


class ToolProvider:
    name = "tool-provider"

    def __init__(self, response):
        self.response = response
        self.called = 0

    def generate_text(self, request):
        return TextGenerationResponse(text="legacy", provider=self.name)

    def generate_with_tools(self, request):
        self.called += 1
        self.request = request
        return self.response


class TextOnlyProvider:
    name = "text-only"

    def generate_text(self, request):
        return TextGenerationResponse(text="legacy", provider=self.name)


class NativeToolContractTests(unittest.TestCase):
    def test_tool_definition_and_call_arguments_are_recursively_immutable(self):
        parameters = {
            "type": "object",
            "properties": {"options": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
        }
        definition = ToolDefinition("search_docs", "Search documents", parameters)
        parameters["properties"]["options"]["properties"]["limit"]["type"] = "string"
        self.assertEqual(
            definition.parameters["properties"]["options"]["properties"]["limit"]["type"],
            "integer",
        )
        with self.assertRaises(TypeError):
            definition.parameters["properties"]["options"]["properties"]["limit"]["type"] = "string"

        arguments = {"options": {"limit": 3}}
        call = ToolCall("call_1", "search_docs", arguments)
        arguments["options"]["limit"] = 99
        self.assertEqual(call.arguments["options"]["limit"], 3)
        with self.assertRaises(TypeError):
            call.arguments["options"]["limit"] = 99

    def test_tool_names_and_argument_objects_are_validated(self):
        for name in ("", "has space", "x" * 65):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    ToolDefinition(name, "Description", PARAMETERS)
        with self.assertRaises(StructuredOutputValidationError):
            ToolDefinition("lookup", "Description", {"type": "array"})
        with self.assertRaises(ValueError):
            ToolCall("call_1", "invalid name", {})
        with self.assertRaises(TypeError):
            ToolCall("call_1", "lookup", ["not", "an", "object"])

    def test_messages_enforce_tool_call_id_correlation(self):
        call = ToolCall("call_1", "search_docs", {"query": "memory"})
        with self.assertRaises(ValueError):
            ToolCallingRequest(
                messages=(
                    ToolCallingMessage(role="user", content="Search"),
                    ToolCallingMessage(role="tool", content="result", tool_call_id="missing"),
                ),
                tools=(ToolDefinition("search_docs", "Search documents", PARAMETERS),),
            )
        history = (
            ToolCallingMessage(role="user", content="Search for memory"),
            ToolCallingMessage(role="assistant", tool_calls=(call,)),
            ToolCallingMessage(role="tool", content="Found two documents", tool_call_id="call_1"),
        )
        request = ToolCallingRequest(
            messages=history,
            tools=(ToolDefinition("search_docs", "Search documents", PARAMETERS),),
        )
        self.assertEqual(request.messages[-1].tool_call_id, "call_1")

    def test_request_rejects_duplicate_tool_names_and_unresolved_calls(self):
        definition = ToolDefinition("search_docs", "Search documents", PARAMETERS)
        with self.assertRaises(ValueError):
            ToolCallingRequest(
                messages=(ToolCallingMessage(role="user", content="search"),),
                tools=(definition, definition),
            )
        with self.assertRaises(ValueError):
            ToolCallingRequest(
                messages=(
                    ToolCallingMessage(role="user", content="search"),
                    ToolCallingMessage(
                        role="assistant",
                        tool_calls=(ToolCall("call_1", "search_docs", {"query": "x"}),),
                    ),
                ),
                tools=(definition,),
            )

    def test_response_usage_is_recursively_immutable(self):
        response = ToolCallingResponse(
            provider="fake",
            content="done",
            usage={"tokens": {"total": 12}},
        )
        with self.assertRaises(TypeError):
            response.usage["tokens"]["total"] = 13

    def test_response_rejects_duplicate_call_ids_and_empty_payload(self):
        call = ToolCall("call_1", "search_docs", {"query": "x"})
        with self.assertRaises(ValueError):
            ToolCallingResponse(
                provider="fake",
                tool_calls=(call, ToolCall("call_1", "search_docs", {"query": "y"})),
            )
        with self.assertRaises(ValueError):
            ToolCallingResponse(provider="fake")

    def test_ai_service_delegates_and_validates_native_tool_calls(self):
        call = ToolCall("call_1", "search_docs", {"query": "memory"})
        provider = ToolProvider(
            ToolCallingResponse(
                provider="tool-provider",
                tool_calls=(call,),
                finish_reason="tool_calls",
            )
        )
        service = AIService()
        service.register_provider(provider, default=True)
        result = service.generate_with_tools(
            (ToolCallingMessage(role="user", content="Search for memory"),),
            tools=(ToolDefinition("search_docs", "Search documents", PARAMETERS),),
        )
        self.assertEqual(result.tool_calls[0].arguments["query"], "memory")
        self.assertEqual(provider.called, 1)

    def test_unsupported_capability_fails_before_provider_call(self):
        service = AIService()
        service.register_provider(TextOnlyProvider(), default=True)
        with self.assertRaises(ProviderCapabilityError):
            service.generate_with_tools(
                (ToolCallingMessage(role="user", content="Search"),),
                tools=(ToolDefinition("search_docs", "Search documents", PARAMETERS),),
            )

    def test_invalid_tool_schema_fails_before_provider_call(self):
        provider = ToolProvider(ToolCallingResponse(provider="tool-provider", content="done"))
        service = AIService()
        service.register_provider(provider, default=True)
        definition = ToolDefinition(
            "search_docs",
            "Search documents",
            {"type": "object", "$ref": "#/definitions/query"},
        )
        with self.assertRaises(StructuredOutputValidationError):
            service.generate_with_tools(
                (ToolCallingMessage(role="user", content="Search"),),
                tools=(definition,),
            )
        self.assertEqual(provider.called, 0)

    def test_history_tool_arguments_are_validated_before_provider_call(self):
        provider = ToolProvider(ToolCallingResponse(provider="tool-provider", content="done"))
        service = AIService()
        service.register_provider(provider, default=True)
        messages = (
            ToolCallingMessage(role="user", content="Search"),
            ToolCallingMessage(
                role="assistant",
                tool_calls=(ToolCall("call_1", "search_docs", {"query": 7}),),
            ),
            ToolCallingMessage(role="tool", content="result", tool_call_id="call_1"),
        )
        with self.assertRaises(ToolCallingProtocolError):
            service.generate_with_tools(
                messages,
                tools=(ToolDefinition("search_docs", "Search documents", PARAMETERS),),
            )
        self.assertEqual(provider.called, 0)

    def test_unknown_tool_and_invalid_arguments_fail_closed(self):
        responses = (
            ToolCallingResponse(
                provider="tool-provider",
                tool_calls=(ToolCall("call_1", "delete_everything", {}),),
            ),
            ToolCallingResponse(
                provider="tool-provider",
                tool_calls=(ToolCall("call_2", "search_docs", {"query": 7}),),
            ),
        )
        for response in responses:
            provider = ToolProvider(response)
            service = AIService()
            service.register_provider(provider, default=True)
            with self.subTest(response=response):
                with self.assertRaises(ToolCallingProtocolError):
                    service.generate_with_tools(
                        (ToolCallingMessage(role="user", content="Search"),),
                        tools=(ToolDefinition("search_docs", "Search documents", PARAMETERS),),
                    )


if __name__ == "__main__":
    unittest.main()
