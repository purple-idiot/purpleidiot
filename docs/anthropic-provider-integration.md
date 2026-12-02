# M26 Anthropic Native Provider — Design Contract

Status: M26.5 reliability and compatibility closeout — complete.

## 1. Goal

Add Anthropic Claude as a native AI provider that plugs into Purple Idiot's existing provider-neutral AI contracts. Anthropic is the first additional native provider adapter after the OpenAI-compatible adapter.

The adapter must extend the current ecosystem without replacing, forking, or weakening the existing AI service, routing, reliability, agent, memory, or Creative contracts.

## 2. Existing architecture and compatibility boundary

The current implementation already provides:

- Provider-neutral text, structured-generation, and tool-calling request/response contracts.
- `AIService` provider registration and operation-specific capability resolution.
- Capability-aware provider routing, bounded retries, explicit fallback, typed failure classification, circuit breakers, and host-consumable lifecycle telemetry.
- Local JSON Schema validation for structured responses and tool arguments.
- Agent-owned tool registration and bounded tool execution.
- A modular runtime, provider registry, event bus, configuration, and lifecycle contracts.
- A Creative module that consumes the provider-neutral AI service optionally.

M26 adds an adapter only. It must not require changes to the public request/response contracts, `AIService` routing semantics, the core provider registry, Agent execution policy, memory behavior, or Creative's optional AI integration.

The Anthropic provider must be independently registerable and routable per operation. Existing OpenAI-compatible providers and local OpenAI-compatible endpoints must continue to work unchanged.

## 3. Adapter boundary

The implementation will add `AnthropicProvider` under `idiot.ai.providers`.

- Use the Anthropic Messages API at `POST /v1/messages`.
- Use the standard library HTTP transport already used by the existing adapter; do not add a mandatory Anthropic SDK or other runtime dependency.
- Default Developer API key lookup uses `ANTHROPIC_API_KEY`; an explicit key may be injected by the host and sent through `x-api-key`. The required `anthropic-version` header is sent on every request.
- Keep the base URL, timeout, API version header, provider name, and default output-token budget configurable. The initial API-version default is `2026-10-21`; callers may explicitly pin another supported version.
- Never include credentials, request content, or raw provider error bodies in raised exception messages.
- Do not log prompts, completions, tool arguments, or credentials.

The provider will expose the existing operation methods as they are delivered:
- `generate_text(TextGenerationRequest)`
- `generate_structured(StructuredGenerationRequest)`
- `generate_with_tools(ToolCallingRequest)`

The provider name defaults to `anthropic`. The host remains responsible for registration, routing, credential sourcing, and policy.

## 4. Request mapping

### 4.1 Text generation

- Map `TextGenerationRequest.system_prompt` to the top-level Messages API `system` field.
- Map the prompt to a user message.
- Map `max_tokens` to the required Messages API field.
- Because the shared contract permits `max_tokens=None` while the Messages API requires a value, the adapter must have a validated, configurable `default_max_tokens` used only when the request omits a value. The initial default is 1024. An explicit request value always takes precedence.
- Do not send `temperature`, `top_p`, or `top_k`: the current Anthropic API version (2026-10-21) does not support these sampling parameters. The shared contract retains its existing defaults and fields, but the Anthropic adapter documents that temperature has no effect. Do not silently clamp or invent an alternate sampling parameter; applications that require sampling controls should route to a provider that supports them.
- Do not silently reinterpret unsupported metadata.

### 4.2 Structured generation

- Map the supplied JSON Schema to the Messages API `output_config.format` JSON Schema format.
- Preserve the schema; do not silently rewrite, drop, or weaken constraints to fit provider limitations.
- Anthropic supports a documented subset of JSON Schema. Unsupported schemas must fail clearly as provider invalid requests; the existing AIService validator remains authoritative for validating returned values against the caller's original schema.
- Extract JSON only from supported text content blocks, reject malformed, empty, refused, or incomplete output, and return the existing `StructuredGenerationResponse`.
- The adapter must not claim that provider-side constrained generation replaces local validation.

### 4.3 Native tool calling

- Map each `ToolDefinition` to a Messages API tool with `name`, `description`, and `input_schema`.
- Map assistant text and tool-use blocks into the existing `ToolCallingResponse` content and `ToolCall` objects.
- Map tool results back as user messages containing `tool_result` blocks, preserving tool-use IDs and history order.
- Map system messages to the top-level `system` field; preserve the order of all non-system conversation turns.
- Keep tool execution entirely inside the existing Agent/host-controlled flow. The provider only returns proposed tool calls; it never executes tools.
- Local schema validation, unknown-tool rejection, host authorization, step limits, and tool-result trust boundaries remain unchanged.
- Initial delivery uses automatic tool choice and does not promise strict provider-side tool-schema enforcement for every JSON Schema accepted by the shared contract.

## 5. Response and error mapping

- Extract and concatenate text content blocks without treating non-text blocks as text.
- Preserve the provider model identifier and usage metadata in the existing response contracts.
- Preserve the provider stop reason as the tool-calling finish reason where applicable.
- Treat a maximum-token stop, refusal, missing required response structure, invalid content block, invalid tool-use object, invalid JSON, or invalid usage metadata as a failed/incomplete operation rather than returning a misleading success.
- Reuse the existing typed HTTP and connection failure helpers so authentication, invalid request, rate limit, timeout, transport, unavailable, and malformed-response failures remain classifiable by the current routing/retry system.
- Do not parse or expose provider error-body text in exception messages.

## 6. Reliability, security, and compatibility

- No network access is used in unit tests; patch the HTTP transport and use deterministic fixtures.
- Cover request serialization, headers, authentication omission/presence, response parsing, malformed responses, HTTP status classification, and transport failures.
- Test text, structured, and tool-calling operations independently.
- Ensure API keys never appear in exceptions, logs, snapshots, or test failure messages.
- No automatic retries or fallback are implemented inside the adapter. Existing `AIService` routing policies remain the sole retry/fallback owner.
- No streaming, image/audio/video input, prompt caching, extended thinking, server-side tools, or provider-specific agent runtime is included in M26.
- No changes to the Creative module are required. Creative continues to depend only on the provider-neutral AI service when explicitly configured.
- Preserve Python 3.9–3.13 compatibility and the package's zero-mandatory-dependency policy.

## 7. Delivery plan

- M26.1: this design contract and compatibility boundary — complete.
- M26.2: Anthropic text-generation adapter, exports, unit tests, and API documentation — complete.
- M26.3: Anthropic structured-generation mapping, schema/error behavior, and tests — complete.
- M26.4: Anthropic native tool-calling mapping and Agent integration tests — complete.
- M26.5: reliability hardening, full regression suite, documentation, and Python 3.9–3.13 CI review — complete.

Each implementation stage is delivered through a feature branch and reviewed pull request. No stage is considered complete until its tests and CI pass and its documentation/roadmap status is reconciled.

## 8. Non-goals

- Replacing or refactoring the OpenAI-compatible provider.
- Changing shared AI request/response contracts to match Anthropic-specific parameters.
- Adding an Anthropic SDK dependency.
- Moving tool execution from the host/Agent into the provider.
- Changing provider routing, retry, fallback, circuit-breaker, or telemetry policy.
- Making AI mandatory for the core runtime or Creative.
- Delivering Creative screenplay, storyboard, media, editing, rendering, or production capabilities as part of M26.

## 9. Official API references

- [Anthropic Messages API](https://platform.claude.com/docs/en/api/messages/create)
- [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [Anthropic API usage primer](https://platform.claude.com/docs/en/claude_api_primer)
- [Anthropic API overview and authentication headers](https://platform.claude.com/docs/en/api/overview)
- [Using the Messages API and current sampling-parameter behavior](https://platform.claude.com/docs/en/build-with-claude/working-with-messages)
