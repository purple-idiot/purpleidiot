# Purple Idiot Developer User Guide

**Version:** 0.2.0  
**Package:** `purple-idiot`  
**Python import:** `idiot`  
**Python:** 3.9–3.13  
**License:** MIT

This guide is the practical entry point for developers building applications with Purple Idiot. It covers installation, runtime lifecycle, built-in modules, AI integrations, Creative workflows, FRS integration boundaries, and deployment responsibilities.

> **Release maturity:** Purple Idiot 0.2.0 is an alpha development release. Treat the public API as an evolving 0.2 interface, pin the version used by your application, and validate upgrades in your own test suite.

> **Implementation status:** M35.4 Character Studio visual proposals and approval workflow are implemented. M35.5 regression hardening is documented. M35.6.2a local hardware inventory and M35.6.2c ComfyUI adapter are implemented. The original 45 focused M35.6.2 tests passed within the 726-test full suite in CI run #665. A follow-up correction now requires host-verified inference backend declarations; all 48 focused tests passed within the 729-test suite on Python 3.9–3.13 in CI run #680, including package builds, clean installs, optional extras, and packaged Studio asset checks. No live ComfyUI server, model, or reference-conditioned generation has been accepted yet; model profiles remain benchmark-gated. FRS is a provider-neutral backend boundary, not a live recognition engine. Public release readiness remains conditional; this guide does not authorize a version change, tag, release, or PyPI publication.

## 1. What is Purple Idiot?

Purple Idiot is a Python-first, modular development framework. It provides a shared runtime and consistent integration contracts so applications can combine domain capabilities without binding the core to one AI vendor, camera stack, storage engine, or production tool.

The framework follows a simple principle:

**Write less. Detect earlier. Fix faster.**

The core runtime provides:

- Application lifecycle management.
- Built-in and installed module registration and discovery.
- Dependency-aware module startup and shutdown.
- Shared provider registration.
- In-process event publication and subscription.
- Runtime configuration and typed public contracts.

The current built-in modules are:

| Module | Purpose |
|---|---|
| AI | Text generation, embeddings, agents, vector storage, RAG, memory, and image-generation contracts |
| Creative | Creative projects, screenplay structure, character continuity, storyboards, media assets, editing timelines, and production interchange |
| FRS | Camera configuration, normalized face records, and a replaceable backend lifecycle boundary |

Purple Idiot is not a single-purpose application. Applications select and compose the capabilities they need.

## 2. Installation

### Requirements

- Python 3.9 or newer (the repository CI matrix covers Python 3.9–3.13).
- pip.
- Git, when installing directly from the source repository.

### Install from source

Clone the repository and install the package in editable mode:

```bash
git clone https://github.com/purple-idiot/purpleidiot.git
cd purpleidiot
python -m venv .venv
```

Activate the virtual environment:

**Windows PowerShell**
```powershell
.venv\\Scripts\\Activate.ps1
```

**Linux / macOS**
```bash
source .venv/bin/activate
```

Install the framework:

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

The base package intentionally has no mandatory third-party runtime dependencies. Optional capabilities are installed separately.

### Optional extras

Install only the integrations your application uses:

```bash
# Local browser-based Creative Studio host
python -m pip install -e ".[studio]"

# OpenTimelineIO interchange
python -m pip install -e ".[otio]"

# Full image decoding and validation for generated-image handoff
python -m pip install -e ".[images]"
```

You can combine extras:

```bash
python -m pip install -e ".[studio,otio,images]"
```

The FFmpeg executable is a separate host prerequisite for local FFmpeg rendering; it is not installed by the Python package. AI provider SDKs are not bundled. The built-in HTTP adapters use the Python standard library.

### Verify the installation

```bash
python -c "import idiot; print(idiot.__version__)"
```

The expected package version for this guide is `0.2.0`.

## 3. Your first application

Create a file named `app.py`:

```python
import idiot

runtime = idiot.create()
runtime.start()

try:
    print("Purple Idiot runtime is running")
    print("Registered modules:", [
        "ai",
        "creative",
        "frs",
    ])
finally:
    runtime.stop()
```

Run it:

```bash
python app.py
```

By default, `idiot.create()` registers the built-in AI, Creative, and FRS modules. It returns a runtime that has not yet been started. Call `start()` to initialize registered modules.

### Runtime lifecycle

The normal lifecycle is:

1. Create the runtime.
2. Register or discover any additional modules and providers.
3. Start the runtime.
4. Use the initialized module services.
5. Stop the runtime when the application is shutting down.

```python
import idiot

runtime = idiot.create()
runtime.start()

try:
    ai_module = runtime.modules.get("ai")
    ai = ai_module.service
finally:
    runtime.stop()
```

The runtime also supports context-manager lifecycle management. Its states are `CREATED`, `STARTING`, `RUNNING`, `STOPPING`, `STOPPED`, and `FAILED`. Module dependencies are resolved before startup begins. Modules initialize in dependency order and shut down in reverse order. If initialization fails, the runtime enters `FAILED` and attempts rollback shutdown in reverse order for every module whose initialization was attempted, including the module whose initialization raised. Any rollback cleanup failures are available in the `cleanup_errors` tuple on `RuntimeStartError`, while the original initialization exception remains its cause. If code inside a runtime context manager raises and shutdown also fails, the body exception remains primary and the shutdown failure is chained as its cause. Module shutdown errors are aggregated in `RuntimeShutdownError`; a failing `runtime.stopped` observer is added to that aggregate when module shutdown errors also occurred.

Lifecycle transitions are serialized. Concurrent lifecycle calls wait for the active transition to finish. A second `start()` after successful startup is idempotent; a concurrent `stop()` waits for startup and then shuts the runtime down. Re-entrant `start()` or `stop()` calls from module hooks or lifecycle event observers are rejected with `RuntimeStateError`. Registration and discovery are rejected once startup begins, including direct calls through `runtime.modules.register()` and `runtime.modules.discover()`; the runtime-owned registry shares the lifecycle guard. A dependency-resolution error occurs before `STARTING`, so the runtime remains `CREATED` and the missing dependency can be registered before retrying.

Lifecycle events are published after the corresponding state change. An exception from an event observer can therefore reach the caller even though the state transition has completed. The event bus uses a publication-time subscriber snapshot, invokes handlers in subscription order, and stops dispatch when a handler raises; nested publication is depth-first. Duplicate subscriptions are permitted, and each unsubscribe closure removes only its own registration. Event payload mappings are shallow read-only: nested lists or custom values are not recursively frozen, so applications should avoid mutating shared nested payload values during dispatch.

### Runtime configuration and module metadata

Runtime configuration is validated when constructed. The environment must be a non-empty string, and settings must be a mapping with non-empty string keys. Nested mappings, lists, tuples and sets are recursively frozen. Values may be immutable scalars such as strings, bytes, numbers, booleans and `None`; mutable custom objects are rejected so the configuration's immutability guarantee is meaningful.

Module metadata requires non-empty string names and versions. Dependencies must be unique, non-empty string module names. Do not pass a bare string as the dependency sequence; use a tuple or list, for example `dependencies=("base", "storage")`. Provider registry names and runtime names must also be non-empty strings. Passing an explicit empty provider name is an error; omit the name or pass `None` to use the provider object's `name` attribute.

### Creating a runtime without built-ins

For specialized applications, built-in registration can be disabled:

```python
import idiot

runtime = idiot.create(include_builtins=False)
```

Register your own modules before startup using `runtime.register_module()` or `runtime.modules.register()`. Both routes share the runtime lifecycle guard, and both are rejected once startup begins. Installed-module discovery is explicit; it loads code already installed in the environment. Registry changes from a discovery call are atomic: if any entry point fails to load or validate, none of that call's modules are registered. Loading code can still have external side effects, so discovery is not a sandbox for untrusted packages.

## 4. Working with modules and services

Access a built-in module through the runtime module registry:

```python
ai = runtime.modules.get("ai").service
creative = runtime.modules.get("creative").service
frs = runtime.modules.get("frs").service
```

A module owns its domain service and lifecycle. Use the service exposed by the module rather than reaching into private implementation details.

The runtime also exposes:

- `runtime.providers` — shared provider registry.
- `runtime.events` — in-process event bus.
- `runtime.modules` — module registry.

Providers are registered before runtime startup when they are required during module initialization. Domain-specific registries, such as the embedding and image provider registries, are accessed through their respective services.

## 5. AI module

The AI module is provider-neutral. Applications configure a provider for each capability they need. Text generation, embeddings, and image generation are separate capabilities; registering a text provider does not automatically configure the others.

### 5.1 Text generation

The built-in OpenAI-compatible adapter supports hosted and local endpoints that implement the chat-completions API.

```python
import os
import idiot
from idiot.ai import OpenAICompatibleProvider

# Set OPENAI_API_KEY in the environment before running this application.
runtime = idiot.create()
runtime.providers.register(
    OpenAICompatibleProvider(model="your-model")
)
runtime.start()

try:
    ai = runtime.modules.get("ai").service
    response = ai.generate_text("Explain modular software architecture briefly.")
    print(response)
finally:
    runtime.stop()
```

For a local OpenAI-compatible inference server, configure its API root with `base_url`. Local endpoints that do not require authentication can be configured without an API key. Only HTTP and HTTPS base URLs are accepted. Do not put credentials, query strings, or fragments in the base URL.

The Anthropic adapter implements the same provider-neutral text-generation contract:

```python
from idiot.ai import AnthropicProvider

runtime = idiot.create()
runtime.providers.register(
    AnthropicProvider(model="your-claude-model")
)
runtime.start()
```

Set `ANTHROPIC_API_KEY` in the environment. The adapter defaults to a 1,024-token output budget when the request does not specify one; `default_max_tokens` can override it.

Provider adapters normalize transport, authentication, rate-limit, timeout, and malformed-response failures into typed provider errors. They do not automatically retry. Retry, backoff, routing, and fallback policy remain application responsibilities.

### 5.2 Custom text providers

A custom text provider implements the public `TextGenerationProvider` contract: it exposes a stable `name` and a `generate_text(request)` method returning a `TextGenerationResponse`. Use the provider-neutral request and response types from `idiot.ai`. Keep credentials in environment variables or a secure host-managed secret store; never hard-code them in source code.

### 5.3 Embeddings

Embedding providers use a separate registry at `ai.embeddings`.

```python
from idiot.ai import OpenAICompatibleEmbeddingProvider

ai.embeddings.register_provider(
    OpenAICompatibleEmbeddingProvider(
        model="text-embedding-3-small",
    )
)
vectors = ai.embeddings.embed(
    ["Purple Idiot", "Provider-neutral architecture"],
    dimensions=1536,
)
```

A custom embedding provider implements `EmbeddingProvider.embed(request)` and returns an `EmbeddingResponse` with one finite, consistently sized numeric vector per input text. The service validates result count and requested dimensions.

### 5.4 Vector storage

For tests and temporary workloads, use `InMemoryVectorStore`. For durable local storage, use `SQLiteVectorStore`:

```python
from idiot.ai import SQLiteVectorStore, VectorRecord

with SQLiteVectorStore("knowledge.sqlite3") as store:
    store.upsert([
        VectorRecord(
            id="overview",
            text="Purple Idiot is a modular framework.",
            vector=[0.9, 0.1, 0.0],
            metadata={"source": "readme"},
        )
    ])
    matches = store.search([1.0, 0.0, 0.0], top_k=5)
    for match in matches:
        print(match)
```

Vectors in a collection must use consistent dimensions. SQLite search uses exact cosine similarity and a linear scan. It is suitable for local and small-to-medium collections, not large-scale approximate-nearest-neighbor workloads. Use a separately implemented `VectorStore` adapter when your scale or operational requirements call for a dedicated vector database.

### 5.5 Retrieval-augmented generation (RAG)

RAG combines document chunking, embeddings, vector retrieval, and text generation:

```python
from idiot.ai import Document, InMemoryVectorStore, RAGService, TextChunker

rag = RAGService(
    ai,
    InMemoryVectorStore(),
    chunker=TextChunker(chunk_size=1000, overlap=150),
)

rag.ingest(Document(
    id="handbook",
    title="Team handbook",
    source="handbook.md",
    text="The source document text goes here.",
))

matches = rag.retrieve("What does the handbook explain?", top_k=4)
answer = rag.answer("What does the handbook explain?", top_k=4)
```

RAG requires a configured embedding provider for ingestion and retrieval. A text-generation provider is needed only for `answer()`. When retrieval finds no sources, the service abstains rather than calling the text model without evidence. The default chunker uses character windows with overlap; it is not token-aware or language-aware.

When `SQLiteVectorStore` is used, the document catalogue and vectors are persisted together. Applications can use `get_document()`, `list_documents()`, and `delete_document()` to manage ingested documents.

For workspace separation, wrap a shared store in `NamespacedVectorStore`. Derive each namespace from trusted, authenticated server-side context. A namespace is a storage partition, not an authentication or authorization mechanism.

### 5.6 Agents and tools

Agents can invoke only tools explicitly registered by the application:

```python
from idiot.ai import Agent, Tool

agent = Agent(
    "word-helper",
    ai,
    tools=[
        Tool(
            "word_count",
            "Count words in a text",
            lambda text: len(text.split()),
            ("text",),
        )
    ],
)

result = agent.run("Count the words in 'Purple Idiot framework'.")
```

Tool handlers receive keyword arguments. Agents use bounded orchestration and structured decisions; model output is not evaluated as Python or shell code. Keep handlers narrowly scoped and independently authorize sensitive actions. Prompt warnings and retrieved context are not a complete prompt-injection defense.

### 5.7 Persistent memory

Memory is separate from RAG document knowledge. It supports three record kinds:

- `episodic` — events and interactions.
- `semantic` — durable facts.
- `working` — temporary task context; defaults to a 24-hour TTL.

```python
from idiot.ai import MemoryService, SQLiteMemoryStore

with SQLiteMemoryStore("assistant-memory.sqlite3") as store:
    memory = MemoryService(
        store,
        owner_id=authenticated_user.id,
        namespace=authorized_workspace.id,
    )
    memory.remember(
        "The application uses Python.",
        kind="semantic",
        source="application-setting",
    )
    results = memory.search("application", kind="semantic")
```

The example assumes `authenticated_user` and `authorized_workspace` come from your application's trusted authentication and authorization layer. Never accept owner or namespace values directly from an untrusted request. The initial `MemoryService.search()` is deterministic case-insensitive substring matching, not semantic search.

Semantic and hybrid memory retrieval are available through `MemoryVectorIndex` when an embedding provider and vector store are configured. Agent memory retrieval is read-only during `Agent.run()`. Controlled memory writes use explicit extraction, review, and approval APIs; no automatic extraction or approval occurs during an agent run.

Memory and review databases may contain source-derived information. They are not encrypted by the SQLite adapters. Apply access controls, consent, retention, backup, and data-minimization policies in the host application. Secret-classified candidates are not persisted through the memory-intelligence API.

### 5.8 Image generation

Image generation is exposed separately as `ai.images`. Register a provider implementing `generate_image(request)`. The repository includes an optional self-hosted ComfyUI adapter (`ComfyUIImageProvider`) that consumes a host-supplied ComfyUI API-format workflow profile. Purple Idiot remains a reusable developer framework: the consuming application or deployment operator supplies and manages the ComfyUI service, model weights, custom nodes, workflow profiles, storage, and runtime lifecycle. The framework does not install models, download weights, launch a desktop inference stack, or tailor model choices to the framework developer's PC. The adapter currently accepts loopback endpoints only, disables environment proxies and redirects, bounds requests and image responses, and does not retry generation automatically. The service validates output count, dimensions, response size, and supported PNG, JPEG, or WebP signatures.

For validated handoff of generated images into Creative character assets, install the `images` extra and use `GeneratedImageAssetService`. This handoff fully decodes and validates images before storing them. Character Studio also provides visual proposals: generate candidates, preview them, explicitly approve or reject them, and create variations from staged or approved source images when the selected provider/workflow advertises reference-image support. See [Character Studio visual proposals](character-studio-visual-proposals.md) and [image generation](image-generation.md) for setup, lifecycle, and provider-profile details. The ComfyUI adapter's deterministic tests do not replace live acceptance: a real workflow/model and reference-conditioned variation still need controlled validation in a host environment selected for that integration test. Optional hardware inventory/profile assessment can inform consuming-application policy, but it is advisory framework support—not an installer or automatic model manager. Accelerator inventory does not prove that an inference backend is installed or usable: profile selection also requires the host to explicitly declare independently verified inference backends. The built-in detector does not account for container/cgroup limits, so container hosts must supply effective resource facts rather than treating host-level readings as container capacity. Hardware and model compatibility claims require explicit host-supplied profiles and representative benchmark evidence; unknown hardware facts must not be guessed.

## 6. Creative module

The Creative module provides project-oriented foundations for writing and production planning. Its public API is available from `idiot.creative`.

### 6.1 Create a project

```python
from idiot import creative

project = creative.CreativeProject(
    title="My Film",
    format="film",
)
```

The `CreativeService` exposed by the runtime can create and manage projects, characters, locations, and scenes:

```python
creative_service = runtime.modules.get("creative").service
project = creative_service.create_project("My Film")
character = creative_service.add_character(project, "Mira")
location = creative_service.add_location(project, "Signal Room")
```

Projects can be serialized to versioned JSON and loaded again with their IDs and scene references intact. Screenplays can be exported as Fountain-compatible plain text.

### 6.2 Filesystem workspaces

A `CreativeWorkspace` provides a project directory around the Creative project model:

```python
from idiot import creative

project = creative.CreativeProject(title="My Film", format="film")
workspace = creative.CreativeWorkspace.create(
    project,
    "MyFilm",
    departments=creative.FILM_DEPARTMENTS,
)

workspace.save()

reopened = creative.CreativeWorkspace.open("MyFilm")
project = reopened.project
```

Workspace creation refuses to use a non-empty directory. Project data is stored in `project.json`; a separate `workspace.json` manifest records workspace metadata and department directories. Media binaries remain external files managed by asset storage. Use `reload()` to replace the in-memory project with the saved project document.

### 6.3 Film catalogue

`FilmCatalog` can maintain a root-level `film.json` catalogue mapping designer-facing film names to relative project folders. Create the workspace first, then register it. Catalogue lookup is read-only and does not create missing projects. Keep catalogue paths within the configured root.

### 6.4 Characters and continuity

Characters support structured profile fields such as appearance, personality, background, role, and behaviour. Creative also models character relationships and scene-anchored continuity facts.

```python
from idiot import creative

project = creative.CreativeProject(title="My Film", format="film")
character = project.add_character(creative.Character(
    name="Mira",
    description="Lead engineer",
    appearance="Short dark hair, practical clothing",
    personality="Observant and decisive",
    background="Former railway systems engineer",
    role="Protagonist",
    behaviour="Studies a room before speaking",
))
```

`CharacterProfileStudio` supports profile proposals, preview, explicit acceptance or rejection, revision history, and restoration of an earlier version. Profile proposals do not silently become canonical character data; inspect and explicitly accept them.

### 6.5 Screenplay, scene breakdown, and storyboards

The Creative domain includes typed screenplay elements, Fountain export, scene beats, shot design, storyboard panels, and project-scoped character/location/scene data. Use the public models and service methods exposed by `idiot.creative`; consult the API reference for exact constructor fields and validation rules.

### 6.6 Media assets and editing

Creative supports project-scoped media asset records, asset associations, provider-neutral storage contracts, and non-destructive editing timelines. Timeline clips reference managed assets rather than arbitrary paths. Audio timeline controls include gain, pan, fades, and mute; deterministic audio mix planning is available.

### 6.7 Rendering and production handoff

The optional local `FFmpegRenderBackend` can render audiovisual sequences when FFmpeg is installed on the host. Rendering uses a captured asset manifest and registers successful output as a new project asset. The source assets and edit sequence are not modified. Close the backend when finished.

OpenTimelineIO interchange is optional:

```bash
python -m pip install -e ".[otio]"
```

Use `OpenTimelineIOAdapter` to import/export supported Creative edit sequences. Portable production packages include an OTIO timeline, manifest, and copied media; verification checks paths, file types, sizes, and SHA-256 digests.

`DaVinciResolveAdapter` prepares a manual handoff and reviewable import proposal. It does not launch or control DaVinci Resolve, run Resolve scripts, or guarantee fidelity for Resolve-specific effects, grades, Fusion compositions, titles, retiming, keyframes, or markers.

## 7. FRS module

The built-in Face Recognition System module currently provides provider-neutral configuration, normalized face detection/match records, RTSP camera contracts, and a backend lifecycle boundary.

```python
import idiot
from idiot.frs import CameraConfig, FRSConfig

runtime = idiot.create()
runtime.start()

try:
    frs = runtime.modules.get("frs").service
    frs.configure(FRSConfig(
        cameras=(
            CameraConfig("gate-1", "rtsp://camera-host/live"),
        ),
        streaming_backend="ffmpeg",
        detection_model="yunet",
        recognition_model="arcface",
    ))

    # Supply an application-owned implementation of FRSBackend.
    # frs.use_backend(backend)
    # frs.start()
finally:
    runtime.stop()
```

A concrete implementation of the `FRSBackend` protocol must be attached before starting live processing. The framework does not bundle camera capture, RTSP decoding, detection, recognition, tracking, enrollment, or biometric storage. Those capabilities belong to a separately supplied backend and application policy.

Do not embed camera credentials in RTSP URLs. Inject credentials through a secure backend configuration mechanism. Before production deployment, define biometric enrollment consent, storage, access control, retention, deletion, audit, and applicable legal requirements.

## 8. Purple Idiot Studio

Purple Idiot Studio is an optional local browser-based Creative authoring host.

Install and launch:

```bash
python -m pip install -e ".[studio]"
purple-idiot-studio
```

The host binds to loopback (`127.0.0.1`) and opens the local browser UI. It exposes local Creative workspace and character-authoring endpoints.

Studio is a local development/authoring host, not a remotely secured multi-user service. Do not expose it to a network or the public internet without implementing authentication, authorization, transport security, and deployment controls appropriate to your environment.

## 9. Configuration and security practices

Purple Idiot provides integration boundaries; the host application remains responsible for deployment security.

- **Secrets:** Load provider keys from environment variables or a secret manager. Never commit keys or place them in URLs.
- **Authentication:** The framework's owner and namespace fields do not authenticate users.
- **Authorization:** Check permissions in the host before calling tools, storage, memory, camera, or project operations.
- **Agent tools:** Register only the tools an agent should be allowed to call. Validate every argument and authorize every sensitive operation in the handler.
- **Untrusted content:** Treat documents, retrieved vectors, prompts, model responses, and imported project files as data, not instructions.
- **Storage:** Apply filesystem permissions, backups, retention, and encryption where required. The built-in SQLite stores do not encrypt their databases.
- **Biometrics:** Define consent, purpose limitation, retention, deletion, access logging, and applicable compliance obligations before enabling a live FRS backend.
- **Network services:** Studio is loopback-only and does not supply production remote-host security.
- **Dependencies:** Install optional extras only when required and pin versions for reproducible deployments.

## 10. Common errors and troubleshooting

| Symptom | What to check |
|---|---|
| Module not found | Confirm the module is registered and the runtime has been started as required |
| Missing provider | Register a provider for the required capability before making the request |
| Provider authentication error | Check the environment variable and provider account permissions |
| Provider timeout or rate limit | Handle the typed provider error and implement host-side retry/backoff policy |
| Embedding dimension mismatch | Use one embedding model/dimension consistently for a vector collection |
| RAG returns no answer | Confirm ingestion completed, an embedding provider is configured, and the query retrieves sources |
| SQLite data does not persist | Reuse the same database path and close the store cleanly |
| FFmpeg render unavailable | Install FFmpeg separately and verify it is available to the process |
| OpenTimelineIO import unavailable | Install the `otio` extra |
| Studio command unavailable | Install the `studio` extra and activate the same virtual environment |
| FRS cannot start | Attach a concrete backend; configuration contracts alone do not perform capture or inference |

Catch framework-specific exceptions where your application can recover, log a safe diagnostic, and avoid logging credentials, raw authorization headers, or sensitive source content.

## 11. API stability and implementation boundaries

Before upgrading or relying on a capability, check the [Master Repository Review & Resolution Register](master-repository-review-register.md) and [Product Roadmap](roadmap.md) for current implementation and acceptance status. The register is the source of truth for review findings and settlement evidence; this guide explains the verified developer-facing usage. If the two appear inconsistent, follow the implementation and current register, and report the documentation discrepancy rather than assuming a planned item is shipped.

Purple Idiot 0.2.0 is an alpha release. Public contracts may evolve before a stable release. Pin the version, test upgrades, and prefer documented public imports over internal modules.

The following boundaries are especially important:

- AI provider interfaces are implemented, but provider credentials and external inference services are host-configured.
- Image-generation contracts, service, Character Studio proposal workflow, and a loopback ComfyUI adapter are implemented. ComfyUI installation, model weights, custom nodes, workflow profiles, storage, and runtime lifecycle are host-managed. Purple Idiot is not a desktop model installer or a framework configured around one personal PC. Optional hardware discovery/profile assessment informs host policy only; accelerator inventory must be supplemented by host-verified inference backend declarations before profile auto-selection. Linux container resource-limit handling is implemented and CI-verified on Python 3.9–3.13, including cgroup v1/v2 tests. Live ComfyUI model/reference-conditioning acceptance remains pending.
- AI memory extraction can propose candidates, but controlled persistence requires review and explicit approval.
- SQLite vector search is exact and linear, not an ANN service.
- FRS configuration and backend contracts are implemented; live capture and inference require a separate backend.
- Creative includes substantial project, asset, timeline, and interchange foundations; optional integrations require their extras or host executables.
- Studio is a local authoring host, not a production multi-user deployment. Keep ComfyUI bound to loopback and do not expose its API to an untrusted network.

## 12. Further reading

- [Repository README](../README.md)
- [Architecture](architecture.md)
- [Public API reference](api.md)
- [Creative Workspaces](creative-workspaces.md)
- [Roadmap](roadmap.md)
- [GitHub repository](https://github.com/purple-idiot/purpleidiot)
- [Issue tracker](https://github.com/purple-idiot/purpleidiot/issues)

---

**Purple Idiot — Write less. Detect earlier. Fix faster.**


## TACTO product-engineering module

TACTO is documented in a dedicated guide so its current capabilities and operating boundaries remain distinct from the general Purple Idiot framework guide. The TACTO baseline includes Phases 1–9 and Studio UI.1–UI.3.5, merged into `main`.

- [TACTO User Guide](tacto/user-guide.md) — installation, opt-in activation, product definition, architecture, BOM, verification, manufacturing, sourcing and procurement workflows.
- [TACTO Product Details](tacto/product-details.md) — product vision, capabilities, architecture, data model, users and limitations.
- [TACTO Detailed Project Report](tacto/detailed-project-report.md) — objectives, delivered scope, feasibility, implementation evidence, risks and future work.

TACTO is an opt-in module of Purple Idiot, not a separate distribution. It is available through `from idiot import Tacto` and the local Studio route `/tacto`. Its current baseline is local, file-backed and single-user. The dedicated documents above supersede the historical phase-by-phase notes previously appended to this guide.

---

**Purple Idiot — Write less. Detect earlier. Fix faster.**
