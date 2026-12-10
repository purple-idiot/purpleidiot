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


### TACTO product-definition workspace (Phase 2)

TACTO now provides a first product-definition workflow. It remains opt-in and does not change the default module set.

```python
from pathlib import Path
from idiot import Tacto, create

runtime = create()
runtime.register_module(Tacto())
runtime.start()

try:
    tacto = runtime.modules.get("tacto").service
    workspace = tacto.create_workspace(Path("IRA-Miles"))
    product = tacto.create_product("IRA Miles", "smartphone", family="IRA", description="Foldable mobile computing device")
    product.add_requirement(tacto.create_requirement("Battery endurance", "The device shall provide at least 12 hours of mixed use.", category="performance", priority="high", verification_method="test"))
    product.add_specification(tacto.create_specification("battery_capacity", 15000, unit="mAh", category="power"))
    tacto.save_product(workspace, product)
finally:
    runtime.stop()
```

The workspace stores a versioned workspace manifest and one JSON document per product under products/. Product records have stable opaque IDs, typed requirement categories/priorities/statuses, scalar specifications with units, and revision history entries for supported mutations. Product JSON uses schema version 1. Workspace creation refuses a non-empty destination. The local workspace has no database or mandatory third-party dependency.

**Current boundary:** Phase 2 introduced product identity, requirements, specifications, local persistence, and revision history. Phases 3–9 now add architecture, BOM, verification planning and operator-reported runs/evidence, lifecycle gates, manufacturing planning, NCR/CAPA, and engineering change control. TACTO records metadata and references; it does not edit CAD/EDA files, run physical tests, certify products, or control factories.


### TACTO hardware and software architecture (Phase 3)

A product can now contain named subsystems and architecture components. Components are classified as hardware or software and belong to a known subsystem. Both subsystem and component records can reference existing product requirement IDs, allowing architecture-to-requirement traceability.

```python
display = tacto.create_subsystem("Display", "display", requirement_ids=(requirement.requirement_id,))
product.add_subsystem(display)
product.add_architecture_component(tacto.create_architecture_component(
    "Flexible AMOLED panel", "hardware", "display_panel", display.subsystem_id,
    manufacturer="Panel supplier", part_number="supplier-part-number",
    interfaces=("MIPI-DSI",), requirement_ids=(requirement.requirement_id,),
    attributes={"size_inch": 8.0, "refresh_rate_hz": 60},
))
product.add_architecture_component(tacto.create_architecture_component(
    "Display driver", "software", "kernel_driver", display.subsystem_id,
    version="0.1.0", interfaces=("DRM/KMS",),
    requirement_ids=(requirement.requirement_id,),
))
tacto.save_product(workspace, product)
```

Subsystem categories include compute, display, power, battery, RF, camera, audio, sensors, mechanical, thermal, connectivity, security, software, firmware and user interface. Architecture components retain manufacturer/part-number/version metadata, interfaces, requirement references and JSON-scalar attributes. Each addition creates a product revision. References to unknown requirements or subsystems are rejected.

**Current boundary:** These are architecture records, not CAD/EDA designs or electrical schematics. TACTO does not verify pin compatibility, signal integrity, RF performance, thermal behavior, driver compatibility or physical feasibility. Those require later validation models and external engineering tools.



### TACTO component and BOM management (Phase 4)

The product model supports a structured bill of materials. Each BOM item references an existing hardware/software architecture component, carries a positive quantity and unit, optional reference designators, lifecycle status and notes, and can record multiple supplier sources. Supplier records may include supplier part number, lifecycle status, unit cost, three-letter uppercase currency code and lead time. Alternate BOM item references are validated against the product's BOM.

Example: create a `BOMSupplier` for an approved distributor, then create a `BOMItem` using the `component_id` of an architecture component already attached to the product. Add it with `product.add_bom_item(item, change_summary="...")` and save through the existing workspace.

```python
supplier = tacto.create_bom_supplier(
    "Approved distributor", supplier_part_number="DIST-123",
    unit_cost=4.25, currency="INR", lead_time_days=14,
)
item = tacto.create_bom_item(
    component.component_id, quantity=2, unit="each",
    supplier_sources=(supplier,), reference_designators=("U1",),
)
product.add_bom_item(item, change_summary="Add controller sourcing")
tacto.save_product(workspace, product)
```

Supplier sources must be supplied as an iterable of supplier records, not a string. Alternate references must point to another known BOM item; self-references are rejected even if the mutable item record is changed after construction. A rejected BOM addition leaves the product BOM and its BOM revision history unchanged.

BOM changes receive their own sequential BOM revision history and also increment the product revision. Batch addition supports alternate references between items in the same batch. Validation rejects unknown architecture components or alternate IDs, duplicate item IDs and reference designators, invalid quantities, invalid lifecycle values, and malformed or negative/non-finite supplier costs. BOM data is included in the existing version-1 product JSON and persists through the local workspace.

**Current boundary:** This phase records engineering BOM and supplier source metadata. It does not query live supplier inventory or pricing, place orders, calculate landed cost, manage purchasing approvals, or synchronize with ERP/MRP systems. Currency codes are format-validated, not checked against a live currency registry.


### TACTO verification planning (Phase 5)

Phase 5 adds verification cases as planned engineering records. A case defines its verification method, objective, linked requirements and optional subsystem/component/BOM references, ordered procedure steps, and acceptance criteria.

```python
case = tacto.create_verification_case(
    "Battery endurance bench test",
    "test",
    "Confirm the battery endurance requirement.",
    requirement_ids=(requirement.requirement_id,),
    subsystem_ids=(power.subsystem_id,),
    component_ids=(battery_controller.component_id,),
    bom_item_ids=(battery_bom_item.bom_item_id,),
    procedure_steps=(
        "Charge the battery fully.",
        "Run the agreed mixed-use profile.",
        "Record elapsed runtime.",
    ),
    acceptance_criteria=("Measured runtime is at least 12 hours.",),
)
product.add_verification_case(case, change_summary="Plan battery endurance verification")
tacto.save_product(workspace, product)
```

Supported methods are test, analysis, inspection, and demonstration. Each case must reference at least one known requirement and define at least one procedure step and acceptance criterion. Optional subsystem, architecture-component and BOM references are checked against the same product. If a requirement declares a verification method, a case linked to it must use that method; requirements with method `not_set` can be planned using any supported method. Batch additions are validated before mutation and create one verification-plan revision.

**Current boundary:** These records define intended verification only. They do not execute tests or analysis, collect measurements, attach evidence, set a requirement to verified, create defects, or certify a product. Operator-reported execution runs, results and evidence are implemented in Phase 6. Legacy product JSON without verification fields remains loadable.


### TACTO verification execution records (Phase 6)

Phase 6 adds append-only verification run records linked to a planned verification case and the plan revision used. Each run records an outcome (passed, failed, blocked, inconclusive, or not_run), expected and actual results, the operator, execution environment, notes, and optional evidence references.

```python
evidence = tacto.create_verification_evidence(
    "Battery bench log",
    "artifacts/battery-run-001.log",
    evidence_type="log",
    checksum_sha256="a" * 64,
)
run = tacto.create_verification_run(
    case.verification_case_id,
    "failed",
    "Measured runtime is at least 12 hours.",
    "Measured runtime was 10.5 hours.",
    "operator-001",
    product.current_verification_revision,
    environment="Bench A / ambient 23 C",
    notes="Run stopped after the agreed discharge profile.",
    evidence=(evidence,),
)
product.add_verification_run(run)
tacto.save_product(workspace, product)
```

Evidence records are references to externally stored files or artifacts. TACTO stores the label, URI/path, evidence type, and optional SHA-256 string; it does not copy, open, inspect, or verify the referenced bytes. Run records preserve repeated attempts so a later pass does not erase an earlier failure. Each run must reference an existing verification case and a known plan revision.

**Current boundary:** These are operator-supplied execution records, not a test runner or instrument integration. TACTO does not execute procedures, collect measurements, validate evidence contents/checksums, authenticate the named operator, change requirement status to verified, create defects, or certify a product. A recorded outcome is not independent proof that the physical test occurred or passed.


### TACTO product lifecycle gates (Phase 7)

Phase 7 adds lifecycle gate definitions and append-only review decisions for the product-development stages Concept, Feasibility, EVT, DVT, PVT, and MP. Each gate has separately identified entry and exit criteria. Criteria can be required or optional. A review records the decision, reviewer, rationale, criteria assessed as met, and references to verification runs and evidence already recorded in the product.

~~~python
concept_entry = tacto.create_lifecycle_criterion(
    "Product brief and target market approved", "entry"
)
concept_exit = tacto.create_lifecycle_criterion(
    "Initial feasibility risks reviewed", "exit"
)
concept_gate = tacto.create_lifecycle_gate(
    "concept",
    "Concept review",
    entry_criteria=(concept_entry,),
    exit_criteria=(concept_exit,),
)
product.add_lifecycle_gate(concept_gate)

review = tacto.create_lifecycle_gate_review(
    concept_gate.gate_id,
    "approved",
    "reviewer-001",
    "Required concept criteria have been met.",
    met_criterion_ids=(
        concept_entry.criterion_id,
        concept_exit.criterion_id,
    ),
    verification_run_ids=(run.run_id,),
    evidence_ids=(evidence.evidence_id,),
)
product.add_lifecycle_gate_review(review)
tacto.save_product(workspace, product)
~~~

Supported decisions are approved, rejected, conditional, and blocked. An approval is rejected unless every required entry and exit criterion is recorded as met. Approvals must follow the defined stage order: Concept → Feasibility → EVT → DVT → PVT → MP. Once approved, a gate is final and cannot be reviewed again through this API. Rejected, conditional, and blocked gates can receive a later review. Review references to verification runs and evidence are validated against records already present in the same product.

Gate definitions and reviews are serialized in the existing schema-version-1 product document. Existing documents without lifecycle gate fields remain loadable. Gate creation and review decisions append product revisions; review history is retained rather than overwritten.

**Current boundary:** TACTO records criteria and human-supplied decisions. It does not infer that criteria are satisfied, authenticate reviewers, enforce organizational separation of duties, approve a real engineering program, change product status automatically, authorize purchasing or production, control EVT/DVT/PVT activities, or certify a product. Evidence references are validated against TACTO records, but referenced bytes are not independently inspected. Lifecycle gate approval is a recorded decision, not regulatory or manufacturing authorization.


### TACTO manufacturing planning records (Phase 8)

Phase 8 adds product-linked manufacturing planning metadata:

- DFM/DFA assessments record a finding, recommendation, severity, disposition, and affected architecture components or BOM items.
- Manufacturing operations define an ordered process sequence, work centre, description, and relevant BOM items.
- Work instructions are versioned per operation, include ordered steps, and may reference an externally stored controlled document.
- Tooling records describe tools, fixtures, gauges, molds, and test equipment, with identifiers, revisions, status, and optional external references.
- Pilot lots record a lot number, quantity, product revision, BOM revision, status, outcome, and notes.
- Production-readiness reviews record human decisions, required/optional criteria, criteria marked as met, and references to assessments, pilot lots, and tooling.

```python
assessment = tacto.create_manufacturing_assessment(
    "dfm",
    "Connector access",
    "The connector is difficult to reach during enclosure assembly.",
    "Move the connector to the board edge.",
    severity="high",
    disposition="mitigated",
    component_ids=(controller.component_id,),
    bom_item_ids=(controller_bom_item.bom_item_id,),
)
product.add_manufacturing_assessment(assessment)

operation = tacto.create_manufacturing_operation(
    10, "PCB assembly", "SMT line",
    bom_item_ids=(controller_bom_item.bom_item_id,),
)
product.add_manufacturing_operation(operation)
instruction = tacto.create_work_instruction(
    operation.operation_id,
    "PCB assembly work instruction",
    1,
    ("Load the PCB", "Place components", "Inspect solder joints"),
    document_uri="controlled-docs/wi-pcb-001.pdf",
    status="released",
)
product.add_work_instruction(instruction)

fixture = tacto.create_tooling_record(
    "Assembly alignment fixture", "fixture", "FIX-001",
    revision="A", status="available",
)
product.add_tooling_record(fixture)

lot = tacto.create_pilot_lot(
    "PILOT-001", 10, product.current_revision,
    product.current_bom_revision,
    status="completed",
    outcome="Pilot build reviewed; deviations recorded separately.",
)
product.add_pilot_lot(lot)

criterion = tacto.create_manufacturing_readiness_criterion(
    "Pilot build and process documentation reviewed"
)
review = tacto.create_production_readiness_review(
    "approved",
    "reviewer-001",
    "Required readiness checks were reviewed and accepted.",
    criteria=(criterion,),
    met_criterion_ids=(criterion.criterion_id,),
    assessment_ids=(assessment.assessment_id,),
    pilot_lot_ids=(lot.lot_id,),
    tooling_ids=(fixture.tooling_id,),
)
product.add_production_readiness_review(review)
tacto.save_product(workspace, product)
```

A production-readiness approval requires at least one criterion, all required criteria marked as met, and no open critical DFM/DFA finding anywhere in the product. Pilot lots must reference existing product and BOM revisions. Work-instruction revisions are unique per operation. Records are serialized in the existing schema-version-1 product document; older product documents without manufacturing fields remain loadable.

**Current boundary:** These records support planning and human review only. TACTO does not author CAD/EDA, calculate factory process capability, execute work instructions, schedule work centres, control tooling or machinery, track inventory, manage suppliers, run production, verify actual pilot-lot quantities/outcomes, or authorize mass production. Work-instruction and tooling URIs are external references, not managed files. A recorded readiness approval is not a regulatory certification or factory release.

### TACTO quality and engineering change control — Phase 9

Phase 9 adds the following records to each product aggregate:

- **NonconformanceReport (NCR):** severity, source, status, containment and resolution details, owner, and optional links to requirements, architecture components, and BOM items. A closed NCR requires a resolution.
- **CAPARecord:** one or more NCR references, root cause, corrective and preventive actions, owner, status, and an effectiveness check. Closure requires an effectiveness check.
- **ChangeImpact:** a human-authored impact statement and required action for a product-engineering domain, with optional affected-record IDs.
- **EngineeringChangeRequest:** reason, requester, cross-domain impact analysis, and optional references to requirements, components, BOM items, verification cases, and manufacturing operations. Only submitted requests can receive a one-time approved/rejected decision with reviewer and rationale.
- **EngineeringChangeOrder:** an implementation record linked to an approved request, with implementer, status, and verification-run references.

The product aggregate validates all cross-references and record identifiers before mutation. Records are included in the existing JSON workspace document; older schema-version-1 product documents without Phase 9 fields remain loadable. Change orders cannot be created against unapproved requests.

**Scope boundary:** These are quality and engineering workflow records, not a QMS certification, automated root-cause engine, supplier corrective-action portal, electronic-signature system, or regulatory approval. TACTO does not authenticate reviewer identities, independently verify containment or effectiveness, execute changes in CAD/EDA, run verification tests, or authorize production. Those actions remain with the responsible host systems and human reviewers.


### TACTO Studio architecture authoring — UI.2-A

Open **TACTO** from the local Studio home screen, select a product, and choose **Architecture** in the module navigation. The Architecture page now supports creating both subsystem records and architecture components.

1. Add a subsystem with a name, supported category, optional description, and any product requirements it supports. The requirement selector allows multiple references.
2. Add a component with its name, hardware/software discipline, component type, parent subsystem, optional manufacturer/part number/version, interface names, and requirement traceability.
3. The component's parent subsystem is selected from the current product's subsystem records. The component form stays disabled until at least one subsystem exists.
4. After saving, the architecture lists and product revision indicator refresh. The records are saved through the existing local TACTO JSON workspace.

The corresponding local Studio API endpoints are:

- `POST /api/tacto/products/{product_id}/subsystems`
- `POST /api/tacto/products/{product_id}/architecture-components`

Both endpoints use the existing TACTO domain validators. Unknown requirement or subsystem references return a controlled HTTP 400 response and are not persisted. Creating a subsystem or component appends product revision history.

**Current boundary:** UI.2-A supports creation and traceability, not editing/deleting existing records, diagram drawing, CAD/EDA authoring, interface compatibility analysis, or external PLM/ERP synchronization. Studio remains a loopback/local single-user tool; do not expose it as a network service without the security hardening described in the architecture documentation.


### TACTO Studio BOM authoring — UI.2-B

Choose **Bill of materials** for the active product. The BOM editor is available after at least one architecture component has been created.

1. Select the architecture component represented by the BOM line.
2. Enter a positive quantity and unit, optional reference designators, lifecycle status, and notes.
3. Optionally record one supplier source with supplier part number, lifecycle status, unit cost/currency, and lead time.
4. Optionally select existing BOM lines as alternates. Alternate references are validated against the product BOM.
5. Save the line. TACTO appends both product revision history and an independent BOM revision.

The local endpoint is `POST /api/tacto/products/{product_id}/bom-items`. It accepts the component ID, quantity/unit, supplier-source records, alternate item IDs, reference designators, lifecycle status, and notes. Unknown components, invalid quantities, unknown alternates, duplicate designators, or invalid supplier cost/currency metadata are rejected before persistence.

Supplier price and lead-time values are descriptive user-entered metadata; they are not live supplier quotes, inventory availability, landed costs, or purchasing data. The current UI captures one supplier source per new line; the underlying domain model supports multiple sources. Editing existing lines, supplier-source comparison, bulk import/export, ERP/MRP sync, and purchasing remain future work.

#### Verification and manufacturing workbenches (UI.2)

The Verification workspace supports authoring verification cases, recording operator-reported execution outcomes and external evidence references, defining lifecycle gates with entry/exit criteria, and recording append-only gate reviews. The Manufacturing workspace supports DFM/DFA assessment records, ordered manufacturing operations, versioned work instructions, tooling records, pilot-lot records, and production-readiness reviews. These forms write through the TACTO domain validators and preserve product revision history. Execution outcomes, evidence references, reviewer decisions, and pilot-lot outcomes remain human-supplied records; the UI does not execute physical tests or operate production equipment.

The Overview workspace also supports product-definition revisions (name, family, status, description with a required change summary), and Requirements includes product-specification authoring. These operations append the product revision history; specifications remain structured key/value/unit/category records.

The UI.2 API is exposed under the local Studio routes `PUT /api/tacto/products/{product_id}`, `POST /api/tacto/products/{product_id}/specifications`, and the product-scoped `verification-cases`, `verification-runs`, `lifecycle-gates`, `lifecycle-gate-reviews`, `manufacturing-assessments`, `manufacturing-operations`, `work-instructions`, `tooling`, `pilot-lots`, and `production-readiness-reviews` endpoints. Studio remains a loopback/local single-user tool.


### TACTO CRM, inventory and procurement — UI.3.1 to UI.3.5

Open **CRM & ERP** in TACTO Studio. This local workbench contains reusable contacts, BOM sourcing links, stock movements, supplier quotations, purchase orders and goods receipts.

**Contacts and BOM suppliers**
- Add supplier, manufacturer, distributor, customer, service-provider or other contacts.
- Link supplier/manufacturer/distributor contacts to existing BOM items. Supplier identity is reusable across products in the same workspace.
- Supplier links are separate from engineering BOM revisions. Contact records and supplier details are manually maintained; there is no live supplier directory or feed.

**Supplier quotations and comparison**
- Record one quotation against a product BOM item and an existing supplier contact, including part number, unit price, currency, lead time, minimum order quantity, quote reference, validity date and notes.
- Compare active quotations for a BOM item. Offers are ranked by unit price, then lead time, within each currency group only. INR and USD (for example) are never ranked against one another; the application does not infer exchange rates, taxes, freight, or landed cost.
- Quotation details are user-entered snapshots. The current workflow does not automatically expire quotes based on the validity date or contact suppliers.

**Purchase orders**
- Create a draft purchase order from one or more active quotes.
- One PO is restricted to one supplier and one currency, and may contain only one selected quote per BOM item. Order quantity defaults to the BOM requirement; the API accepts explicit quantities and enforces each quote's minimum order quantity.
- Issue a draft PO to post incoming quantities to the stock ledger. Cancel a draft without inventory effects, or cancel an issued/partially received PO to reverse its outstanding incoming quantity.
- PO statuses are draft, issued, partially_received, received and cancelled. A PO is a local record; it is not transmitted to a supplier and is not a legally signed purchasing commitment.

**Goods receipt and inventory**
- Receive against an issued or partially received PO by selecting its line and entering a unique receipt number and quantity.
- A receipt cannot exceed the outstanding quantity on that PO line. Partial receipts are supported. Each accepted receipt posts both a receipt and an incoming-quantity reduction to the append-only stock ledger; completing all lines changes the PO status to received.
- Stock reports derive on-hand, reserved, available and incoming balances from ledger entries. Incoming reductions are validated against the open incoming balance. Units must match the BOM line unit; TACTO does not silently convert units.
- Manual inventory receipts remain available for opening balances or receipts not linked to a PO; use the goods-receipt workflow when receiving against a TACTO PO.

**API routes**
- `GET/POST /api/tacto/products/{product_id}/procurement/quotes`
- `GET /api/tacto/products/{product_id}/procurement/quote-comparison/{bom_item_id}`
- `GET/POST /api/tacto/products/{product_id}/procurement/purchase-orders`
- `POST /api/tacto/products/{product_id}/procurement/purchase-orders/{order_id}/action`
- `POST /api/tacto/products/{product_id}/procurement/purchase-orders/{order_id}/receipts`
- `GET /api/tacto/products/{product_id}/procurement/goods-receipts`

**Current boundary:** TACTO procurement is local-workspace recordkeeping, not a complete ERP, accounting or supplier portal. It does not create invoices, manage tax/freight/landed cost, value inventory, perform multi-level MRP, schedule production, exchange EDI, send POs externally, reconcile supplier invoices, or integrate with external ERP/PLM/MES/warehouse systems. It has no authenticated multi-user identity, approval permissions or electronic signatures. Studio remains loopback/local and single-user; do not expose it on a network without authentication, authorization, CSRF protection and deployment hardening.

### TACTO completion status — 2026-12-05

The initial TACTO product-engineering workflow is implemented and merged into the Purple Idiot `main` branch. Domain Phases 1–9 and Studio UI.1–UI.3.5 cover product definition, requirements, specifications, architecture, BOM, verification planning and operator-reported runs, lifecycle gate reviews, manufacturing planning, quality and engineering change control, CRM/supplier relationships, inventory ledger, supplier quotations, purchase orders and goods receipts. The work is recorded in PRs #157, #159, #160 and #161. Post-merge CI run [#47536612643](https://github.com/purple-idiot/purpleidiot/actions/runs/47536612643) passed all five supported Python versions (3.9–3.13), including packaging, clean-install, optional-extra and Studio asset checks.

**Not part of this completed baseline:** general editing/deletion of historical records, bulk workspace import/export, CRM contact editing/deletion, multi-user identity and authorization, supplier-facing PO transmission, accounting/invoice matching, stock valuation, multi-level MRP, and external PLM/ERP/MES integrations. Append-only records such as verification runs, lifecycle decisions, inventory movements and goods receipts must not be silently rewritten or deleted; future maintenance workflows must preserve their audit semantics and validate dependent references.

TACTO remains an opt-in, offline-first, local single-user engineering workspace. Its records and human-entered reviews support engineering coordination; they do not execute physical tests, operate factory equipment, authenticate signatures, certify products, or replace specialist CAD/EDA, QMS, ERP or MES systems.


## Quenting quantum engineering module

Quenting is an independent Python namespace for quantum circuit simulation and staged chip engineering. It is not registered as a default runtime module.

```python
from idiot import quenting

project = quenting.Project("QuantumProcessor")
chip = project.chip("QP-01", platform="superconducting", qubits=2,
                    connectivity=((0, 1),))
circuit = chip.circuit()
circuit.h(0).cnot(0, 1)
result = chip.simulate(circuit, shots=1024, seed=7)
print(result.report())
```

The first simulator supports state-vector execution and X/Y/Z/H/S/T/RX/RY/RZ/CNOT/CX/CZ gates. Noise experiments use a simple stochastic Pauli bit-/phase-flip approximation. Qubit 0 is the least-significant state index bit. The simulator is exponential and capped at 20 qubits by default. The five platform identifiers validate device metadata only; they do not claim full platform-specific physical solvers. Design checks validate declared metadata, and JSON export is an engineering manifest, not GDSII/OASIS or foundry-ready data. See [Quenting technical documentation](quenting.md) for limits and the test procedure.


### Density-matrix simulation

For small noisy circuits, use the density-matrix backend:

```python
from idiot import quenting

circuit = quenting.Circuit(2).h(0).cnot(0, 1)
noise = quenting.DensityNoiseModel(
    amplitude_damping=0.01,
    phase_damping=0.02,
    depolarizing=0.005,
)
result = quenting.DensityMatrixSimulator().run(
    circuit, shots=2048, noise=noise, seed=7
)
print(result.report())
print("Purity:", result.purity)
```

The dense implementation is capped at five qubits by default and uses exact Kraus-channel evolution. It is suitable for small-system experiments, not large-device simulation. Channel parameters are explicit inputs and must not be mistaken for calibrated hardware properties.


### Fabrication, laboratory and production evidence

Quenting keeps these workflows explicit and evidence-based. A fabrication traveler is a reviewed process-plan draft, not equipment control. The virtual lab runs the circuit simulator; physical experiments require an application-supplied `LabBackend` and return validated measurement records. Yield reports are calculated from supplied die outcomes. Production readiness is an evidence checklist, not an automated certificate or release authorization. See [Quenting technical documentation](quenting.md).


### Quenting Studio workbench

With the optional Studio dependencies installed and the local Studio server running, open `/quenting` for the quantum circuit workbench. Select a platform label, qubit count and simulator, enter gates line-by-line, and inspect the circuit diagram and shot counts. The workbench runs the same local simulator APIs and is not a hardware control console.


### Quenting engineering design intake

With the local Studio server running, open `/quenting/design-intake` from Quenting Studio. Select a project, enter an engineering objective, record discovery answers, choose a supported reference profile explicitly, name the design and accept or reject each proposed requirement. Each change is saved as a new immutable project result artifact; prior revisions remain available in the Results workspace.

The first available profile is the two-qubit superconducting transmon reference case. The suggestions are a deterministic catalogue of the components already represented by that reference design; they are not AI-generated from arbitrary objectives. Nothing is pre-accepted. Rejecting a required component blocks approval of that reference profile.

A successful approval produces a digest-bound requirements document. The user can then explicitly opt into the Q13 reference generator's synthetic targets to create a process-neutral `ChipSpecification`. The illustrative values are shown before generation and are never silently accepted. User-supplied physical target parameters are not implemented yet. The saved specification can be compiled into a deterministic JSON/SVG structural layout preview. The preview checks primitive integrity only; it does not check process rules, spacing, overlap, impedance, EM, thermal behavior, LVS, mask readiness or fabrication. It is not GDSII or a process-qualified layout. The local single-user interface records the actor label supplied by the client; it does not authenticate that identity.


After opening a saved layout preview, the Design Intake workspace can import a PDK manifest and explicitly map geometry roles to PDK layers before generating a GDSII export. The built-in synthetic two-layer map is only for demonstration and is marked not-for-fabrication. GDSII includes an in-process structural read-back report and can be downloaded from the workspace. Optional KLayout read-back runs only when KLayout is installed on the Studio host. Neither operation is foundry DRC/LVS; a trusted process PDK and rule decks are still required.


From a saved chip specification, you can also run the ideal transmon spectrum model. Quenting derives initial EJ/EC values from the illustrative target frequency and anharmonicity, runs the charge-basis solver independently for each transmon, and records the predicted spectrum and target residuals. A converged numerical solution does not mean the synthetic target has been met. The model does not simulate the coupler, readout network, loss, drive, EM fields, thermal behavior or fabrication.


If the ideal spectrum report shows a target mismatch, the workspace can run the EJ/EC parameter fit. It uses a finite-difference Newton method with backtracking to match each isolated transmon's target frequency and anharmonicity. The report includes optimized values and residuals. This is a fit inside the ideal single-transmon model; it does not optimize coupling, readout, layout, process or EM behavior.


### Process-specific DRC (host configured)

After generating GDSII, the workspace offers **Run configured DRC**. This action works only when the Studio host administrator has configured a KLayout executable, a trusted DRC deck, an output directory and the exact PDK manifest digest approved for that deck. The browser cannot supply or replace those paths. Quenting stores the execution record and report bytes with the source GDSII, layout, PDK and deck digests. Download and inspect the report: a successful process execution does not mean zero violations, and this workflow does not claim LVS or foundry sign-off.


### Build a pre-foundry engineering handoff

From a saved GDSII export, choose **Build pre-foundry handoff**. Quenting packages the approved requirements, chip specification, structural layout, PDK manifest, GDSII, and any available KLayout, DRC and ideal-transmon analysis records. The ZIP contains a manifest with file hashes, source artifact identities, release-gate result and outstanding blockers. Download it for engineering review. The current gate intentionally remains blocked when required evidence such as interpreted DRC, LVS, independent review or foundry sign-off is absent. Building the ZIP does not authorize fabrication.
