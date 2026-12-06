# Purple Idiot

Purple Idiot is a modular development ecosystem designed to make complex technology accessible through simple, consistent interfaces.

## Architecture

The framework is Python-first and multi-language by design. Its core provides runtime lifecycle management, module registration and discovery, dependency ordering, shared provider interfaces, configuration, and event delivery.

## Built-in modules

- **AI** provides provider-neutral text-generation and embedding contracts, OpenAI-compatible chat and embeddings connectivity, bounded agentic tool orchestration, vector storage contracts with in-memory and persistent SQLite backends, a composable RAG ingestion/retrieval service with persistent document lifecycle tracking when used with SQLite, and owner/workspace-scoped episodic, semantic, and working memory with SQLite persistence.
- **FRS** provides a provider-neutral face-recognition pipeline configuration, RTSP camera contracts, normalized face detection/match records, and a backend lifecycle boundary. Concrete capture and inference backends are installed separately; no camera, model-runtime, or biometric-storage dependency is imported by the core package.
- **Creative** provides screenplay structure, character relationships and continuity, scene breakdowns, shot/storyboard planning, a project-scoped media asset catalogue, explicit provider-neutral media storage workflows, and a non-destructive editing timeline with audio gain, pan, fades, mute, and layered clips. Its optional local FFmpeg backend supports synchronized audiovisual export with dialogue, music, ambience, and sound effects. AI-assisted scene drafting remains optional.

The AI module supports hosted and local OpenAI-compatible inference endpoints. Agent tools must be explicitly registered by the application. No external model SDK or vector database is required by the core package. SQLite persistence uses Python's standard library; its exact-search backend is designed for local workloads.

## Opt-in modules

- **TACTO** provides end-to-end product-engineering records: product requirements and specifications, hardware/software architecture, BOM, verification plans and runs, lifecycle gates, manufacturing planning, production-readiness reviews, NCR/CAPA quality workflows, and engineering change control. Its local Studio interface is available at `/tacto` when Studio is running. It is an explicit opt-in module and is not registered by `idiot.create()` by default. The current implementation is being developed in [PR #157](https://github.com/purple-idiot/purpleidiot/pull/157); it is not yet merged into `main`.

TACTO's public entry point is `from idiot import Tacto`. See the [TACTO developer guide](docs/user-guide.md#tacto-product-engineering-module), [architecture](docs/architecture.md#tacto), and [Phase 1–9 review evidence](docs/master-repository-review-register.md#15-tacto-development-record--phase-9-and-initial-studio-ui).

## Opt-in quantum engineering module

- **Quenting** is an independent quantum engineering module available through `from idiot import quenting`. It includes dependency-free state-vector and density-matrix circuit simulators, common quantum gates, seeded shot sampling, Kraus noise channels, matrix-free Pauli Hamiltonian dynamics and rectangular pulse simulation, Bloch/fidelity/entanglement metrics, conservative circuit optimization, connectivity-aware circuit compilation and OpenQASM 2.0 circuit export, three-qubit bit-flip and phase-flip repetition-code helpers, validated parameter schemas for five hardware families, parametric qubit/coupler layout planning, ZIP engineering-bundle export, independent material catalog/BOM, fabrication traveler drafts, virtual-lab, host-supplied QPU/foundry adapter contracts and hardware-test interfaces, T1/T2 characterization, calibration records and T1/T2-derived density noise, yield/reliability analysis, production-evidence checks, and a local Studio simulator/layout workbench. Quenting has no TACTO imports or workflow dependency. Its layout and fabrication exports are planning artifacts, not foundry-ready masks or fabrication sign-off. See [Quenting documentation](docs/quenting.md).

## Package

The distribution package is `purple-idiot`. The Python import namespace is `idiot`.

## Project status

The core runtime, AI foundations, and Creative production foundations through M34 are implemented. The AI module also includes the M35 provider-neutral image-generation contracts and service, plus validated generated-image handoff into Creative character assets. No concrete image-generation provider is bundled, and Character Studio visual preview, variation, and approval remain unfinished. FRS provides provider-neutral RTSP camera configuration, normalized detection/match contracts, and a backend lifecycle boundary; live capture, decoding, inference, tracking, enrollment, and biometric storage require separately supplied implementations and policies. Creative includes screenplay structure, character continuity, scene/shot/storyboard planning, media asset management, non-destructive video/audio editing, deterministic audio mixing, optional local FFmpeg audiovisual export, OpenTimelineIO interchange, portable production packages, and a manual DaVinci Resolve handoff. Resolve scripting is deliberately deferred; the supported adapter does not launch or control the editor.

## Documentation

- [Developer User Guide](docs/user-guide.md)
- [Architecture](docs/architecture.md)
- [Public API](docs/api.md)
- [Roadmap](docs/roadmap.md)
- [Creative Workspaces](docs/creative-workspaces.md)
- [Master Repository Review & Resolution Register](docs/master-repository-review-register.md)

## License

MIT

## Face Recognition System (FRS)

The built-in FRS module is available from the runtime registry as `runtime.modules.get("frs").service`. Configure one or more RTSP cameras with `CameraConfig` and `FRSConfig`, then attach an implementation of the `FRSBackend` protocol. The module defines the integration boundary; a production capture/inference backend is a separate implementation and is not bundled in this release.
