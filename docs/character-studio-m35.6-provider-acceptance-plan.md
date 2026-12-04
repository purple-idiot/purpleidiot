# M35.6 — Real Image Provider Adapter Integration and Operational Acceptance

Status: **M35.6.1 complete — repository inventory and acceptance plan recorded. M35.6.2 blocked on provider selection and host credentials.**

## Objective

Validate the M35 visual proposal workflow against at least one real image-generation provider without weakening the provider-neutral AI contract, Creative asset boundary, or Character Studio approval lifecycle.

A provider adapter is not considered integrated merely because it returns a URL or passes a fake-provider test. Acceptance requires a real provider request in a controlled host environment, safe retrieval of image bytes, correct metadata mapping, and a verified reference-image variation when the provider claims that capability.

## M35.6.1 — Existing repository inventory

### Confirmed implementation

- `idiot.ai.image_generation` defines `ImageGenerationRequest`, `GeneratedImage`, `ImageGenerationResponse`, `ImageGenerationReference`, and the `ImageGenerationProvider` protocol.
- `AIService.images` owns a separate explicit image-provider registry. Image requests do not silently route through text-generation providers.
- The provider contract is synchronous: `generate_image(request)` returns an `ImageGenerationResponse`.
- The service bounds prompt length, output count, dimensions, reference-image count/bytes, and combined response bytes.
- A provider receiving reference images must explicitly set `supports_reference_images = True`; otherwise the service rejects the request before provider invocation.
- The service does not automatically retry image generation, avoiding duplicate potentially billable requests.
- Character Studio passes reference bytes through this contract and stages validated output before explicit approval.
- Existing image-generation tests use a deterministic fake provider. They prove contract behavior, not real provider interoperability.
- Existing text adapters (including the OpenAI-compatible text provider) are not image adapters and must not be reused by assumption.

### Gaps to close in a concrete adapter

- Provider-specific authentication and request/response mapping.
- Request timeout and cancellation behavior.
- Concurrency/rate-limit behavior and safe error classification without automatic retry.
- Safe retrieval of generated image bytes when a provider returns remote URLs: HTTPS-only policy, redirect limits, host policy, timeout, declared and streamed byte limits, and no credential forwarding across redirects.
- Mapping of provider/model/usage metadata without persisting secrets or raw response bodies.
- Provider-specific dimension, aspect-ratio, output-count, and format constraints.
- Real reference-image conditioning behavior, if advertised.
- Operational evidence from a controlled real-provider run.

## M35.6.2 — Provider selection gate

Implementation must target a provider selected by the project owner. No provider is assumed and no credential is requested in repository code or committed to Git.

Provider candidates may include:
- An official hosted image API for direct image generation and editing.
- A hosted model gateway that exposes a documented image-generation API.
- A self-hosted endpoint (for example, a locally operated diffusion service) where the host controls model deployment and network access.

The selected provider must have a documented API, permitted account access, and a test environment/credential available to the host. The adapter must not scrape consumer websites, automate browser sessions, or use undocumented endpoints.

**Blocking input:** provider name/API, desired model, and confirmation that the host can supply its credential or local endpoint through environment/secret configuration. Do not put secret values in Git, issue comments, prompts, or project files.

## Adapter implementation requirements

1. Keep provider SDKs optional; the base package remains dependency-light.
2. Implement the existing `ImageGenerationProvider` protocol without changing the provider-neutral contract unless a separately reviewed contract gap is demonstrated.
3. Make reference-image support truthful and model-specific. If only some models support it, reject unsupported model/reference combinations before network invocation.
4. Enforce connect/read/overall timeouts and bounded concurrency in the adapter or host.
5. Disable automatic retries for generation and edit calls by default. Surface rate-limit and transient failures without silently resubmitting billable requests.
6. If image bytes are returned by URL, retrieve them server-side using strict HTTPS/redirect/host controls and streaming byte limits. Never expose provider URLs to the browser.
7. Validate the actual decoded image through the existing Creative/Studio validation path; never trust provider MIME headers or file extensions alone.
8. Redact credentials, authorization headers, prompts, character descriptions, provider response bodies, and remote URLs from logs and exception messages.
9. Add deterministic unit tests with a mocked HTTP transport, including malformed responses, oversized bodies, timeouts, redirects, authentication failures, rate limits, and reference-image payload mapping.
10. Add an opt-in integration test that runs only when the host explicitly supplies credentials/configuration. It must not run in ordinary CI or make an unapproved billable request.
11. Record provider/model, sanitized request correlation, elapsed time, outcome, returned format/dimensions, and reference-conditioning result without logging sensitive content.
12. Verify end-to-end through Character Studio: generate, preview, approve, confirm Creative association, then create and inspect a variation from the approved source.

## Test procedure and acceptance evidence

| Test | Procedure | Required finding |
|---|---|---|
| Adapter contract | Run provider-neutral contract tests against the adapter | Exact response types and metadata; no contract leakage |
| Request mapping | Mock provider transport and inspect outgoing request | Prompt, count, dimensions, model and optional settings mapped correctly |
| Authentication | Test missing/invalid credentials | Safe actionable error; no secret in logs/errors |
| Response parsing | Test JSON/base64/URL response variants actually documented by provider | Only supported response forms accepted |
| Remote retrieval | Simulate redirects, non-HTTPS URLs, slow streams and oversized bodies | Unsafe URLs rejected; byte/time bounds enforced |
| Reliability | Simulate timeout, 429, 5xx and malformed payload | No hidden generation retry; typed/sanitized failure |
| Reference conditioning | Send a known reference image and inspect mocked payload; then run one real variation | Capability declaration matches actual provider/model behavior |
| Creative handoff | Run a real candidate through Studio preview and approval | Decoded image accepted and Creative asset association persists |
| End-to-end | Generate, preview, approve, vary, restart Studio and inspect records | Proposal provenance persists; source bytes and approved asset remain valid |
| CI | Run complete supported Python matrix | Python 3.9–3.13 remain green; provider integration test remains opt-in |

## Findings from M35.6.1

- The provider-neutral integration point already exists and is appropriately separate from text generation.
- The current code is deliberately provider-agnostic; there is no concrete image provider adapter bundled.
- Existing tests are fake-provider tests. They cannot substantiate claims about authentication, provider payloads, actual image retrieval, model limits, or real reference conditioning.
- The existing OpenAI-compatible text adapter is not evidence of image API support.
- Provider choice is a genuine product/deployment decision. Implementing a guessed provider now would risk adding an unwanted dependency, unsupported model assumptions, and credentials/configuration the host cannot use.

## Benefits of the staged approach

- Preserves the stable provider-neutral API and dependency-light base install.
- Prevents false claims of provider interoperability based on mocks.
- Keeps billable requests explicit and avoids duplicate generation from automatic retries.
- Makes remote image retrieval, secrets, timeouts and concurrency first-class security requirements.
- Produces reproducible acceptance evidence for both text-to-image and reference-conditioned variation.

## Trade-offs and remaining limitations

- M35.6 cannot reach real-provider acceptance until the provider and host configuration are selected.
- The adapter's optional dependency and supported model matrix cannot be finalized before provider selection.
- Real-provider acceptance is environment-dependent and must be recorded separately from ordinary CI.
- Host scheduling/monitoring for the existing candidate-retention cleanup remains a deployment responsibility from M35.5.

## Phase exit criteria

- M35.6.1: repository inventory, adapter boundary, security requirements, test procedure and provider-selection gate documented.
- M35.6.2: selected provider adapter and deterministic mocked transport tests implemented.
- M35.6.3: opt-in real-provider smoke and reference-conditioning tests completed where supported.
- M35.6.4: Character Studio end-to-end acceptance, operational controls and Python 3.9–3.13 CI review completed.

PR #155 remains open and unmerged until the project owner explicitly decides otherwise.
