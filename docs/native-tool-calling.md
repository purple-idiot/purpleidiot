# Native tool-calling contracts

M23.4 adds provider-neutral contracts for native tool calling. This stage does not execute tools and does not yet add a wire adapter; those are later milestones.

## Public API

- `ToolDefinition(name, description, parameters)` defines a host-supplied tool. Names are limited to letters, numbers, underscores, and hyphens (1–64 characters). Parameters must be an object-typed JSON Schema object and are recursively copied and frozen.
- `ToolCall(id, name, arguments)` represents one provider call. Arguments must be a JSON object and are recursively frozen.
- `ToolCallingMessage(role, content=None, tool_call_id=None, tool_calls=())` represents a normalized conversation message. Roles are `system`, `user`, `assistant`, and `tool`. Tool messages must carry the matching call ID.
- `ToolCallingRequest(messages, tools, ...)` contains a non-empty conversation and a unique tool-definition set. Prior assistant calls in the supplied history must have matching tool-result messages.
- `ToolCallingResponse(provider, content=None, tool_calls=(), finish_reason=None, model=None, usage={})` contains assistant text and/or calls. Duplicate call IDs and empty responses are rejected.
- `ToolCallingProvider` is an optional capability protocol implemented by providers that support `generate_with_tools(request)`.

## AIService entry point

```python
from idiot.ai import AIService, ToolCallingMessage, ToolDefinition

ai = AIService()
ai.register_provider(provider, default=True)  # provider also implements generate_text

result = ai.generate_with_tools(
    messages=(
        ToolCallingMessage(role="user", content="Find documents about memory"),
    ),
    tools=(
        ToolDefinition(
            name="search_docs",
            description="Search the documentation index",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        ),
    ),
)
for call in result.tool_calls:
    print(call.id, call.name, call.arguments)
```

The selected provider must implement both the existing text-generation method and the optional `generate_with_tools` method. Providers without native tool calling remain valid for text generation; requesting this capability raises `ProviderCapabilityError` before the provider is called.

Before provider invocation, `AIService` validates every tool parameter schema with the configured structured-output validator. After the provider responds, it rejects unknown tool names and validates each call's arguments against the corresponding schema. Invalid returned calls raise `ToolCallingProtocolError`. Tool calls are returned to the host and are never executed by `AIService`.

## Conversation history and trust boundaries

To continue a native conversation after executing a call, append an assistant message containing the returned `ToolCall` objects and one `ToolCallingMessage(role="tool", tool_call_id=call.id, content=...)` per executed call. Request construction verifies that each historical assistant call has a matching tool result.

The host must dispatch only through its own registered tool registry. It must independently authenticate and authorize side effects, validate business rules, constrain tool output, and enforce call/step budgets. Provider-generated tool calls are requests, not permissions. Tool results remain untrusted data.

M23.5 will map these contracts to OpenAI-compatible Chat Completions tool calls. M23.6 will add opt-in Agent native mode while preserving prompt-based Agent behavior as the default.


## OpenAI-compatible Chat Completions adapter

`OpenAICompatibleProvider` implements `ToolCallingProvider.generate_with_tools()`. It maps normalized message roles to Chat Completions messages, sends the supplied tool definitions as function tools, and requests automatic tool selection. Prior assistant tool calls and tool-result messages retain their original call IDs.

The adapter parses every returned function argument string as exactly one JSON object. It rejects malformed JSON, trailing text, duplicate keys, NaN/Infinity, non-object arguments, malformed function-call envelopes, duplicate call IDs, and incomplete responses. The normalized `ToolCallingResponse` is then checked by `AIService` against the request's known tool names and parameter schemas.

The adapter returns calls; it never dispatches or executes them. The host must authorize and execute each call, then append an assistant message containing those calls and one tool-result message per call before requesting the next model turn. See the [Chat Completions create reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) for the provider wire format.


## Agent native mode

Native tool calling is opt-in on `Agent`:

    agent = Agent(
        "researcher",
        ai_service,
        tools=[search_tool],
        native_tool_calling=True,
    )

Each `Tool` supplied to a native-mode Agent must include an explicit object-typed JSON Schema in its `parameters` field. The framework does not infer argument types from the Python handler signature. Tools without a schema remain valid in the existing prompt-based mode, which remains the default.

The Agent sends normalized messages through `AIService.generate_with_tools()`, executes returned calls only through its own `ToolRegistry`, and appends an assistant message plus a matching tool-result message for each call ID. Multiple calls are executed in provider order. The Agent's `max_steps` is a total tool-call budget in native mode; an over-budget batch is rejected before any call in that batch is executed. After using the full budget, the Agent may still request one final model response, but any additional tool call is rejected.

Retrieved memory is fetched once per run and included as untrusted reference context. Tool results are serialized as data and labeled untrusted in the system instructions. Prompt-based JSON tool calling is unchanged when `native_tool_calling=False`.


## M23.7 reliability notes

- The OpenAI-compatible adapter accepts exactly one completion choice for structured output and native tool calling; multiple choices are ambiguous and fail closed.
- Tool-call arguments are parsed as one JSON object with duplicate keys and non-standard constants rejected.
- Tool-call usage metadata is recursively immutable.
- Native Agent tool results are bounded by `tool_result_chars` (default 4,000 characters; minimum configurable limit 32). Oversized results are replaced with a valid JSON object containing a bounded preview and `truncated: true`.
- The Agent checks the complete batch against its remaining `max_steps` budget before executing any call in that batch.
