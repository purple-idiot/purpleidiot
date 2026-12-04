# M35.6 — Real Image Provider Adapter Integration and Operational Acceptance

Status: **M35.6.1 complete — repository inventory recorded. Self-hosted ComfyUI selected as the runtime. M35.6.2 adapter design approved; implementation and model/hardware acceptance remain in progress.**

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

## M35.6.2 — Selected runtime: self-hosted ComfyUI

The project owner selected self-hosting. ComfyUI is the local inference runtime and workflow executor; it is not a hosted provider and does not require Purple Idiot to depend on a remote image API.

The adapter will implement the existing `ImageGenerationProvider` contract and communicate with a configured ComfyUI server using its documented local HTTP/WebSocket API:

- `POST /prompt` to validate and queue a workflow.
- `GET /history/{prompt_id}` to inspect completion and outputs.
- `GET /view` to retrieve generated image bytes from the server.
- `POST /upload/image` to stage reference images for image-conditioned workflows.
- `/ws` for execution progress where useful; history remains the recoverable completion source.

The adapter will use named, versioned workflow templates rather than constructing arbitrary ComfyUI graphs from user input. A workflow profile declares model identity, supported options, and whether it truly supports reference-image conditioning. The adapter advertises `supports_reference_images = True` only when the selected workflow profile has a tested reference-image path.

ComfyUI remains a separate process/service. Its endpoint is configured by the host, defaults to loopback, and must not be exposed to an untrusted network. No model weights, custom nodes, ComfyUI installation, or generated images are committed to the Purple Idiot repository.

### Model and hardware gate

The previously shared local desktop configuration is a GTX 1650 with 4 GB VRAM and 16 GB system RAM. That is not a sensible target for the full 20B Qwen-Image workflow, especially for reference-conditioned editing. The official Qwen-Image card identifies the original model as a 20B parameter model; its public reference pipeline is CUDA-oriented. A successful text-to-image run on a heavily quantized/offloaded community workflow would not prove that Studio variations work on this machine.

Therefore:
- Do not promise native Qwen-Image performance on the current 4 GB GPU.
- Do not download a large model until the exact model/workflow and storage/RAM requirements are selected.
- Build the ComfyUI adapter independently of any single model.
- Establish a low-VRAM smoke-test workflow separately from the quality/reference-conditioning target.
- For production-quality reference-conditioned generation, evaluate a machine with materially more VRAM and system RAM; record actual measurements rather than inventing a minimum.
- Verify each model's current licence and use restrictions before bundling or recommending it. Open weights do not automatically mean unrestricted use.

**Remaining deployment input:** select the machine that will host ComfyUI and provide its actual GPU/VRAM, system RAM, OS, and free disk capacity before model installation. No API secret is required for the local runtime.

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


## Self-hosted ComfyUI design decision

- Runtime: ComfyUI, self-hosted.
- Purple Idiot adapter: `ComfyUIImageProvider`, implementing the existing image-provider protocol.
- Workflow selection: named/versioned JSON workflow profiles supplied by the host; no arbitrary workflow graph accepted from browser/API input.
- Reference conditioning: capability is declared per workflow profile and tested, not inferred from ComfyUI being installed.
- Network boundary: local loopback by default; explicit host configuration required for any non-loopback deployment, with authentication/firewall review.
- Lifecycle: upload verified references, submit workflow, track prompt ID, retrieve output using the ComfyUI view route, validate bytes through the existing Studio/Creative pipeline.
- Reliability: finite overall deadline, bounded concurrent queue submissions, explicit interrupt on timeout where supported, no automatic generation retries.
- Security: constrain output retrieval to the ComfyUI server's own returned image descriptors; reject arbitrary URLs and filesystem paths; cap downloads while streaming; never pass ComfyUI output paths to the browser.


## End-user hardware-aware model selection

The deployment target is the **end user's PC**, not the developer's workstation. Purple Idiot must inspect the machine on which its local ComfyUI runtime is installed and choose a compatible model profile there.

The product will support two model profiles:

1. **Lightweight profile** — intended for lower-resource PCs; prioritizes reliable generation, lower memory use, and acceptable latency.
2. **Quality profile** — intended for higher-resource PCs; prioritizes image quality, editing capability, and reference-conditioned character consistency.

At installation/first launch, a hardware-capability check records OS, accelerator/vendor, available VRAM (where detectable), system RAM, free disk, and relevant runtime/backend support. A compatibility policy selects one profile; it must not assume that a GPU exists or infer compatibility from GPU name alone. The user may inspect the recommendation and explicitly override it only when the profile's documented requirements are met.

Only the selected model is installed/loaded by default. The other profile remains available as an optional switch/download. If no GPU profile qualifies, the installer must report the limitation and offer a supported CPU/low-resource path only if that workflow has been tested; it must not silently attempt a model that will exhaust memory.

Model names and exact minimum requirements are intentionally not frozen in this architecture decision. They will be selected through repeatable benchmarks on representative end-user hardware, including cold start, peak VRAM/RAM, generation latency, output dimensions, and reference-image conditioning. The two profiles must each have a pinned model revision, ComfyUI workflow, licence/use review, and automated compatibility smoke test.

Hardware detection is advisory and privacy-preserving: run locally, do not upload hardware inventory, and do not fingerprint or transmit device identifiers. Provide a clear diagnostic report users can copy/export voluntarily.


## M35.6.2 implementation update — local hardware assessment

Implemented `idiot.ai.image_runtime` with standard-library local discovery and profile assessment:
- OS/release, architecture, CPU count, physical and currently available RAM where supported, selected data-path free disk.
- NVIDIA `nvidia-smi`, AMD `rocm-smi`, Intel `xpu-smi`, macOS `system_profiler`, and Windows PowerShell/WMI inventory probes. NVIDIA/AMD VRAM is accepted only from explicit byte/MiB fields; Intel/Apple VRAM remains unknown rather than inferred.
- Privacy-preserving report without serials/UUIDs/device identifiers.
- Configurable model/workflow profile requirements and fail-closed compatibility assessment.
- Automatic selection only for benchmark-validated profiles explicitly enabled for selection; otherwise selection returns no profile.
- The model candidates remain FLUX.1 Schnell (lightweight) and Qwen-Image (quality), but exact workflow requirements are deliberately not guessed.
- Hardware inventory recognises NVIDIA CUDA, AMD ROCm, Intel XPU and Apple Metal display devices where local tools are available. Inventory does not certify runtime/model compatibility; CPU performance and all model workflows still require benchmarks.
- 25 focused hardware/profile tests are defined. Full repository CI must execute them before this slice is considered validated.


## M35.6.2a — Cross-vendor hardware inventory extension

- Added best-effort AMD, Intel and macOS GPU inventory alongside NVIDIA detection.
- AMD VRAM is populated only from explicit byte-valued ROCm-SMI fields; Intel XPU and Apple Metal records retain unknown memory values.
- macOS unified memory is not represented as dedicated VRAM.
- Vendor tools are optional. Fixed command arguments, no shell, finite timeouts, bounded stdout and sanitized warnings are used.
- Parser tests cover known JSON examples, malformed payloads, duplicate Intel device names, missing memory units, and Apple/AMD vendor identification.
- This is device inventory, not backend support certification. Model selection remains dependent on benchmarked profile requirements and measured ComfyUI workflow compatibility.

- Windows display inventory uses a fixed PowerShell/WMI query and ignores the unreliable/truncated `AdapterRAM` field. It reports names/vendors only under an inventory-only backend, not a claimed inference backend.


## M35.6.2c — ComfyUI adapter implementation

Implemented `idiot.ai.comfyui_provider`:
- A named, immutable ComfyUI API workflow profile with explicit prompt, negative prompt, dimensions, batch-count, output-node, and reference-image bindings.
- A synchronous adapter implementing `ImageGenerationProvider`, with dependency-free HTTP transport.
- Loopback-only endpoint validation, redirects disabled, environment proxies bypassed for loopback traffic, fixed API paths, safe output descriptor checks, image-signature validation, JSON/image byte bounds, finite request/overall timeouts, bounded concurrency, targeted timeout interruption, and no automatic retry.
- Optional reference-image upload to ComfyUI's input area, mapped only to declared LoadImage nodes. Uploaded reference inputs persist in ComfyUI; host/operator cleanup is required.
- A hardware-selection registration helper that selects only a benchmark-validated profile and requires exact profile/model/backend/reference-capability agreement before provider registration.
- Added 20 deterministic fake-transport tests covering request mapping, upload/reference binding, polling, output retrieval, unsafe descriptors, timeout interruption, response bounds, no-redirect policy, and hardware-selected registration. Together with 25 hardware/profile tests, 45 focused tests are now present; execution and full CI validation remain pending.
- No ComfyUI installation, model weights, custom nodes, credentials, or live server were added or run. Live model and reference-conditioning acceptance remains pending.

The adapter follows the current ComfyUI server routes and API-format workflow example. The first release deliberately rejects non-loopback ComfyUI endpoints.
