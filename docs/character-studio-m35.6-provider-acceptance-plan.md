# M35.6 — Real Image Provider Adapter Integration and Operational Acceptance

Status: **M35.6.1 complete. M35.6.2 ComfyUI adapter and hardware inventory implemented. The original 45 focused tests passed within the 726-test suite in run #665. The follow-up host-verified inference-backend correction passed all 48 focused tests within the 729-test suite on Python 3.9–3.13 in CI run #680. Real ComfyUI/model/reference-conditioning and representative workflow benchmarks remain pending.**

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

### Runtime and hardware boundary

Purple Idiot is a reusable developer framework, not a model installer, desktop image-generation application, or product configured around the framework developer's personal PC. The framework must remain independent of any one workstation, GPU, operating system, model, or inference vendor.

ComfyUI is an optional self-hosted runtime integration. The consuming application or deployment operator supplies and manages the ComfyUI service, workflow profiles, model weights, custom nodes, storage, and lifecycle. Purple Idiot exposes a provider adapter and capability/compatibility contracts; it must not silently install models, launch a desktop stack, or assume ownership of the host machine.

Hardware discovery is a local, optional capability input for a consuming application or deployment policy. It is advisory inventory, not proof that a model or workflow will run. Purple Idiot must not transmit hardware inventory or device identifiers. Compatibility must be based on explicit profile requirements and benchmark evidence, not GPU name alone.

Therefore:
- Keep the image-provider contract and ComfyUI adapter independent of any specific device or model.
- Treat lightweight and quality profiles as host-supplied, versioned workflow/model configurations—not hardcoded framework product tiers.
- Allow a consuming application to use local capability facts and its own policy to recommend or select a profile; do not make the framework auto-install, auto-download, or silently load models.
- Do not claim a profile is compatible until its exact model revision, workflow, backend, dependencies, memory use, latency, output quality, and reference-conditioning behavior have been measured on representative host environments.
- Record OS, accelerator/backend, available memory, disk, and runtime details only when relevant and available; unknown values remain unknown rather than inferred.
- Verify each model's current licence and use restrictions before recommending or distributing it. Open weights do not automatically mean unrestricted use.

No particular personal workstation is a required acceptance target. Real-provider acceptance must use a controlled host environment selected for the integration test, and its configuration/results must be recorded as test-environment evidence—not as a framework-wide hardware requirement.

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


## Host-controlled hardware capability and model-profile policy

Purple Idiot is a developer framework. It does not prescribe the end user's PC as a product target and does not own model installation or desktop application lifecycle. A consuming application may run locally, remotely, in a container, or against a separately managed inference service.

The framework's optional hardware inventory and profile-assessment utilities provide structured facts and compatibility checks to the host. They are not an installer or autonomous deployment manager:
- Hardware discovery runs locally and reports only facts the platform can reliably expose.
- The consuming application/deployment operator decides whether to use those facts and how to present profile choices.
- Model/workflow profiles are supplied by the host and declare explicit requirements, model identity/revision, backend, and capabilities.
- Automatic selection is allowed only for profiles marked benchmark-validated by the host's evidence; unknown capability values fail closed.
- The framework does not download, install, launch, or silently switch model weights.
- Lightweight and quality are useful profile labels, but their concrete models and requirements remain host configuration, not framework-wide promises.
- Hardware reports must not include serials, UUIDs, device identifiers, or be uploaded by the framework.

Representative environment benchmarks are required before a host may mark a profile as validated. Record cold start, peak accelerator/system memory, generation latency, output dimensions/format, failure behavior, and reference-image conditioning where advertised. Test more than one environment class where practical; do not turn a single developer machine's result into a universal minimum.

## M35.6.2 implementation update — local hardware assessment

Implemented `idiot.ai.image_runtime` with standard-library local discovery and profile assessment:
- OS/release, architecture, CPU count, physical and currently available RAM where supported, selected data-path free disk.
- NVIDIA `nvidia-smi`, AMD `rocm-smi`, Intel `xpu-smi`, macOS `system_profiler`, and Windows PowerShell/WMI inventory probes. NVIDIA/AMD VRAM is accepted only from explicit byte/MiB fields; Intel/Apple VRAM remains unknown rather than inferred.
- Privacy-preserving report without serials/UUIDs/device identifiers.
- Configurable model/workflow profile requirements and fail-closed compatibility assessment.
- Automatic selection only for benchmark-validated profiles explicitly enabled for selection; otherwise selection returns no profile.
- The model candidates remain FLUX.1 Schnell (lightweight) and Qwen-Image (quality), but exact workflow requirements are deliberately not guessed.
- Hardware inventory recognises NVIDIA CUDA, AMD ROCm, Intel XPU and Apple Metal display devices where local tools are available. Inventory does not certify runtime/model compatibility; CPU performance and all model workflows still require benchmarks.
- 25 focused hardware/profile tests passed as part of the 726-test full suite in CI run #665. A later follow-up adds explicit inference-backend verification tests; see M35.6.2d.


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
- Added 20 deterministic fake-transport tests covering request mapping, upload/reference binding, polling, output retrieval, unsafe descriptors, timeout interruption, response bounds, no-redirect policy, and hardware-selected registration. Together with 25 hardware/profile tests, all 45 focused tests executed and passed in the 726-test full suite and Python 3.9–3.13 matrix in CI run #665.
- No ComfyUI installation, model weights, custom nodes, credentials, or live server were added or run. Live model and reference-conditioning acceptance remains pending.

The adapter follows the current ComfyUI server routes and API-format workflow example. The first release deliberately rejects non-loopback ComfyUI endpoints.

## M35.6.2d — Host-verified inference backend requirement

### Finding

The first profile assessor compared `ImageModelProfile.backend` directly with accelerator inventory labels. For example, `nvidia-smi` can identify an NVIDIA GPU and label its inventory family `cuda`, but that does not prove the CUDA runtime or the selected inference stack is installed, initialized, or usable. The earlier documentation warned about this distinction, but the selection gate did not enforce it.

### Correction

- Added `HardwareCapabilities.verified_inference_backends`, an explicit host-supplied declaration of inference backends independently verified by the consuming application/deployment environment.
- Profile assessment now requires the requested backend to appear in that declaration as well as satisfying resource and accelerator inventory requirements. CPU profiles also require an explicit `cpu` declaration.
- `detect_hardware()` remains an inventory function and deliberately does not claim to verify inference runtimes. A host may combine its inventory with a separately verified backend declaration.
- The ComfyUI registration helper evaluates the supplied host capability record; it does not run hardware detection or infer the ComfyUI server's capabilities itself.
- Direct `ai.images.register_provider(ComfyUIImageProvider(...))` remains supported without a hardware inventory or profile-selection step.
- Added regression tests proving a detected GPU alone cannot qualify a profile, verified backend names are normalized/validated, and ComfyUI can be registered directly without hardware discovery.

### Test procedure executed

1. Construct a capability record with sufficient RAM/disk and an NVIDIA accelerator inventory entry, but no verified inference backend; assess a CUDA profile and require rejection.
2. Add an explicit host-verified `cuda` declaration and confirm that the otherwise compatible profile becomes eligible.
3. Verify CPU profiles also require an explicit `cpu` declaration and do not require a GPU inventory entry.
4. Verify backend declarations are normalized and reject blank or duplicate names.
5. Register a `ComfyUIImageProvider` directly through `AIService.images.register_provider()` and confirm registration succeeds without hardware discovery.
6. Execute the complete repository unit suite and package checks across Python 3.9–3.13; inspect all five matrix jobs and the focused test log.

### Findings, benefits, and trade-offs

- Finding: a GPU inventory label is not proof of a usable inference runtime; the old selector could overstate compatibility.
- Fix: profile selection now fails closed unless the host explicitly declares the required inference backend as verified.
- Benefit: keeps device inventory, runtime availability, and host policy as separate concepts.
- Benefit: provider registration remains independent; applications that already know which provider/runtime they want can register it directly.
- Trade-off: `detect_hardware()` alone will not auto-select GPU or CPU profiles. The consuming application must independently verify its runtime and supply that declaration.
- Trade-off: the framework does not automatically verify a remote ComfyUI server's runtime or account for container/cgroup resource limits. Those remain host responsibilities and documented follow-ups.

### Test scope and status

- Hardware/profile tests: 27 defined (25 previously passed in run #665; 2 added in this correction).
- ComfyUI adapter tests: 21 defined (20 previously passed in run #665; 1 added in this correction).
- Total focused tests now defined: 48. Fresh full-suite and Python 3.9–3.13 CI execution is pending; do not claim the three new tests or the updated selection gate have passed until that run completes.

### Remaining limitations

- The built-in local inventory does not read container/cgroup CPU and memory limits; host capability declarations must reflect the actual inference host and its effective resource limits. This requires a separate portability follow-up before container resource assessment is considered authoritative.
- The ComfyUI adapter intentionally accepts loopback endpoints only in this release. Remote/container-network endpoints and authenticated non-loopback deployments require a separate transport/security design and review; do not bypass the restriction.
- No live ComfyUI server/model, model benchmark, or real reference-conditioned generation has been accepted by this code-level correction.


## Follow-up: container-aware resource discovery (M35.6.3)

The framework's local hardware inventory now caps Linux host RAM and CPU counts by visible cgroup v2 limits, or conventional cgroup v1 memory/CPU controller limits. It reads process membership from `/proc/self/cgroup`, accounts for memory current usage, CPU quota, and available cpuset restrictions, and leaves unlimited or unreadable values unknown. This is advisory host inventory only; it does not install, launch, or configure models.

The current implementation supports common cgroup mount layouts, not arbitrary mount roots discovered through mountinfo. Disk capacity remains tied to the explicitly selected data path; disk quotas, swap, and ancestor-controller aggregation are not claimed. Unit tests cover synthetic v1/v2 control files and are awaiting CI confirmation. Live ComfyUI/model acceptance remains a separate host-side activity.
