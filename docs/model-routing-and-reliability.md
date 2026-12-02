# Model routing and provider reliability

M24 defines explicit, capability-aware provider selection and bounded failure handling. Routing is an optional layer over the existing provider registry; it must not silently change the behavior of existing applications.

## Goals

- Route text, structured-output, and native-tool-calling requests across multiple registered provider instances.
- Keep provider/model selection deterministic and host-controlled.
- Detect optional capabilities before making a network request.
- Make fallback, retries, timeouts, and telemetry explicit, bounded, and observable.
- Preserve the existing provider-neutral contracts and avoid mandatory SDK/runtime dependencies.

## Backward compatibility

- When no router is configured, `AIService` continues using its selected default provider exactly as it does today.
- `register_provider()`, `use_provider()`, and the current provider registry remain supported.
- Existing provider implementations remain valid if they implement only `generate_text()`.
- A configured router takes precedence for routed operations. A missing route is an explicit configuration error; it must not silently fall back to the default provider.
- Providers are registered as configured instances. To route between models, the host registers separate provider instances with distinct names and model settings; the router does not mutate a provider's model in place.

## Route model

A route is a host-authored, ordered list of registered provider names for one operation:

- `text`
- `structured`
- `tool_calling`

The router resolves the first registered candidate that implements the required operation capability. Candidate order is deterministic. A route may contain one provider or several candidates for explicitly enabled fallback.

The router must not infer routes from prompt content, model-generated text, tool arguments, or untrusted user metadata. Route selection and any policy labels come from trusted application configuration. No provider secrets or request contents are passed to the router.

The router does not choose a model by scraping provider catalogs or guessing endpoint compatibility. The host configures each provider instance with its model, endpoint, credentials, and timeout.

## Capability requirements

- Every registered AI provider continues to implement `generate_text(request)`.
- Structured requests require the optional `generate_structured(request)` capability.
- Native tool requests require the optional `generate_with_tools(request)` capability.
- Capability checks happen before network activity. A provider missing the requested capability is skipped during route resolution; if no candidate supports it, the request fails with a typed capability/route error.

## Fallback and retries

- No retries or provider fallback are implicit.
- A route with multiple candidates does not automatically imply fallback; fallback must be explicitly enabled by policy.
- Retry attempts are bounded and configured by the host. The default maximum attempt count is one.
- Only classified transient failures (for example, connection timeout, temporary unavailability, or rate limiting) are retry candidates by default.
- Authentication, invalid request, unsupported capability, schema validation, malformed response, and tool protocol failures are not retryable by default.
- Every retry/fallback is a new provider request and may incur additional cost or return a different answer. It must be observable.
- Provider routing/retry happens before any Agent tool handler is executed. Tool handlers are never retried by the provider layer; an Agent must not re-execute a completed handler merely because a later model request fails.

## Failure taxonomy

Provider failures should be typed and preserve safe context:

- configuration/route missing
- capability unsupported
- circuit open (all configured candidates are open or a half-open probe is already in flight)
- authentication/authorization
- invalid request or model configuration
- rate limited
- timeout or transient transport failure
- provider temporarily unavailable
- malformed provider response
- structured-output validation failure
- native tool-call protocol failure

Only transient transport, rate-limit, and temporary-unavailability classes are retryable by default. Provider error messages must not expose API keys, authorization headers, full request bodies, prompts, tool arguments, or raw sensitive response content.

## Observability and privacy

The core may emit host-consumable lifecycle events for route selection, attempt start, success, failure, retry, and fallback. Useful fields include operation, provider name, configured model identifier, attempt number, duration, failure category, and token usage when supplied.

Prompts, system instructions, memory contents, tool arguments, tool results, credentials, and raw model output are excluded by default. Telemetry is local/in-process unless the host explicitly connects an external sink. No hidden network telemetry is permitted.

## Reliability boundaries

- Provider-level timeouts remain explicit; M24 may add a service-level total deadline.
- Retry/backoff must be bounded and injectable for deterministic tests.
- Circuit breaking, if added, is per provider and operation, has explicit thresholds/cooldowns, and never silently disables all routes.
- Fallback must preserve the request contract and revalidate the response using the same local schema/tool validators.
- A failure after an Agent has executed a tool is not permission to replay that tool. Host-side side effects remain outside provider retry logic.

## Delivery plan

- M24.1 routing and reliability design contract
- M24.2 route, capability, and retry-policy contracts
- M24.3 capability-aware AIService routing integration
- M24.4 typed provider failure classification
- M24.5 bounded retry and explicit fallback execution
- M24.6 circuit-breaker and host-consumable telemetry hooks
- M24.7 reliability, regression, documentation, and Python 3.9–3.13 CI review


## M24.2 route and retry contracts

The provider-neutral contracts are available in `idiot.ai.routing`:

- `ProviderOperation` enumerates `text`, `structured`, and `tool_calling`.
- `ProviderFailureKind` provides stable failure categories for configuration, authentication, invalid requests, rate limiting, timeout, transport, unavailability, malformed responses, capability, validation, tool protocol, and unknown failures.
- `RetryPolicy` is immutable and bounded to 1–10 total attempts. Its default is one attempt, with timeout, transport, rate-limit, and temporary-unavailability categories marked retryable. Backoff parameters are validated but not executed in this milestone.
- `ProviderRoute` binds one operation to an ordered provider-name tuple. Multiple candidates require `fallback_enabled=True` and an explicit attempt budget of at least two and no more than the candidate count.
- `ProviderRouter` stores one immutable route per operation and raises `ProviderRouteError` when a requested route is absent.

Attempt semantics are explicit: without fallback, all permitted attempts target the single configured provider. With fallback enabled, each attempt advances to the next candidate in order; no candidate is attempted more than once for a route execution. `max_attempts` is the total provider-call budget, including the initial call. The router and policies are configuration contracts only in M24.2; `AIService` does not use them until M24.3.


## M24.3 AIService routing integration

`AIService(provider_router=router)` now resolves each request by operation before invoking a provider:

- `generate_text()` resolves `text`.
- `generate_structured()` resolves `structured`.
- `generate_with_tools()` resolves `tool_calling`.

The router takes precedence over `default_provider` when configured. Without a router, the previous default-provider path is preserved. A route referencing an unregistered provider raises `ProviderRouteError`; registered candidates lacking the required method are skipped; if none supports the operation, `ProviderCapabilityError` is raised before provider invocation.

M24.3 performs capability-aware selection only. M24.5 adds bounded runtime retry and explicit fallback execution.


## M24.4 typed provider failure classification

Provider adapters expose stable typed failures while retaining `ProviderRequestError` as the backward-compatible base class. The OpenAI-compatible chat and embeddings adapters classify HTTP responses without including response bodies or credentials in exception messages:

- HTTP 401/403: `ProviderAuthenticationError` (`authentication`)
- HTTP 429: `ProviderRateLimitError` (`rate_limited`)
- HTTP 408/504 and socket timeouts: `ProviderTimeoutError` (`timeout`)
- Other HTTP 4xx: `ProviderInvalidRequestError` (`invalid_request`)
- HTTP 5xx other than 504: `ProviderUnavailableError` (`unavailable`)
- Connection failures: `ProviderTransportError` (`transport`)
- Invalid JSON, malformed envelopes, and invalid response data: `ProviderMalformedResponseError` (`malformed_response`)

Each typed provider exception exposes a stable `failure_kind` string and optional `status_code`. Existing code catching `ProviderRequestError` continues to catch all these subclasses. `classify_provider_failure(error)` returns a `ProviderFailureKind` for provider and service exceptions, including configuration, capability, structured validation, and tool protocol failures. Unrecognized exceptions return `unknown`; they are not implicitly retryable. Classification does not itself retry, sleep, switch providers, or execute tools. M24.5 owns bounded retry and explicit fallback execution.


## M24.5 bounded retry and explicit fallback execution

AIService executes the configured route policy for text, structured-output, and native-tool-calling provider requests:

- The default route budget remains one attempt. No-router legacy calls remain single-attempt and preserve prior default-provider behavior.
- With fallback disabled, retries target the single selected provider. With fallback enabled, each retryable failure advances to the next capable candidate in configured order; no candidate is called more than once per request.
- The total call budget is bounded by RetryPolicy.max_attempts (1–10). Fallback routes cannot exceed their candidate count.
- Only failure kinds explicitly listed in retryable_failures are retried. The default set is timeout, transport, rate limit, and temporary unavailability. Authentication, invalid requests, configuration/capability errors, malformed responses, schema validation, tool protocol errors, and circuit-open errors stop immediately; unknown exceptions are also non-retryable.
- Exponential backoff is capped by max_delay_seconds; optional symmetric jitter is bounded by the same cap. Hosts may inject retry_sleep and retry_random into AIService for deterministic tests or custom scheduling.
- Provider invocation alone is inside the retry boundary. Structured response validation and native tool-call schema/protocol validation run after a provider response and are never retried. The service never executes Agent handlers, and a later model request cannot replay a completed handler.


## M24.6 circuit breakers and lifecycle telemetry

Circuit breaking is opt-in per route through `CircuitBreakerPolicy`. State is held in-process by each `AIService` instance and isolated by provider name and operation. The default is disabled. A configured breaker counts only its configured failure kinds (transient classes by default), opens after the threshold, rejects calls during the cooldown, and permits one half-open probe after the cooldown. A successful probe closes and resets it; a failed probe reopens it. When a fallback route is configured, open candidates are skipped so later candidates can still be used. If no candidate is available, `ProviderCircuitOpenError` is raised and classified as `circuit_open` (a non-retryable failure).

An optional `event_callback` receives immutable `ProviderLifecycleEvent` values for route selection, attempt start/success/failure, retry scheduling, fallback selection, and circuit transitions/rejections. Events contain only event type, operation, provider name, attempt number, duration, and classified failure kind. They never contain prompts, messages, memory, metadata, schemas, tool arguments/results, credentials, or model output. Callback exceptions are isolated and cannot fail or alter a provider request. Telemetry remains local; the host owns any export or persistence. Inject `monotonic` for deterministic cooldown tests.
