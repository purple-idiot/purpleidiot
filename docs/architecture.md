# Purple Idiot Architecture

## Product architecture

Purple Idiot is a modular development ecosystem. The core provides shared lifecycle, configuration, module discovery, provider registration, and event services. Domain modules build on those contracts without coupling the core to a specific industry or AI vendor.

The initial implementation is Python-first. Public contracts are designed to remain portable so future SDKs and services can participate through versioned interfaces and language-neutral communication boundaries.

## Core boundaries

- Runtime: owns application lifecycle and shared registries.
- Module: defines metadata, initialization, and shutdown behavior.
- Module registry: validates registrations, discovers installed modules through explicit Python entry points using an all-or-nothing registry commit, and resolves declared dependencies.
- Provider registry: manages named technology adapters shared across modules.
- Event bus: provides in-process event publication with publication-time subscriber snapshots, fail-fast ordered dispatch, per-subscription unsubscribe handles, and a shallow read-only event payload mapping.
- Configuration: validates a non-empty environment name and mapping-based settings, recursively freezing supported containers and rejecting mutable custom values.

## Built-in modules

### AI

The AI module defines provider-neutral text-generation requests, responses, and adapter contracts. Its agent layer performs bounded tool orchestration using explicitly registered tools and structured JSON decisions. The built-in OpenAI-compatible adapter supports hosted and local inference endpoints without adding a third-party SDK dependency.

### AI embeddings

The AI service contains a separate embedding service with its own provider registry. Embedding requests and responses are provider-neutral contracts. The service validates vector count, dimensional consistency, and requested dimensions. It does not own vector storage or a concrete model adapter; those are independent integrations.

### AI image generation

The AI package exposes provider-neutral image-generation request/response contracts and a dedicated `ImageGenerationService` through `AIService.images`. Image providers are registered explicitly and remain separate from text-generation providers; no concrete image provider is bundled. The service bounds prompt length, output count, dimensions, and combined response bytes, and validates supported image signatures and declared dimensions. It does not retry generation requests automatically.

Creative provides the validated generated-image asset handoff. With the optional `images` extra installed, `GeneratedImageAssetService` fully decodes image bytes, checks format, dimensions, pixel and byte limits, stores the result through the Creative asset lifecycle, and associates it with a character. This is not yet a complete Character Studio visual workflow: candidate preview, variations, explicit approval/rejection, and stale-proposal handling remain planned. No image-generation SDK or Pillow dependency is required by the base install.

### Vector storage

The AI package defines a provider-neutral `VectorStore` protocol and immutable vector record and search-result contracts. Its in-memory backend supports deterministic cosine-similarity search for tests and ephemeral workloads. `SQLiteVectorStore` adds durable local persistence using Python's standard library, transactional batch upserts, metadata equality filters, and exact cosine search. The SQLite adapter performs a linear scan and is intended for local and moderate-sized collections, not large-scale approximate-nearest-neighbor workloads.

### Face Recognition System (FRS)

The FRS module defines provider-neutral camera configuration, normalized face detection and match records, and a backend lifecycle contract. Frame width/height and target FPS are positive integers; detection interval is a positive finite number of seconds. A normalized face-detection timestamp is a finite, non-negative UTC Unix-epoch timestamp in seconds, and detection/match confidence values are finite numbers in the inclusive range 0–1. It is designed to orchestrate multiple RTSP cameras while keeping stream decoding, face detection, recognition, and tracking replaceable behind an execution backend. The core package does not install OpenCV, FFmpeg, GStreamer, ONNX Runtime, or TensorRT, and the module does not persist biometric templates. A concrete backend and an explicitly selected storage/retention policy are required before live recognition can run. Camera credentials must not be embedded in RTSP URLs; applications should inject them through a secure backend configuration mechanism.

### TACTO

TACTO is an opt-in product-engineering module in the Purple Idiot source tree. Phases 1–9 implement product identity, requirements, specifications, revision history, local JSON workspace persistence, hardware/software subsystem and architecture-component records, structured BOM management, verification planning and operator-reported run/evidence records, lifecycle gates, DFM/DFA assessments, manufacturing operations, work instructions, tooling, pilot lots, production-readiness reviews, NCR/CAPA quality records, cross-domain change-impact analysis, engineering change requests, and controlled change orders. An initial local Studio UI is available at `/tacto`; the broader architecture/BOM/verification/manufacturing editing workbenches remain planned. TACTO is not registered by default, and the current implementation is on the unmerged feature branch associated with PR #157. It records engineering metadata and references; it does not author CAD/EDA artifacts, run simulations or physical tests, certify products, connect to live supplier systems, or control factories/ERP/MES.

### Creative

The Creative module provides project, character, location, and scene models; typed screenplay elements and Fountain export; project-scoped character relationships and scene-anchored continuity facts; structured scene beats, shot design, and text-first storyboard panels; project-scoped media assets and provider-neutral storage; non-destructive video/audio editing timelines; deterministic audio mix planning; and optional local FFmpeg audiovisual rendering. Version-9 project JSON is the current serialized format and supports loading project documents from schema versions 1 through 9. Production integrations include optional OpenTimelineIO interchange, checksum-verified portable media packages, and a non-launching DaVinci Resolve handoff adapter. AI-assisted scene drafting remains optional through the provider-neutral AI service contract.


### Creative workspaces and character authoring

`CreativeWorkspace` provides a project-scoped workspace that can be created, opened, and saved. The serialized project model includes characters, relationships, continuity facts, locations, scenes, screenplay elements, scene beats, shots, storyboard panels, media assets and their associations, and editing sequences with tracks and clips. Project serialization is versioned; schema migrations are handled by the Creative serialization layer.

`FilmCatalog` provides a catalogue boundary for organizing Creative projects. It is separate from the project document itself.

Character authoring is supported by `CharacterProfileStudio`, `CharacterRuntime`, and `CharacterWorkspaceController`. The authoring workflow supports profile proposals, preview, explicit acceptance or rejection, revision history, and restoration of an earlier version. These are structured profile and runtime contracts; they should not be confused with a completed generative image canvas or a complete film-production UI.

### Studio host

Purple Idiot Studio is an optional local application, installed with the `studio` extra. Its FastAPI host opens a local Creative workspace and exposes project and character-authoring endpoints, including proposal preview, acceptance, rejection, and version restoration. The command-line host binds to `127.0.0.1` (loopback) and opens the local browser UI. This is a local development/authoring host, not a remotely secured multi-user service. Authentication, authorization, and any remote deployment security controls remain the responsibility of a host application.


## Lifecycle

A runtime moves through `CREATED`, `STARTING`, `RUNNING`, `STOPPING`, and `STOPPED`, with `FAILED` representing an unsuccessful initialization. Module registration and explicit entry-point discovery are accepted only while the runtime is `CREATED`; the runtime-owned `ModuleRegistry` enforces this guard even when callers use `runtime.modules.register()` or `runtime.modules.discover()` directly. Startup resolves dependencies before entering `STARTING`, initializes modules in dependency order, and publishes `runtime.started` after entering `RUNNING`. Shutdown enters `STOPPING`, invokes module shutdown hooks in reverse initialization order, then enters `STOPPED` and publishes `runtime.stopped`. A failed initialization marks the runtime as `FAILED` and attempts rollback shutdown in reverse order for every module whose initialization was attempted, including the module whose initialization raised. Rollback cleanup failures are retained in `RuntimeStartError.cleanup_errors`, while the original initialization exception remains the exception cause. If context-body execution and shutdown both fail, the body exception remains primary and the shutdown failure is chained as its cause. Shutdown module errors are aggregated; a `runtime.stopped` observer error is included in that aggregate when module shutdown errors also occurred.

The event bus snapshots subscribers at publication start, invokes them in subscription order, and stops dispatch when a handler raises. Lifecycle observer exceptions are propagated after the state transition; during shutdown, an observer exception is combined with module shutdown failures in `RuntimeShutdownError` so it cannot hide those failures.

Lifecycle transitions are serialized by a re-entrant lock and an explicit transition guard. Concurrent lifecycle callers wait for the active transition to finish; a second `start()` after successful startup is idempotent, while a concurrent `stop()` proceeds after startup completes. Recursive `start()` or `stop()` calls from module hooks or lifecycle observers are rejected with `RuntimeStateError`. Calls to `register_module()` and `discover_modules()` are also rejected once startup has begun. A dependency-resolution error occurs before the transition to `STARTING`, leaving the runtime in `CREATED` so registration can be corrected and startup retried.

## Compatibility strategy

The core targets Python 3.9 and newer. Cross-language support will be introduced through explicit protocol and service boundaries rather than embedding Python assumptions in domain APIs.

## Security principles

Module discovery is explicit and loads code already installed in the environment. Agent tools are executable only when explicitly registered by the application; model output cannot introduce executable code. Provider credentials must be supplied by the application through a secure configuration mechanism. Core modules do not log secrets. Third-party modules and adapters must be versioned, reviewed, and installed from trusted sources.


### Retrieval-augmented generation

The RAG service composes existing AI capabilities instead of introducing a second provider stack. Documents are validated and split into deterministic overlapping chunks. Each chunk is embedded through the independent embedding provider registry and stored as a vector record with document and source metadata. Retrieval embeds a query and delegates ranking and metadata filtering to the injected VectorStore implementation.

Grounded answer generation assembles a bounded context from retrieved records, includes stable source identifiers for citations, and instructs the model to treat source text as untrusted data rather than instructions. Empty retrieval results cause an explicit abstention without a text-generation call. `SQLiteVectorStore` also implements the document-catalogue contract: document identity, metadata, content hash, update timestamp, and chunk manifest are persisted alongside vectors. Re-ingestion and deletion update the catalogue and vectors in one SQLite transaction, including cleanup of legacy chunks discoverable by document ID. Chunking, embeddings, vector storage, and text generation remain replaceable boundaries.

### Workspace and tenant data boundaries

`NamespacedVectorStore` provides a storage-level namespace adapter over a shared vector store. It derives collision-resistant physical IDs from the configured namespace, stamps records with an internal namespace marker, constrains every search to that marker, and scopes persistent document-catalogue operations to the same namespace. This prevents ordinary API use in one namespace from overwriting, retrieving, or deleting records belonging to another namespace, including documents that share the same logical ID.

The namespace is a data-partition key, not an identity credential. A host application must authenticate the caller, authorize workspace membership, and select the namespace from trusted server-side context before constructing or using the adapter. Passing a caller-controlled namespace without authorization would defeat the boundary. The adapter does not provide encryption, database-level tenant credentials, per-tenant vector dimensions, or operational isolation; deployments with stronger isolation requirements should use separate storage databases or services.

### Persistent memory

The AI memory subsystem is separate from retrieval-augmented document knowledge. Its initial record kinds are episodic (events and interactions), semantic (durable facts), and working (temporary task context). A memory record carries its owner and workspace namespace, provenance/source, metadata, creation time, and optional expiry. `MemoryService` binds to one owner/namespace pair; its storage interface requires that scope for every read, search, delete, clear, and expiry operation. The SQLite implementation uses a composite primary key over namespace, owner, and record ID, so identical logical IDs in different scopes do not collide.

Working memories default to a 24-hour TTL; episodic and semantic records persist until explicitly deleted unless a caller supplies a TTL. Expired records are excluded from normal direct lookup, listing, and search and can be purged. Memory metadata is restricted to JSON-compatible values and recursively frozen at the record boundary. Initial retrieval is deterministic case-insensitive substring matching; embedding-based memory retrieval is a future extension and is not conflated with RAG.

The scope is a storage partition, not authentication or authorization. Host applications must authenticate users, authorize workspace membership, and derive owner and namespace values from trusted server-side context. SQLite memory data is not encrypted by this adapter. Applications are responsible for database permissions, backups, consent, and avoiding storage of credentials or sensitive personal data unless suitable protections are added.


### Memory intelligence and approval boundary

The AI memory-intelligence layer accepts provider-neutral MemoryCandidate records and produces deterministic assessments. Duplicate detection uses normalized exact content within the same memory kind. Conflict detection requires an explicit fact_key shared with an existing record; differing content is surfaced for review rather than automatically overwritten. Confidence thresholds are configurable. The layer records provenance and rationale and supports approve, reject, and defer decisions.

Persistent writes require a decision bound to the complete candidate contents and the exact memory snapshot assessed. The SQLite backend verifies that snapshot and inserts under one write transaction, rejecting stale approvals and concurrent changes. Duplicate candidates cannot be approved; low-confidence and conflicting candidates require a deliberate override with a reason. Personal and sensitive classifications are blocked by default at commit time, while secret-classified candidates are never persisted through this API. Sensitivity is a producer-supplied label, not an automated detector. The extractor protocol is an extension point; no model-backed extraction, autonomous approval, semantic deduplication, or automatic conflict resolution is implemented. Authentication, authorization, user consent, and final review UX remain responsibilities of the host application.



### Memory extraction orchestration

`MemoryExtractionService` connects a caller-supplied `MemoryCandidateExtractor` to the deterministic memory-intelligence review layer. It accepts source text and a required source reference, validates that the extractor returns a finite sequence of candidates, enforces exact source-reference provenance and unique candidate IDs, and returns each candidate with its assessment. Empty extraction results are valid.

The extraction service has no persistence dependency and exposes no approval or commit operation. The host application must present candidates for review and invoke the existing approval/commit boundary separately. Extractor implementations are trusted application integrations but their output is still validated as untrusted data. They must treat source text as data, not instructions, and should produce only directly supported candidate facts with calibrated confidence and rationale. The model-backed adapter uses the provider-neutral text-generation contract and runs only when explicitly invoked with source text and provenance. It validates strict JSON output and requires each candidate to carry an exact source quote. The quote is verified as a case-sensitive substring, bound into the candidate fingerprint, and retained in approved metadata. This confirms quote provenance, not semantic entailment; human review must still decide whether the quote supports the claim. The adapter does not connect to live conversation history or persist memory. The host application remains responsible for source selection, consent, provider policy, review, and approval.


### Host-neutral memory review interface

`MemoryReviewService` prepares immutable review items by pairing each extracted candidate with the exact assessment that was computed for it. A review item verifies the candidate ID, full candidate fingerprint, and presence of the assessed memory snapshot before it can be presented. Its JSON-serializable projection exposes the claim, source provenance, evidence quote, rationale, confidence, sensitivity classification, duplicate/conflict findings, and supported actions for a host application's UI.

The service is stateless and delegates decisions and commits to `MemoryIntelligence`. It introduces no web framework, queue database, automatic approval, or alternate persistence path. Candidate tampering, disallowed sensitivity, duplicate approval, missing override reasons, and stale memory snapshots remain blocked by the existing review and atomic-write controls. Host applications own queue persistence, reviewer authentication and authorization, consent, and audit history. The projection contains source-derived text and must be protected accordingly.


### Durable memory review queue

`SQLiteMemoryReviewStore` adds a durable, owner/workspace-scoped queue for memory review items. It persists the exact candidate and deterministic assessment, including evidence, candidate fingerprint, and reviewed memory snapshot. Enqueue and decision events are retained in an append-only event table. A decision transitions a pending item once to approved, rejected, or deferred; replay and candidate/snapshot mismatches are rejected within a SQLite write transaction. A deferred candidate can be submitted again as a new review item with a fresh assessment.

Pending review records have a configurable TTL (30 days by default). Expiry is a state transition, not deletion: the candidate and append-only history remain available, and an `expired` event is recorded. Reads apply overdue expiry for the current scope; hosts can also run explicit expiry maintenance. Existing databases are migrated with a nullable expiry field and legacy pending records are not retroactively expired. Expired proposals must be freshly extracted and assessed before another decision.

The queue does not authenticate reviewers; hosts derive scope and reviewer identity from trusted authentication and authorization context. Its commit coordinator accepts only approved records and uses a deterministic memory ID derived from the review ID. The SQLite memory store recognizes a retry with that ID and identical content/provenance as the same write, allowing recovery if the process stops after memory persistence but before the queue acknowledgement. The queue then records the memory ID and a `memory_committed` event. Reuse of the ID with different content or provenance is rejected.

If the reviewed memory snapshot has changed, commit fails closed and the queue records a `stale` state plus an audit event; the candidate must be freshly assessed and reviewed. Other storage failures leave the record approved for retry. This is a recoverable two-store workflow rather than a single cross-database transaction. Review and memory databases contain source-derived text and require appropriate permissions, retention, and backup controls.


### TACTO product definition and workspace

The Phase 2 TACTO domain layer introduces provider-neutral product, requirement, specification, and revision records. Product documents are schema-versioned JSON and persist in a local TactoWorkspace; writes use same-directory temporary files and atomic replacement. Product and child records use opaque IDs, and each supported product mutation appends a revision record with a summary and changed-field list. The workspace refuses non-empty initial targets and validates its manifest before writes. This layer has no database or mandatory third-party dependency. Later phases add subsystem and architecture-component records, BOM, verification planning and operator-reported run/evidence records, lifecycle gate reviews, manufacturing planning, NCR/CAPA quality records, and engineering change control. These features are implemented in the current feature branch; see the Phase 9 section below.


### TACTO hardware and software architecture records

Phase 3 adds ProductSubsystem and ArchitectureComponent records to the product aggregate. A subsystem categorizes a product area; architecture components are classified as hardware or software and belong to one known subsystem. Both can reference existing product requirement IDs. The aggregate validates unique IDs, parent subsystem references, and requirement references before accepting records. Component metadata includes manufacturer, part number, version, interfaces and JSON-scalar attributes. Additions append product revision records. These records are descriptive architecture metadata: they do not represent editable CAD/EDA artifacts, netlists, validated electrical interfaces, software dependency graphs, or verified compatibility.


### TACTO verification planning records — Phase 5

Phase 5 adds provider-neutral VerificationCase and VerificationPlanRevision records to the product aggregate. A case defines a supported method (test, analysis, inspection, demonstration), objective, mandatory requirement references, optional subsystem/architecture-component/BOM references, ordered procedure steps and acceptance criteria. The aggregate validates all references against the same product and checks consistency with any verification method declared by a linked requirement. Batch additions are validated before mutation and append one plan revision plus one product revision. Verification records remain planning metadata: they do not execute tests or mark requirements verified. Phase 6 adds append-only operator-reported VerificationRun records and references to externally stored evidence, but does not execute procedures, collect measurements, inspect evidence bytes, manage defects or certify products. Existing schema-version-1 product documents without verification fields remain loadable.


### TACTO verification run and evidence records — Phase 6

Phase 6 adds `VerificationRun` and `VerificationEvidence` to the product aggregate. A run links to an existing verification case and the plan revision used, and records an operator-reported outcome, expected/actual result, environment, notes, and zero or more evidence references. Outcomes are passed, failed, blocked, inconclusive, and not_run. Run records are append-only through the aggregate API; repeated attempts are retained. Runs do not automatically update requirement status.

Evidence references retain a label, URI/path, type, and optional SHA-256 checksum string. The checksum is format-validated only; the referenced file is not opened or hashed. The URI is a reference, not a managed upload. Existing schema-version-1 product documents without verification-run fields remain loadable.

This is a recording contract, not an execution engine. TACTO does not run procedures, drive lab instruments, capture measurements, authenticate the named operator, verify evidence contents, create defects, or certify products. Host applications remain responsible for execution, evidence storage/access control, and trustworthy operator attribution.


### TACTO lifecycle gate and review records — Phase 7

Phase 7 adds LifecycleCriterion, LifecycleGate, and LifecycleGateReview to the product aggregate. A gate represents one stage in the ordered Concept, Feasibility, EVT, DVT, PVT, and MP lifecycle. Each gate has stable, separately identified entry and exit criteria, with a required/optional flag. Gate definitions are added once per stage and are not silently overwritten.

A review is an append-only decision record containing the gate reference, decision, reviewer attribution, rationale, criteria recorded as met, and optional references to existing verification runs and evidence records. Decisions are approved, rejected, conditional, or blocked. Approval requires every required criterion to be recorded as met and the immediately preceding lifecycle stage to have an approved review. An approved gate is final in this API; later reviews cannot reverse it. Earlier non-approved decisions may be followed by another review. Review and evidence references are validated against the same product aggregate.

Lifecycle gate creation and review decisions append product revision history. Gate definitions, review history, and their references are included in schema-version-1 JSON. Older product documents without these fields remain loadable.

These are workflow records, not an automated stage controller. TACTO does not determine whether criteria are substantively satisfied, authenticate reviewers, enforce organizational segregation of duties, automatically change product status, authorize purchases or manufacturing, control engineering builds, or provide regulatory certification. Host applications remain responsible for reviewer identity, authorization, independent evidence review, and program governance.


### TACTO manufacturing planning and production readiness — Phase 8

Phase 8 adds DFM/DFA assessment records, ordered manufacturing operations, versioned work-instruction records, tooling metadata, pilot-lot records, and production-readiness reviews. Findings link to architecture components and BOM items; operations link to BOM items; work instructions link to operations; pilot lots pin both product and BOM revisions; readiness reviews link to findings, lots, tooling, and a required/optional checklist. An approval requires all mandatory criteria to be recorded as met, at least one criterion, and no open critical manufacturing finding in the product aggregate. Product revisions are appended as planning records are added.

The domain remains provider-neutral and offline. External document URIs are references only. These records do not author CAD/EDA, perform DFM simulation, execute factory instructions, schedule work centres, control equipment, manage inventory, verify physical pilot builds, authorize production, or certify products. Host systems remain responsible for manufacturing execution, controlled document storage, operator identity, and production governance.

### TACTO quality and engineering change control — Phase 9

The quality layer adds nonconformance reports with optional requirement/component/BOM traceability and CAPA records linked to one or more NCRs. Closed NCRs require a resolution; closed CAPAs require an effectiveness-check record. These are user-entered workflow assertions, not independent verification.

Engineering change requests capture the reason, requester, domain impact assessments and optional references to requirements, architecture components, BOM items, verification cases, and manufacturing operations. A submitted request can receive one decision only; approval/rejection requires reviewer attribution and rationale. A change order requires an approved request and records implementation summary, implementer, status and verification-run references. The aggregate validates IDs and cross-references and serializes all Phase 9 records in the existing schema-version-1 workspace format; missing fields in older product documents default to empty collections.

The implementation records engineering workflow data only. It does not provide electronic signatures, authenticate reviewers, execute CAD/EDA edits or verification, independently validate effectiveness, manage a certified QMS, or authorize manufacturing.


### TACTO Studio architecture authoring — UI.2-A

The local Studio host exposes subsystem and architecture-component creation through `POST /api/tacto/products/{product_id}/subsystems` and `POST /api/tacto/products/{product_id}/architecture-components`. The `TactoStudioWorkspace` facade maps payloads to the existing `ProductSubsystem` and `ArchitectureComponent` domain records, invokes aggregate validation/revision logic, and persists through the existing `TactoWorkspace`. It does not introduce a parallel persistence layer.

The static TACTO page provides forms for subsystem category and requirement traceability, then component discipline/type, parent subsystem, manufacturer/part number/version, interfaces, and requirement traceability. Parent subsystem choices are drawn from the active product; component creation is disabled until a subsystem exists. Multiple requirement references are submitted as arrays.

Invalid references are rejected by the product aggregate before save and returned as controlled HTTP 400 responses. The UI slice is create-only: record editing/deletion, architecture diagrams, CAD/EDA, interface compatibility analysis and external PLM/ERP integration remain out of scope. TACTO remains opt-in and Studio remains local/loopback single-user software.


### TACTO Studio BOM authoring — UI.2-B

The local Studio host exposes `POST /api/tacto/products/{product_id}/bom-items`. The `TactoStudioWorkspace` facade constructs the existing `BOMItem` record, including optional supplier-source and alternate-item references, then calls `Product.add_bom_item` and persists through `TactoWorkspace`. Domain validation covers component references, positive finite quantity, supplier lifecycle/cost/currency/lead-time metadata, alternate references, and unique reference designators. Each accepted line increments product revision and BOM revision history.

The static BOM editor selects an existing architecture component, captures quantity/unit/designators/lifecycle metadata, optionally records one supplier source and selects existing alternate lines. The form remains disabled until the product has at least one architecture component. The domain model supports multiple supplier sources even though this first UI form exposes one source at a time. No live supplier, inventory, ERP/MRP, purchasing, or landed-cost integration is implied.


## Quenting quantum engineering module

Quenting is a separate package under `idiot.quenting`. It depends on the shared Purple Idiot Core only and has no TACTO import, runtime dependency, inheritance or workflow coupling. Its first implementation slice contains circuit descriptions, a pure-Python state-vector simulator, stochastic Pauli noise trajectories, platform/device metadata and structural design checks. The module is opt-in and is not added to `idiot.create()` built-ins. Platform labels are architecture metadata, not validated physical solvers. The design manifest is not a fabrication artifact. See [Quenting documentation](quenting.md).
