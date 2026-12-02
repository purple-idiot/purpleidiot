# M23 Structured Generation and Model-Native Tool Calling

Status: M23.1–M23.6 complete; M23.7 reliability and final documentation review in progress.

## 1. Goal

Extend Purple Idiot's provider-neutral AI layer so applications can request schema-constrained structured output and use provider-native tool/function calling. Keep the current text-generation API and prompt-based Agent protocol backward compatible.

The framework must remain useful with local and hosted OpenAI-compatible endpoints, while treating provider-specific features as optional capabilities rather than requirements imposed on every provider.

## 2. Current baseline

- `TextGenerationRequest`, `TextGenerationResponse`, and `TextGenerationProvider` define the current provider-neutral text interface.
- `AIService.generate_text()` sends a plain text request to the selected provider.
- `OpenAICompatibleProvider` currently sends messages, temperature, and optional maximum tokens to `/chat/completions`, then normalizes the response to text.
- `Agent` currently asks the model to return a small JSON decision envelope (`tool_call` or `final`), parses it, and dispatches only to explicitly registered `Tool` instances.
- Tool handlers are never selected by executing model-generated code. Required and allowed argument names are checked before handler invocation.

These contracts remain valid and must not be replaced by a provider-specific API.

## 3. Design principles

1. **Additive compatibility.** Existing `generate_text()`, provider implementations, Agent defaults, and prompt-based tool flow continue to work unchanged.
2. **Capability-based providers.** Structured output and native tool calling are optional provider capabilities. A provider implementing only `TextGenerationProvider` remains valid.
3. **Explicit selection.** Applications opt into structured output or native tool calling. Unsupported capabilities produce a clear capability error; the framework does not silently pretend a constrained request was honored.
4. **Local validation.** Provider-side constrained decoding is valuable but is not the sole trust boundary. Parse and validate returned JSON and tool arguments before application code consumes them.
5. **No code execution.** Tool calls resolve only through the host-registered tool registry. Never evaluate generated Python, shell, JavaScript, or other source code.
6. **Least privilege.** Tool schemas describe allowed inputs; host handlers remain responsible for authentication, authorization, side-effect policy, and validation of business rules.
7. **No mandatory new dependencies.** Core contracts and default operation remain standard-library-only. Any full JSON Schema validator must be an optional, explicit dependency or injected capability.
8. **Provider-neutral results.** Public request/response objects must not expose raw vendor payloads as the primary API.

## 4. Structured generation contract

Structured generation is a distinct capability layered alongside text generation.

The public API should provide:

- An immutable structured-generation request containing the prompt, optional system prompt, JSON Schema mapping, generation settings, and metadata.
- An immutable response containing the parsed JSON value, provider/model identity, and usage metadata.
- A `StructuredOutputProvider` capability protocol that a provider may implement in addition to `TextGenerationProvider`.
- An `AIService.generate_structured(...)` entry point that checks capability support, delegates, parses/normalizes the response, and applies the configured local validation policy.

Contract requirements:

- The schema is a JSON object and must be defensively copied/frozen at the public boundary.
- Responses must parse as exactly one JSON value; prose fences, trailing commentary, malformed JSON, NaN, and Infinity are rejected.
- The result is validated against the requested schema before being returned.
- The validation contract must be explicit about supported JSON Schema dialect/features. Do not claim full JSON Schema support if the implementation only covers a subset.
- A provider's claimed strict mode does not bypass local parsing or validation.
- Unsupported schema features and invalid schemas fail with actionable typed errors.
- Structured output is not a guarantee of factual correctness or authorization.

Implementation decision for M23.2: keep the validator pluggable and dependency-free by default. The built-in validator supports only the documented subset in `docs/structured-output.md` and rejects unknown keywords; applications needing a broader JSON Schema dialect can inject an adapter around an explicitly installed validator. Core does not install an unconditional runtime dependency.

## 5. Native tool-calling contract

Native tool calling is another optional provider capability, separate from structured output.

The public API should provide normalized request/response contracts:

- A tool definition with stable name, description, and JSON Schema parameters.
- A tool-call result with stable provider call ID, function name, and parsed object arguments.
- A response that can contain assistant text, zero or more tool calls, finish reason, provider/model identity, and usage metadata.
- A `ToolCallingProvider` capability protocol and an `AIService` entry point for one provider-native turn.

The OpenAI-compatible adapter should map normalized definitions to the endpoint's tool/function format and normalize returned calls. It must validate the response shape and parse argument JSON; malformed arguments are provider protocol errors.

Agent integration requirements:

- Preserve prompt-based execution as the default mode.
- Add native execution only as an explicit Agent mode and only when the selected provider exposes the native capability.
- Register and expose only host-supplied tools. Reject unknown tool names and malformed/unsupported arguments before handler execution.
- Require a JSON Schema parameter definition for tools used in native mode; do not infer argument types from Python callables.
- Execute multiple calls in the order returned, subject to the configured step/call budget. Record each call and result.
- Return tool results to the provider using the corresponding call IDs and protocol roles; do not flatten provider-native tool messages into untrusted user prose.
- Bound tool calls per turn and per run. A model response containing too many calls fails before any call is executed.
- Tool results are untrusted data. They cannot alter the registry, grant permissions, or bypass application authorization.
- Preserve the existing Agent result contract additively; new call metadata must have backward-compatible defaults.



### M23.4 contract decisions

The public contracts are implemented in `idiot.ai.contracts`:

- `ToolDefinition` requires a stable 1–64 character function name, description, and immutable object-typed JSON Schema parameters.
- `ToolCall` carries the provider call ID, function name, and recursively immutable parsed object arguments.
- `ToolCallingMessage` models `system`, `user`, `assistant`, and `tool` messages. Tool results must reference a preceding assistant call ID.
- `ToolCallingRequest` contains a non-empty message history and a unique set of tool definitions. It rejects unresolved tool calls in the supplied history.
- `ToolCallingResponse` contains optional assistant text, zero or more calls, finish reason, provider/model identity, and usage metadata. Duplicate call IDs and empty responses are rejected.
- `ToolCallingProvider` is an optional capability with `generate_with_tools(request)`.
- `AIService.generate_with_tools(...)` validates each tool schema before provider invocation, fails before network activity if the provider lacks the capability, and validates every returned tool name and arguments against the request definitions. It never executes a handler.

The service raises `ToolCallingProtocolError` for unknown tool names or invalid returned arguments. Host applications remain responsible for dispatching calls through their own registered tools and for authorizing side effects. M23.5 adds the OpenAI-compatible wire mapping; M23.6 adds the Agent execution loop.

## 6. Failure and security behavior

- Unsupported provider capability: raise a dedicated capability error before making a network request.
- Invalid schema or unsupported schema feature: fail before provider invocation.
- Invalid JSON, invalid schema result, malformed tool-call envelope, invalid call ID, duplicate call ID, unknown tool, or invalid arguments: fail closed.
- Provider/network errors retain the existing normalized provider error behavior.
- Tool handler failures remain wrapped in the existing Agent tool error contract and must not leak credentials or raw provider payloads.
- No automatic retries for non-idempotent tool handlers. Any future retry policy must distinguish provider request retries from tool execution retries.
- Applications must independently authorize side effects. A model-generated call is a request, not permission.

## 7. Delivery plan

- **M23.1 — Design contract:** this document and roadmap status.
- **M23.2 — Structured output contracts:** request/response types, optional provider capability, schema validation policy, and AIService entry point.
- **M23.3 — OpenAI-compatible structured output:** provider mapping, strict/JSON modes where supported, normalized errors, and tests with mocked HTTP.
- **M23.4 — Native tool-call contracts:** normalized tool definitions/calls/responses and provider capability.
- **M23.5 — OpenAI-compatible native tool calling:** request/response mapping and malformed-payload tests.
- **M23.6 — Agent native tool mode:** explicit opt-in, schema-bound tool registry, bounded multi-call loop, and legacy-mode regression tests.
- **M23.7 — Reliability, documentation, and Python 3.9–3.13 CI review.

Each stage is additive and must be independently tested before the next stage begins.

## 8. Non-goals

- Replacing `TextGenerationProvider` or `AIService.generate_text()`.
- Requiring every provider to support structured output or native tools.
- Automatically executing arbitrary generated code.
- Treating JSON validity as factual correctness.
- Allowing model output to authenticate users, authorize actions, or change tool permissions.
- Introducing an orchestration framework or multi-agent runtime in M23.
- Adding mandatory SDKs or network dependencies.
