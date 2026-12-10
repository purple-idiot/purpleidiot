# Public API

## Runtime

Create a runtime with the built-in modules registered:

    import idiot

    runtime = idiot.create()
    runtime.start()

The runtime exposes module, provider, and event registries. Module registration and installed-module discovery are available only while the runtime is in `CREATED`. Runtime states are `CREATED`, `STARTING`, `RUNNING`, `STOPPING`, `STOPPED`, and `FAILED`. Startup initializes modules in dependency order; shutdown invokes hooks in reverse order.

    runtime.stop()

Lifecycle transitions are serialized. Concurrent callers wait for the active transition; calling `start()` on an already running runtime is idempotent. Re-entrant `start()` or `stop()` calls from module hooks or lifecycle event observers raise `RuntimeStateError`. The runtime-owned module registry rejects registration and discovery after startup begins, including direct calls through `runtime.modules.register()` and `runtime.modules.discover()`. Dependency resolution happens before `STARTING`, so a missing-dependency error leaves the runtime in `CREATED` and can be corrected before retrying.

If module initialization fails, the runtime enters `FAILED` and attempts rollback shutdown in reverse order for all modules whose initialization was attempted, including the failing module. Rollback cleanup failures are available in the `cleanup_errors` tuple on `RuntimeStartError`; the original initialization failure remains its cause. If a context body and shutdown both fail, the body exception remains primary and the shutdown exception is chained as its cause. Module shutdown failures are aggregated in `RuntimeShutdownError`; if a `runtime.stopped` observer also fails, that observer exception is included in the aggregate. Installed-module discovery loads entry points explicitly and stages the resulting registrations. If loading or validation of any entry point fails, the registry remains unchanged by that discovery call; external side effects performed by entry-point loading itself cannot be rolled back.

Core input contracts are validated at construction/registration boundaries:

- `ModuleMetadata.name` and `version` must be non-empty strings. Dependencies must be an iterable of unique, non-empty string names; a bare string/bytes value, non-string element, duplicate, or self-dependency is rejected.
- `ProviderRegistry` requires a non-empty string provider name. An explicit `name=None` uses the provider's `name`; an explicit empty string is invalid and does not silently fall back.
- `Runtime(name=...)` requires a non-empty string name.
- `RuntimeConfig.environment` must be a non-empty string. `settings` must be a mapping with non-empty string keys. Nested mappings, lists, tuples and sets are recursively frozen; values must be immutable scalar values (`str`, `bytes`, numeric, boolean or `None`). Mutable custom objects are rejected.

The runtime also supports context-manager lifecycle management.

The event bus snapshots subscribers at the beginning of each publication and invokes the snapshot in subscription order. A handler added during publication runs on the next publication; a handler removed during publication still runs if it was already in the snapshot. Nested publication is depth-first. A handler exception stops delivery to later handlers and propagates to the publisher. Duplicate subscriptions are allowed, and each returned unsubscribe closure removes only the specific registration that created it; calling the same closure again is a no-op. Event payload mappings are read-only at the outer level, but nested values are not recursively frozen and retain their original mutability.

## AI provider

AI providers implement the TextGenerationProvider protocol. A provider exposes a stable name and a generate_text method that accepts TextGenerationRequest and returns TextGenerationResponse.

The built-in OpenAICompatibleProvider supports hosted and local chat-completions endpoints. API keys are read from the OPENAI_API_KEY environment variable by default. Provider HTTP failures, connection failures, timeouts, invalid JSON, and malformed completion payloads are normalized to ProviderRequestError. Error messages intentionally omit response bodies and credentials.

    from idiot.ai import OpenAICompatibleProvider

    runtime = idiot.create()
    runtime.providers.register(
        OpenAICompatibleProvider(model="your-model")
    )
    runtime.start()

    ai = runtime.modules.get("ai").service
    response = ai.generate_text("Create a short concept")

The provider can also be configured with a custom base_url for local inference servers that implement the OpenAI-compatible chat-completions format. Only HTTP and HTTPS URLs are accepted; credentials, query strings, and fragments must not be embedded in the base URL. Local endpoints can omit an API key.

TextGenerationRequest and TextGenerationResponse validate their public fields and expose immutable metadata/usage mappings. The provider adapter does not retry requests automatically; callers retain control over retry and backoff policy.

The built-in `AnthropicProvider` implements the same text-generation contract through Anthropic's Messages API. It reads `ANTHROPIC_API_KEY` by default, sends the `x-api-key` and `anthropic-version` headers, and uses the standard-library HTTP client without adding a runtime dependency. The adapter defaults to a 1,024-token output budget when `TextGenerationRequest.max_tokens` is omitted; configure `default_max_tokens` to change that budget. It maps `system_prompt` to Anthropic's top-level `system` field and preserves response model and usage metadata. API version `2026-10-21` does not accept sampling parameters, so the shared `temperature` field is intentionally omitted from Anthropic requests. The adapter rejects refusals, truncated/incomplete responses, malformed content, and invalid metadata with safe typed provider errors. It does not retry automatically; routing and retry policy remain owned by `AIService`.

    from idiot.ai import AnthropicProvider

    runtime = idiot.create()
    runtime.providers.register(
        AnthropicProvider(
            model="your-claude-model",
            # Optional: override the default 1,024-token response budget.
            default_max_tokens=2048,
        )
    )
    runtime.start()

The same adapter also implements structured generation and native tool calling through the existing provider-neutral contracts. See the structured-output and native-tool-calling sections below for request mapping, validation, and host-controlled execution behavior.

## Embeddings

The AI service exposes an independent embedding service at `ai.embeddings`. Embedding providers implement the `EmbeddingProvider` protocol and return an `EmbeddingResponse` containing one finite, consistently sized numeric vector per input text.

    from idiot.ai import EmbeddingResponse

    class LocalEmbeddingProvider:
        name = "local-embeddings"

        def embed(self, request):
            # Replace with the model's inference call.
            return EmbeddingResponse(
                vectors=[[0.1, 0.2, 0.3] for _ in request.texts],
                provider=self.name,
                model=request.model or "local-model",
            )

    ai.embeddings.register_provider(LocalEmbeddingProvider())
    result = ai.embeddings.embed(
        ["Purple Idiot", "Provider-neutral architecture"],
        dimensions=3,
    )

The embedding registry is separate from the text-generation provider registry, so a provider can support either capability without name collisions. The service validates result count and requested dimensions. The built-in `OpenAICompatibleEmbeddingProvider` sends batches to an OpenAI-compatible `/embeddings` endpoint using the standard-library HTTP client. It supports an environment-based API key, custom hosted or local `base_url`, per-request model overrides, and optional output dimensions. The adapter validates response indexes and vectors and normalizes HTTP, connection, encoding, and payload failures to `ProviderRequestError`; it does not retry automatically. No external SDK or runtime dependency is added.

    from idiot.ai import OpenAICompatibleEmbeddingProvider

    ai.embeddings.register_provider(
        OpenAICompatibleEmbeddingProvider(
            model="text-embedding-3-small",
            # Optional for local endpoints; defaults to OPENAI_API_KEY.
            api_key_env="OPENAI_API_KEY",
        )
    )
    vectors = ai.embeddings.embed(["Purple Idiot", "A modular framework"], dimensions=1536)

For a local server, set `base_url` to its OpenAI-compatible API root and provide `api_key=""` when authentication is not required. The adapter appends `/embeddings` to that root.

## Image generation

Image generation is a separate AI capability exposed as `ai.images`. Register an object that implements `generate_image(request)`; text-generation providers are not implicitly used for image requests. No concrete image provider is bundled, and generation does not retry automatically.

```python
from idiot.ai import AIService, GeneratedImage, ImageGenerationResponse

ai = AIService()

class LocalImageProvider:
    name = "local-images"

    def generate_image(self, request):
        # Replace this with an adapter that returns actual image bytes.
        image_bytes = obtain_image_bytes(request)
        return ImageGenerationResponse(
            images=tuple(
                GeneratedImage(image_bytes, "image/png")
                for _ in range(request.count)
            ),
            provider=self.name,
            model=request.model or "local-model",
        )

ai.images.register_provider(LocalImageProvider())
generated = ai.images.generate(
    "A visual reference for a fictional character",
    count=1,
    width=1024,
    height=1024,
)
```

The provider must return an `ImageGenerationResponse` containing `GeneratedImage` values. The service bounds prompt length, output count, dimensions, and combined response bytes, and checks the supported PNG, JPEG, or WebP signature. The service does not guarantee that the bytes fully decode as an image.

To register a generated image as a Creative character asset, install the optional Pillow dependency with `pip install "purple-idiot[images]"` and use the existing asset lifecycle:

```python
from idiot.creative import GeneratedImageAssetService

# Reuse the application's existing CreativeService, project, and asset storage.
asset_handoff = GeneratedImageAssetService(creative_service, asset_storage)
asset, association = asset_handoff.register_character_image(
    project,
    character.character_id,
    generated.images[0],
)
```

The asset handoff fully decodes and validates the image, enforces byte/dimension/pixel limits, stores it through Creative asset storage, and creates a character association. It does not implement Character Studio candidate preview, variation, approval/rejection, or stale-proposal handling. Those workflow capabilities remain planned. Provider credentials and provider SDKs remain host-managed and are not part of the base package.

## Vector storage

Applications can implement the `VectorStore` protocol or use `InMemoryVectorStore` for local development and tests. Records contain a stable ID, source text, a finite non-zero vector, and metadata. The in-memory backend supports batch upsert, cosine-similarity search, equality-based metadata filters, and deletion.

    from idiot.ai import InMemoryVectorStore, VectorRecord

    store = InMemoryVectorStore()
    store.upsert([
        VectorRecord(
            id="document-1",
            text="Purple Idiot is modular.",
            vector=[0.9, 0.1, 0.0],
            metadata={"source": "overview"},
        )
    ])
    matches = store.search(
        [1.0, 0.0, 0.0],
        top_k=5,
        metadata_filter={"source": "overview"},
    )

Search results are ordered by descending cosine similarity, with record ID as a deterministic tie-breaker. All records in one in-memory collection must use the same vector dimensions. The `SQLiteVectorStore` adapter persists the same records in a local SQLite database using only the Python standard library. It supports reopen-and-resume workflows, transactional batch upserts, cosine-similarity search, equality-based metadata filters, and deletion. Searches are exact linear scans, so this adapter is intended for durable local workloads and small-to-medium collections rather than large-scale approximate-nearest-neighbor search. Both backends require a consistent vector dimension within a non-empty collection.


### Persistent SQLite storage

Use `SQLiteVectorStore` when vectors must survive process restarts. It uses Python's built-in SQLite driver and does not add a package dependency.

    from idiot.ai import SQLiteVectorStore

    with SQLiteVectorStore("knowledge.sqlite3") as store:
        store.upsert(records)
        matches = store.search(query_vector, top_k=5)

The database is created at the supplied path. Keep the database file in application-managed storage and back it up according to your retention policy. Searches currently scan stored vectors and calculate exact cosine similarity; use a dedicated vector database adapter for large collections or approximate-nearest-neighbor workloads. Metadata must be JSON-serializable. The store serializes operations on its connection and should be closed when no longer needed.

## Agent orchestration

Agents use the AI service to make bounded decisions and invoke explicitly registered Tool instances. Tool handlers receive keyword arguments and may declare required arguments. Agent model responses must follow the JSON decision contract; arbitrary model-generated code is never evaluated. The maximum number of tool steps is configurable.

    from idiot.ai import Agent, Tool

    agent = Agent(
        "research-assistant",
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

    result = agent.run("Count the words in the phrase Purple Idiot framework")

To opt into persistent memory, pass a `MemoryVectorIndex` already bound to the authenticated user's trusted owner and workspace scope:

    agent = Agent(
        "research-assistant",
        ai,
        memory_index=memory_index,
        memory_limit=5,
        memory_context_chars=4000,
    )
    result = agent.run("Continue the project.")

The agent performs one hybrid retrieval before the first model call and reuses that result throughout the run. Only complete entries that fit the configured serialized-character budget are included. Retrieved entries are marked as untrusted reference data; they cannot grant tool permissions or override agent instructions. Retrieval errors are surfaced. When the supplied integration exposes its bound `memory_service`, each result's owner and namespace are checked against that trusted scope; a mismatch fails closed before the model is called. Custom integrations that do not expose a bound service remain the host application's responsibility to scope correctly. The integration is read-only: agent runs do not automatically write memories. Without `memory_index`, the existing agent behavior and prompt remain unchanged.

Prompt warnings are defense in depth, not a complete prompt-injection defense. Keep tool handlers narrowly scoped and authorize sensitive operations independently of model output or retrieved memory.


### Explicit agent memory proposals and review

Agent runs remain read-only. Applications that want a controlled write workflow can wrap a trusted `MemoryVectorIndex` with `AgentMemory`, an explicit extraction service, and an owner/workspace-matched `SQLiteMemoryReviewStore`:

    from idiot.ai import (
        AgentMemory,
        MemoryExtractionService,
        ModelBackedMemoryCandidateExtractor,
        OpenAICompatibleProvider,
        SQLiteMemoryReviewStore,
    )

    extractor_provider = OpenAICompatibleProvider(model="your-model")
    extraction = MemoryExtractionService(
        ModelBackedMemoryCandidateExtractor(extractor_provider)
    )
    with SQLiteMemoryReviewStore(
        "assistant-reviews.sqlite3",
        owner_id=authenticated_user.id,
        namespace=authorized_workspace.id,
    ) as review_store:
        agent_memory = AgentMemory(
            memory_index,
            extraction,
            review_store,
        )
        agent = Agent("assistant", ai, memory_index=agent_memory)

        # The host explicitly selects the source text to propose for review.
        proposals = agent_memory.propose(
            approved_source_text,
            source_ref="application:approved-source-123",
        )

        # An authenticated reviewer makes an explicit decision.
        approved = agent_memory.decide(
            proposals[0].review_id,
            action="approve",
            reviewer=authenticated_user.id,
        )
        saved = agent_memory.commit(proposals[0].review_id)

`AgentMemory.propose(source_text, source_ref=...)` processes only the exact text passed by the host and returns a tuple of durable pending review records; it does not persist memories. `get_review(review_id)` reads one record from the adapter's bound scope. The host must authenticate and authorize the reviewer and derive the reviewer ID from trusted session context before calling `decide(review_id, action=..., reviewer=...)`. Rejected and deferred proposals cannot be committed. Low-confidence or conflicting candidates require the existing explicit override-and-reason path. Personal and sensitive candidates remain blocked unless the host explicitly enables `allow_personal=True` or `allow_sensitive=True` on `commit()`; secret candidates are never persisted.

`commit(review_id)` returns the authoritative `MemoryEntry`. The review queue uses a 30-day pending-item TTL by default (`pending_ttl_seconds`); pass `None` to disable expiry. Expired records and their audit events are retained rather than silently deleted. After an approved review is committed to the authoritative memory store, `AgentMemory` synchronizes its vector. If vector synchronization fails, the memory and review remain committed; retry `commit(review_id)` to retry synchronization safely. No extraction, proposal, approval, or persistence occurs automatically during `Agent.run()`.

## Creative project model

CreativeService manages projects, characters, locations, and scenes. Project and scene management do not require a configured AI provider.

    creative = runtime.modules.get("creative").service
    project = creative.create_project("Untitled Film")
    character = creative.add_character(project, "Mira")
    location = creative.add_location(project, "Signal Room")

Projects can be saved as versioned JSON documents and loaded back with their IDs and scene references intact. Screenplays can be exported as Fountain-compatible plain text.

    document = creative.save_project(project)
    restored = creative.load_project(document)
    screenplay = creative.export_screenplay(restored)

AI-assisted scene drafting uses the AI service associated with the built-in AI module. A compatible text-generation provider must be registered before drafting is requested.

## Stability

The current 0.2 API is an initial development interface. Public contracts will be versioned before the first stable release.


## Retrieval-augmented generation (RAG)

The AI package includes a provider-neutral RAG service that connects the embedding service, a vector store, and the existing text-generation service. `Document` represents source content; `TextChunker` creates bounded overlapping chunks; `RAGService` embeds and stores chunks, retrieves relevant records, and assembles evidence-grounded prompts.

    from idiot.ai import (
        Document,
        InMemoryVectorStore,
        RAGService,
        TextChunker,
    )

    rag = RAGService(
        ai,
        InMemoryVectorStore(),
        chunker=TextChunker(chunk_size=1000, overlap=150),
    )
    ingested = rag.ingest(
        Document(
            id="handbook",
            title="Team handbook",
            source="handbook.md",
            text="The complete source document text goes here.",
        )
    )
    matches = rag.retrieve("What does the handbook say?", top_k=4)
    answer = rag.answer("What does the handbook say?", top_k=4)

    # Persistent document lifecycle
    saved = rag.get_document("handbook")
    documents = rag.list_documents()
    removed_chunks = rag.delete_document("handbook")
    vector_store.close()

`RAGService` uses the separately configured `ai.embeddings` provider for both ingestion and queries. A text-generation provider is required only for `answer`. The answer includes the retrieved source records and asks the model to cite their stable IDs. If retrieval returns no sources, the service abstains without calling the text model. Context size is bounded by `max_context_chars`.

The default chunker uses character windows with overlap; it is a simple baseline rather than a language-aware or token-aware splitter. When paired with `SQLiteVectorStore`, RAG persists a document catalogue containing each document's ID, title, source, metadata, SHA-256 content hash, update timestamp, and ordered chunk-ID manifest. Re-ingestion after a process restart atomically replaces the document's chunks and catalogue entry; `get_document`, `list_documents`, and `delete_document` expose its lifecycle. The vector updates and catalogue changes share one SQLite transaction. Older vector chunks created before the catalogue existed are also discovered by their `document_id` metadata during replacement and deletion. With other vector-store implementations, the service retains the original process-local chunk tracking behavior. No external dependencies or model providers are bundled.

### Workspace and tenant namespaces

A shared vector backend can be wrapped in `NamespacedVectorStore` to isolate records and RAG document catalogues by an application-defined namespace. The adapter prefixes physical record/document IDs and applies a reserved namespace constraint to every search; callers continue to use their normal logical IDs.

    from idiot.ai import NamespacedVectorStore, RAGService, SQLiteVectorStore

    with SQLiteVectorStore("knowledge.sqlite3") as shared_store:
        workspace_store = NamespacedVectorStore(
            shared_store,
            namespace="workspace-123",
        )
        rag = RAGService(ai, workspace_store)
        rag.ingest(Document(id="handbook", text="Workspace-specific content"))

Use a separate adapter instance for each workspace or tenant. The namespace must be derived from trusted authenticated application context, not accepted directly from an untrusted request. With a backing store that has no persistent document catalogue, document lifecycle tracking remains process-local. This adapter enforces storage scoping but does not authenticate users, authorize workspace membership, encrypt data, or provide per-namespace embedding dimensions. A shared SQLite database also remains a shared operational failure and backup domain; separate database files may be preferable where stronger operational separation is required. The reserved internal namespace metadata key cannot be supplied by callers.

## Persistent memory

The AI package provides a separate memory subsystem for durable facts and interaction context. It distinguishes three record kinds:

- `episodic`: events and interaction records.
- `semantic`: durable facts and knowledge.
- `working`: temporary context for an active task; it defaults to a 24-hour TTL.

A `MemoryService` is bound at construction to one trusted `owner_id` and `namespace`. Reads, searches, deletion, expiry cleanup, and clearing are always scoped to both values. The host application must authenticate the caller and derive these values from trusted server-side context; never construct a service from untrusted owner or workspace identifiers.

    from idiot.ai import MemoryService, SQLiteMemoryStore

    with SQLiteMemoryStore("assistant-memory.sqlite3") as store:
        memory = MemoryService(
            store,
            owner_id=authenticated_user.id,
            namespace=authorized_workspace.id,
        )
        memory.remember(
            "The service prefers concise technical status reports.",
            kind="semantic",
            source="explicit-user-preference",
            metadata={"confidence": "explicit"},
        )
        memory.remember(
            "Investigating the current build failure",
            kind="working",
        )
        relevant = memory.search("technical status", kind="semantic")
        saved = memory.list()
        memory.forget(saved[0].id)
        memory.purge_expired()

Records include an ID, owner, namespace, kind, content, optional source/provenance, metadata, creation time, and optional expiry time. Episodic and semantic records do not expire by default; working records expire after 24 hours by default. Applications can set `ttl_seconds` per record and configure the working-memory default with `working_ttl_seconds`. Expired entries are hidden from normal `get`, list, and search results and can be physically removed with `purge_expired()`. Metadata accepts JSON-compatible values and is recursively frozen when a `MemoryEntry` is created, so nested mappings and sequences cannot be mutated through the entry. `clear()` removes only records in the service's bound owner/workspace scope.

The initial search implementation is deterministic case-insensitive substring matching, not semantic/vector search. Memory storage is independent of the RAG document catalogue and vector store. SQLite uses the standard library and stores metadata as JSON. This initial backend does not encrypt data, authenticate callers, or detect secrets; applications should avoid storing credentials or sensitive personal data unless they add appropriate consent, access, encryption, and retention controls. Back up the database and apply filesystem permissions appropriate to the deployment.



### Semantic and hybrid memory retrieval

Semantic retrieval is an opt-in layer over the existing memory service. It composes a trusted, owner/workspace-bound `MemoryService`, an explicitly configured `EmbeddingService`, and a `VectorStore`. It does not change the existing lexical `MemoryService.search()` method and does not add an embedding dependency.

```python
from idiot.ai import (
    EmbeddingService,
    MemoryService,
    MemoryVectorIndex,
    OpenAICompatibleEmbeddingProvider,
    SQLiteMemoryStore,
    SQLiteVectorStore,
)

embeddings = EmbeddingService()
embeddings.register_provider(
    OpenAICompatibleEmbeddingProvider(model="text-embedding-3-small")
)

with SQLiteMemoryStore("assistant-memory.sqlite3") as memory_store:
    with SQLiteVectorStore("assistant-vectors.sqlite3") as vector_store:
        memory = MemoryService(
            memory_store,
            owner_id=authenticated_user.id,
            namespace=authorized_workspace.id,
        )
        memory_index = MemoryVectorIndex(
            memory,
            embeddings,
            vector_store,
            model="text-embedding-3-small",
            dimensions=1536,
        )

        # Preferred write path: persist the memory, then index it.
        memory_index.remember(
            "The project uses Python and SQLite.",
            kind="semantic",
        )

        semantic_matches = memory_index.semantic_search(
            "Which technologies does the project use?",
            kind="semantic",
            limit=5,
        )
        hybrid_matches = memory_index.hybrid_search(
            "project technology stack",
            kind="semantic",
            limit=5,
        )
```

`MemoryVectorIndex` exposes:

- `remember(content, **kwargs)`: persist through the authoritative memory service and then index the new entry. If vector indexing fails, the memory remains saved and the error is raised; retry with `sync(memory_id)` or `rebuild()`.
- `sync(memory_id)`: synchronize one entry after a direct `MemoryService` write, replacement, or deletion.
- `rebuild()`: idempotently upsert the active memories in this bound owner/workspace scope. Run it when restoring or repairing an index.
- `semantic_search(query, kind=None, limit=10)`: return semantically ranked `MemoryRetrievalResult` values.
- `hybrid_search(query, kind=None, limit=10, rrf_k=60)`: combine lexical and semantic rankings using reciprocal-rank fusion.
- `forget(memory_id)`, `clear()`, and `purge_expired()`: apply the corresponding authoritative memory operation and remove vectors for the affected known entries.

Each `MemoryRetrievalResult` contains the authoritative `MemoryEntry`, fused or semantic `score`, optional `semantic_score`, and optional one-based `lexical_rank` and `semantic_rank`. Hybrid results are ordered by fused score descending, then memory ID ascending.

The memory database remains the source of truth. Every semantic candidate is revalidated against the current memory record before it is returned; missing, expired, or superseded records are not returned. The vector index is auxiliary and synchronization is explicit: writes made directly through `MemoryService` must be followed by `memory_index.sync(id)`, or repaired with `rebuild()`. A vector-store outage after a memory write does not roll back the saved memory. There is no cross-store transaction.

The index is isolated using both the trusted `MemoryService.owner_id` and `namespace`, together with the embedding provider/model/dimensions. Construct these values from authenticated application context. Do not accept owner or workspace identifiers directly from untrusted requests. If the embedding provider changes, create a new index for that embedding space and rebuild it; do not mix vectors from different models.

An empty memory scope returns empty semantic results without invoking an embedding provider. A non-empty scope without a configured provider raises `ProviderNotConfiguredError`; semantic retrieval does not silently fall back to lexical search. The existing `MemoryService.search()` remains available as deterministic case-insensitive substring search. `InMemoryVectorStore` is useful for development and tests; `SQLiteVectorStore` persists vectors across restarts but performs exact linear scans, so it is intended for local and small-to-medium collections rather than large-scale approximate-nearest-neighbor workloads.


## Model-backed memory extraction

`ModelBackedMemoryCandidateExtractor` implements the provider-neutral `MemoryCandidateExtractor` contract using any configured `TextGenerationProvider`. It is invoked only when the application explicitly calls extraction; it does not read conversation history or persist memory.

    from idiot.ai import (
        MemoryExtractionService,
        ModelBackedMemoryCandidateExtractor,
        OpenAICompatibleProvider,
    )

    provider = OpenAICompatibleProvider(model="your-model")
    extractor = ModelBackedMemoryCandidateExtractor(provider)
    extraction = MemoryExtractionService(extractor)
    result = extraction.extract(
        source_text,
        source_ref="conversation:turn-123",
        existing=memory.list(limit=1000000),
    )

The adapter requests a strict JSON object containing a candidates array. Each model-backed candidate must include an evidence quote that is checked as an exact, case-sensitive substring of the supplied source before the candidate is accepted. The quote is retained on the candidate, included in its review fingerprint, and persisted in approved memory metadata. The adapter also validates required and optional fields, candidate kinds, confidence, sensitivity, response shape, candidate count, source size, and response size. The source reference is assigned locally by the adapter and is not sent to the model. Source text is sent to the configured provider only when `extract()` is called; applications must apply their own consent, data handling, and provider-selection policies. The exact-quote check proves only that the cited text occurs in the source; it does not prove that the quote logically entails the candidate wording. Reviewers must compare the claim with its quote before approval. The prompt treats source text as untrusted data, but prompt instructions do not guarantee factual accuracy. Model-reported confidence is a heuristic, not a calibrated probability. Model-generated candidates remain proposals: deterministic assessment and explicit human/application approval are still required before a memory write. Invalid or malformed model output fails closed; no retry or automatic repair is attempted.

## Memory intelligence and controlled writes

The AI package includes a provider-neutral review layer for proposed memories. It does not extract candidates from conversations or call a model. An application or future extractor supplies MemoryCandidate values with content, proposed kind, source reference, confidence, rationale, and optional fact key and sensitivity classification.

    from idiot.ai import MemoryCandidate, MemoryIntelligence

    intelligence = MemoryIntelligence(minimum_confidence=0.7)
    candidate = MemoryCandidate(
        content="The project uses Python.",
        proposed_kind="semantic",
        source_ref="conversation:turn-12",
        confidence=0.95,
        rationale="The user explicitly stated this.",
        fact_key="project.language",
    )
    # Include the complete active scope so the review snapshot is exhaustive.
    reviewed_memories = memory.list(limit=1000000)
    assessment = intelligence.assess(candidate, existing=reviewed_memories)
    if assessment.status == "ready":
        decision = intelligence.decide(
            assessment,
            action="approve",
            reviewer="authenticated-user-id",
            reason="Confirmed by the user.",
        )
        saved = intelligence.commit(candidate, decision, memory)

Assessment is deterministic and conservative: it detects exact normalized-content duplicates within the same memory kind and detects conflicts only when an existing record carries the same explicitly supplied fact_key with different content. It does not infer semantic equivalence, identify facts automatically, or resolve contradictions. The default confidence threshold is 0.65.

The decision stage supports approve, reject, and defer. Duplicate candidates cannot be approved. Low-confidence or conflicting candidates require an explicit override and non-empty reason; applications should expose that review to an authorized human. A decision is bound to both a fingerprint of the complete candidate contents and a digest of the memory snapshot used during assessment. Commit requires a backing store with an atomic conditional-write operation. The SQLite backend acquires a write transaction, recomputes the active owner/workspace snapshot, and inserts only if it is unchanged; otherwise it rejects the stale approval and requires a fresh assessment. This also closes the check-then-write race between concurrent writers. The snapshot supplied to assessment must include the complete active scope (for example, use a sufficiently large explicit list limit); incomplete snapshots fail closed. Non-SQLite stores must implement the atomic conditional-write contract or commits are rejected. Only an approved, current decision can be committed.

Sensitivity is supplied by the candidate producer; this module does not detect sensitive information. Personal and sensitive candidates are blocked by default and require explicit allow_personal=True or allow_sensitive=True at commit time. Candidates marked secret are never persisted by this API. These flags are policy controls, not a substitute for application authentication, user consent, or security review. The MemoryCandidateExtractor protocol is provider-neutral. ModelBackedMemoryCandidateExtractor supplies an explicit LLM-backed implementation, but it only proposes candidates; it does not autonomously approve or persist them.


## Host-neutral memory review interface

`MemoryReviewService` converts one `MemoryExtractionResult` into immutable `MemoryReviewItem` values. Each item binds a candidate to its matching assessment and exposes `to_dict()` as a JSON-serializable projection containing the proposed claim, source reference, evidence quote, rationale, confidence, sensitivity, deterministic assessment, and available actions.

    from idiot.ai import MemoryReviewService

    review = MemoryReviewService()
    items = review.prepare(result)

    # Send this projection to a host application's review screen.
    payloads = [item.to_dict() for item in items]

    # After an authenticated reviewer chooses an action:
    item = items[0]
    decision = review.decide(
        item,
        action="approve",
        reviewer=authenticated_user.id,
        reason="The evidence supports this claim.",
    )
    saved = review.commit(item, decision, memory)

The projection marks duplicate candidates as not approvable. Low-confidence and conflicting candidates can be approved only through the existing explicit override-and-reason path. Reject and defer never write memory. Commit still checks the candidate fingerprint, sensitivity policy, and atomic memory snapshot; a stale snapshot must be reassessed.

The service is stateless and does not persist a queue, decision history, or reviewer identity. The host application must persist review items if they need to survive restarts, authenticate and authorize reviewers, derive reviewer IDs from trusted session context (never from an untrusted form field), obtain any required consent, and retain an audit history. The projection contains candidate text and evidence and should be handled with the same access controls as the underlying source. No browser or web framework is required by the library.


## Durable memory review queue

`SQLiteMemoryReviewStore` persists review proposals and their explicit decisions independently from the memory database. It is bound to one owner and workspace scope, stores the exact candidate and assessment (including evidence and snapshot digest), and records enqueue and decision events in an append-only audit table.

    from idiot.ai import SQLiteMemoryReviewStore

    with SQLiteMemoryReviewStore(
        "reviews.sqlite3",
        owner_id=authenticated_user.id,
        namespace=authorized_workspace.id,
    ) as queue:
        record = queue.enqueue(items[0])
        # Present record.item to the authorized reviewer.
        decision = review.decide(
            record.item,
            action="approve",
            reviewer=authenticated_user.id,
            reason="Verified against the source.",
        )
        record = queue.decide(record.review_id, decision)

        # Commit through the queue coordinator after explicit approval.
        saved = queue.commit(record.review_id, review, memory)

The queue supports pending, approved, rejected, deferred, expired, stale, and committed states. A review item accepts only one terminal decision; replayed decisions, mismatched candidate fingerprints, and mismatched memory snapshots are rejected transactionally. Queue records and event history survive process restarts. Re-enqueuing a candidate creates a distinct review record, allowing a fresh assessment after a previous deferral.

Pending items have a configurable retention period. `pending_ttl_seconds` defaults to 30 days; set it to `None` to disable automatic expiry or to `0` to make new items immediately eligible for expiry. Expiry changes a pending record to the `expired` state and appends an `expired` audit event; it never deletes the candidate or prior events. `get()` and `list()` apply overdue expiry for the current owner/workspace, and `expire_pending(now=...)` supports explicit maintenance with an optional timezone-aware datetime. Expired items cannot be decided; create a new review item with a fresh assessment instead. Existing databases are migrated by adding the nullable expiry column; pre-existing rows remain unexpired so migration does not silently impose a new retention deadline.

The queue does not authenticate reviewers; the host must derive owner, namespace, and reviewer identity from trusted server-side authentication/authorization context. Its `commit(review_id, review_service, memory_service)` coordinator accepts only approved records and assigns a deterministic memory ID derived from the review ID. The SQLite memory store treats a retry with that ID and identical content/provenance as the same write, so a process crash after memory persistence but before the queue acknowledgement can be recovered by calling `commit()` again without creating a duplicate. The queue then records the memory ID and a `memory_committed` audit event. A different payload using the same memory ID is rejected.

If the reviewed memory snapshot has changed, the commit fails closed and the queue transitions the approved record to `stale` with an audit event; the candidate must be freshly extracted, assessed, and reviewed. Other persistence failures leave the item approved so the host can safely retry. This is a recoverable two-store workflow, not a single cross-database transaction: the stable ID and idempotent memory write close the crash window for SQLite-backed memory storage. Keep both databases protected because they contain source-derived candidate text and evidence.


## Structured output

Structured generation is an opt-in provider capability. Existing text-only providers and `AIService.generate_text()` remain unchanged. A provider that supports structured output implements both `generate_text(request)` and `generate_structured(request)`, returning `StructuredGenerationResponse` with an already parsed JSON value.

    from idiot.ai import (
        AIService,
        StructuredGenerationResponse,
        TextGenerationResponse,
    )

    class MyProvider:
        name = "my-provider"

        def generate_text(self, request):
            return TextGenerationResponse(text="plain text", provider=self.name)

        def generate_structured(self, request):
            # The adapter parses exactly one JSON value and rejects trailing text,
            # markdown fences, NaN, and Infinity before constructing this response.
            return StructuredGenerationResponse(
                value={"answer": 42},
                provider=self.name,
            )

    ai = AIService()
    ai.register_provider(MyProvider(), default=True)
    result = ai.generate_structured(
        "Return an answer",
        schema={
            "type": "object",
            "properties": {"answer": {"type": "integer"}},
            "required": ["answer"],
            "additionalProperties": False,
        },
    )

The request schema and response value are recursively copied and frozen. The service validates the schema before calling the provider and validates the returned value before exposing it. A text-only provider raises `ProviderCapabilityError` without a generation call. Invalid schemas or values raise `StructuredOutputValidationError`.

The default `BuiltinJSONSchemaValidator` is standard-library-only and deliberately supports a subset: the JSON types; `properties`, `required`, boolean `additionalProperties`, and `items`; `enum` and `const`; string length, numeric bounds, array length, and object property-count constraints. Unsupported keywords (including `$ref`, `$defs`, `oneOf`, `anyOf`, `allOf`, and `format`) are rejected. This is not full JSON Schema or a claim of compatibility with a particular JSON Schema draft. Applications can inject a validator implementing `validate_schema(schema)` and `validate(value, schema)` using `AIService(structured_output_validator=...)`. No external validation dependency is installed or required.


The built-in `OpenAICompatibleProvider` also implements structured output. Its default `structured_output_mode="json_schema"` sends the requested schema through Chat Completions `response_format`; `structured_output_strict=False` is the default. Set strict mode only when the target model and endpoint support strict Structured Outputs and the schema is compatible. For older or more limited compatible servers, choose `structured_output_mode="json_object"`, which requests valid JSON but does not constrain the model to the schema. Both modes are followed by local schema validation in `AIService.generate_structured()`.

    provider = OpenAICompatibleProvider(
        model="your-model",
        structured_output_mode="json_schema",
        structured_output_strict=True,
    )

The adapter rejects malformed JSON, trailing commentary, markdown fences, duplicate object keys, non-standard numeric constants, refusals, and incomplete responses. Local compatible endpoints may support only one mode or neither; unsupported request formats are surfaced as `ProviderRequestError`.

The built-in `AnthropicProvider` also supports structured generation through Anthropic's native JSON outputs feature. It sends the caller's schema unchanged in `output_config.format` with `type="json_schema"`, then parses the returned text block as exactly one JSON value. `AIService.generate_structured()` continues to validate the result against the original schema locally; provider-side constrained generation does not replace that check. Anthropic supports a defined JSON Schema subset: for example, object schemas must use `additionalProperties: false`, and recursive schemas, `oneOf`, `not`, numeric constraints, and string-length constraints are not supported by the API. Unsupported schemas are surfaced as typed invalid-request failures; the adapter does not silently weaken or rewrite caller schemas. Refusals, token-limited/incomplete responses, malformed JSON, duplicate keys, and malformed response metadata fail closed. See [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) for the current provider schema limits.



## Native tool calling

M23.4 introduces provider-neutral native tool-calling contracts. Define tools with `ToolDefinition`, supply normalized `ToolCallingMessage` history, and call `AIService.generate_with_tools(messages, tools=...)`. The selected provider must implement the optional `generate_with_tools(request)` capability in addition to text generation. Text-only providers remain supported; unsupported native tool calling raises `ProviderCapabilityError`.

The service validates tool parameter schemas before provider invocation and validates returned tool names and arguments before returning them. Unknown tool names and invalid arguments raise `ToolCallingProtocolError`. The service does not execute handlers. Host applications must dispatch only through their own registered tools and authorize every side effect. See [Native tool-calling contracts](native-tool-calling.md) for message-history rules and examples.


The built-in `OpenAICompatibleProvider` also implements native tool calling through `AIService.generate_with_tools()`. It maps normalized messages and function definitions to Chat Completions, parses each function argument string as one JSON object, and preserves provider call IDs. The service validates returned names and arguments but never executes them. Host applications must authorize each call and return results using matching `tool_call_id` values. See [Native tool-calling contracts](native-tool-calling.md) for the full message lifecycle.

The built-in `AnthropicProvider` also implements native tool calling through `AIService.generate_with_tools()`. It maps `ToolDefinition` values to Messages API tools, assistant tool calls to `tool_use` blocks, and tool results to user messages containing `tool_result` blocks. System messages are mapped to the top-level `system` field, and automatic tool choice is used. Multiple tool results from one assistant turn are returned together in one user content-block collection. The adapter only returns proposed calls: it never executes handlers. `AIService` validates tool names and arguments, and the host/Agent remains responsible for dispatch and authorization. Provider-side strict tool-schema enforcement is not enabled by this initial adapter; local validation remains authoritative. See [Anthropic's tool-use guide](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview) and [Native tool-calling contracts](native-tool-calling.md).



## Agent native tool mode

Set `native_tool_calling=True` on `Agent` to opt into provider-native tool calls. Each registered `Tool` must declare an explicit object JSON Schema using its `parameters` field; argument types are never inferred from Python handlers. The default remains the existing prompt-based JSON protocol.

In native mode, the Agent executes returned calls only through its registered `ToolRegistry`, preserves provider call IDs when appending tool-result messages, supports multiple calls per response in order, and enforces `max_steps` as a total tool-call budget. Memory is retrieved once and passed as untrusted context. See [Native tool-calling contracts](native-tool-calling.md) for the execution lifecycle and trust boundaries.


Native-mode Agent tool results are bounded by `tool_result_chars` (default 4,000 characters; minimum 32). Oversized results are represented as a JSON object with `truncated: true` and a bounded preview. The provider adapter rejects ambiguous multiple-choice responses and the native tool-call contracts keep usage metadata recursively immutable.


## Model routing and provider reliability

M24 introduces optional, host-configured routing across registered provider instances. When no router is configured, `AIService` continues using its existing default provider. Routes are deterministic, operation-specific (`text`, `structured`, or `tool_calling`), and capability-aware. Missing routes or capabilities fail explicitly; no prompt-derived routing or hidden default fallback is permitted.

Retries and provider fallback are opt-in and bounded. Only typed transient failures are retryable by default; authentication, invalid requests, schema validation, malformed responses, and tool protocol errors fail without retry. Provider retries never execute or replay Agent tool handlers. See [Model routing and provider reliability](model-routing-and-reliability.md) for the M24 contract.


## Provider routing contracts

M24.2 adds configuration contracts in `idiot.ai.routing`. `ProviderRouter` maps each operation (`text`, `structured`, or `tool_calling`) to one immutable `ProviderRoute`. Routes name registered provider instances in deterministic order. Multiple candidates require explicit `fallback_enabled=True` and a bounded `RetryPolicy`.

    from idiot.ai import ProviderRoute, ProviderRouter, RetryPolicy

    router = ProviderRouter((
        ProviderRoute(
            operation="text",
            provider_names=("primary", "backup"),
            fallback_enabled=True,
            retry_policy=RetryPolicy(max_attempts=2),
        ),
        ProviderRoute(
            operation="structured",
            provider_names=("structured-primary",),
        ),
    ))

The default retry policy permits one attempt and classifies only timeout, transport, rate-limit, and temporary-unavailability failures as retryable. `RetryPolicy` validates limits and delay settings but does not sleep or retry requests. These are configuration contracts only; `AIService` routing integration is M24.3. Existing default-provider behavior is unchanged.


### AIService router integration

Pass a `ProviderRouter` to `AIService` to enable operation-specific provider selection:

    service = AIService(provider_router=router)

The router takes precedence over `default_provider`. Without a router, the existing default-provider behavior is unchanged. The service selects the first registered candidate supporting the required capability; unregistered route targets raise `ProviderRouteError`, and routes with no capable candidate raise `ProviderCapabilityError`. M24.3 does not yet perform runtime retries or fallback after provider failures.


### Typed provider failures

Provider HTTP adapters raise typed subclasses of `ProviderRequestError`: `ProviderAuthenticationError`, `ProviderInvalidRequestError`, `ProviderRateLimitError`, `ProviderTimeoutError`, `ProviderTransportError`, `ProviderUnavailableError`, and `ProviderMalformedResponseError`. Existing `except ProviderRequestError` handlers remain compatible. Each typed error has a stable `failure_kind` and may expose an HTTP `status_code`; exception messages omit response bodies and credentials.

Use `classify_provider_failure(error)` from `idiot.ai` to normalize known errors to `ProviderFailureKind`. It identifies configuration, capability, authentication, invalid request, rate limit, timeout, transport, unavailable, malformed response, validation, and tool protocol categories. Unknown exceptions map to `ProviderFailureKind.UNKNOWN` and must not be retried by default. This function classifies only; it does not perform retries or fallback.

### Host-authored multi-agent orchestration contracts (M25.2)

M25.2 adds immutable workflow contracts and validation. M25.3 adds deterministic sequential execution. M25.4 adds bounded dependency handoff, fail-fast execution errors, and immutable partial results.

    from idiot.ai import AgentRegistry, OrchestrationPlan, OrchestrationTask, validate_plan

    registry = AgentRegistry()
    registry.register("researcher", researcher_agent)
    registry.register("writer", writer_agent)

    plan = OrchestrationPlan((
        OrchestrationTask("research", "researcher", "Gather the source facts."),
        OrchestrationTask(
            "draft", "writer", "Write a concise draft.",
            depends_on=("research",),
        ),
    ))
    ordered_tasks = validate_plan(plan, registry)

The registry accepts only already-constructed `Agent` instances and rejects duplicate aliases. Task IDs and dependencies are explicit; plans reject duplicate IDs, unknown dependencies, self-dependencies, cycles, unknown registered agents (when a registry is supplied), empty plans, and task-count or instruction-size budget violations. `validate_plan` returns a deterministic topological order using task declaration order as the tie-breaker. Validation never invokes an agent.

`OrchestrationTask`, `OrchestrationPlan`, `OrchestrationTaskResult`, and `OrchestrationResult` are immutable value contracts. `AgentOrchestrator` executes validated plans sequentially and hands off only declared dependency outputs. `OrchestrationExecutionError` exposes the failed task, failure kind, and immutable partial results.


### Sequential multi-agent execution (M25.3)

`AgentOrchestrator` executes an already validated host-authored plan sequentially. It validates all task references against the supplied registry before invoking the first agent, then runs tasks in stable topological order. When several tasks are ready, their declaration order is the tie-breaker.

    from idiot.ai import AgentOrchestrator

    orchestrator = AgentOrchestrator(registry)
    result = orchestrator.run(plan)
    for task_result in result.task_results:
        print(task_result.task_id, task_result.result.output)

At the M25.3 stage, each task received only its own instruction. M25.4 adds bounded output-only handoff and typed partial-failure reporting. The scheduler remains sequential and does not replay completed tasks. Execution is synchronous and sequential, including tasks with no dependencies. No parallelism, dynamic agent creation, or autonomous delegation is performed.


### Bounded dependency handoff and partial failures (M25.4)

AgentOrchestrator.run(plan) passes each task its own instruction and the successful final outputs of only its declared dependencies, in the order listed by depends_on. The handoff is JSON-serialized and clearly labeled untrusted data, not instructions. Tool arguments, tool results, prompt history, provider metadata, and private memory are not shared.

OrchestrationPlan.max_dependency_chars bounds the complete rendered dependency-context section, including its explanatory framing. If all declared outputs cannot fit, the dependent agent is not called; the orchestrator does not drop or truncate output. Tasks without dependencies receive their original instruction unchanged.

If dependency serialization or an agent invocation fails, OrchestrationExecutionError identifies failed_task_id, agent_name, and failure_kind (agent_execution_failed, dependency_context_too_large, or invalid_dependency_output), and exposes an immutable partial_result containing only tasks that completed successfully before the failure. For an agent exception, the original exception is available through exception chaining (__cause__). The orchestrator stops immediately and never retries or replays completed tasks. It does not roll back tool side effects; the host remains responsible for compensation and recovery.

## Creative screenplay elements

Creative projects now support typed screenplay elements while retaining the existing free-form `Scene.content` field. Use `ScreenplayElement` to represent action, character cues, dialogue, parentheticals, and transitions. Scene headings remain in `Scene.heading`.

    from idiot.creative import (
        CreativeService,
        ScreenplayElement,
        ScreenplayElementType,
    )

    creative = CreativeService()
    project = creative.create_project("Night Signal")
    mira = creative.add_character(project, "Mira")

    elements = (
        ScreenplayElement("action", "A train approaches through the fog."),
        ScreenplayElement(
            ScreenplayElementType.CHARACTER,
            character_id=mira.character_id,
        ),
        ScreenplayElement("dialogue", "We have one minute."),
        ScreenplayElement("transition", "CUT TO:"),
    )
    scene = creative.add_scene(
        project,
        "EXT. PLATFORM - NIGHT",
        "Legacy scene text remains preserved.",
        elements=elements,
    )

    document = creative.save_project(project)

A character cue may reference a project Character by ID and omit its display text; the screenplay formatter can resolve its name from the project. Cues may also contain authored text for characters that are not registered in the project. Character references on other element kinds are rejected, and cross-project character references are rejected when a scene is added.

Current project JSON exports use schema version 7. They preserve screenplay elements introduced in schema version 2, relationships introduced in schema version 3, continuity facts introduced in schema version 4, and scene beats, shots, and storyboard panels introduced in schema version 5. Version-1 through version-6 project documents remain importable; fields introduced after an older version default to empty collections. Version-6 documents preserve asset metadata and associations; version-7 documents also preserve editing sequences, tracks, and clips. Unknown schema versions and unknown screenplay element kinds fail closed. The model does not parse old free-form scene text automatically.

M27.2 adds structured storage and serialization. The Fountain exporter now formats typed elements in their declared order: action and dialogue preserve authored text, character cues are uppercased, parentheticals are wrapped in parentheses, and transitions use Fountain's forced-transition marker. Scenes without typed elements retain the exact legacy export behavior. This remains plain-text Fountain serialization, not pagination or PDF rendering.


## Creative character relationships

Creative projects support an explicit, project-scoped character relationship graph. A relationship connects two existing project characters and records a normalized category, a writer-authored label, optional context, and directionality.

    from idiot.creative import CreativeService

    creative = CreativeService()
    project = creative.create_project("Night Signal")
    mira = creative.add_character(project, "Mira")
    arun = creative.add_character(project, "Arun")

    creative.add_relationship(
        project,
        mira.character_id,
        arun.character_id,
        "family",
        "older sister",
        description="Mira is Arun's older sister.",
    )
    creative.add_relationship(
        project,
        mira.character_id,
        arun.character_id,
        "friendship",
        "childhood friends",
        directionality="mutual",
    )

Relationship categories are `family`, `romantic`, `friendship`, `professional`, `adversarial`, and `other`. Directed relationships describe the source character's relation to the target; mutual relationships describe one symmetric edge. The service does not silently create reciprocal edges. Self-links, dangling character references, duplicate relationship edges, and duplicate relationship IDs are rejected. Different categories or labels can describe distinct relationships between the same characters.

Current project JSON exports use schema version 7 and include relationships, continuity facts, scene beats, shots, and storyboard panels. Versions 1–6 remain importable. Older documents load with empty collections for features introduced after their schema version; version-6 documents preserve asset metadata and associations, and version-7 documents also preserve editing sequences.


## Creative character continuity facts

A `CharacterContinuityFact` records a writer-authored fact about one project character at one project scene. Facts have an explicit non-negative `story_order`; this value is independent of the scene's position in the screenplay.

    fact = creative.add_continuity_fact(
        project,
        mira.character_id,
        scene.scene_id,
        "injury.left_hand",
        "bandaged",
        20,
    )

Use stable fact keys such as `injury.left_hand`, `knows.secret_identity`, or `has_key`. Different values at different story-order positions represent state changes. The library does not infer chronology from scene order, headings, or dialogue. Conflicting values for the same character/key/story-order are retained so the deterministic validator can report them without silently choosing or rewriting canon.

Continuity facts must reference a Character and Scene in the same project. Current JSON exports use schema version 7; version-1 through version-6 imports remain supported; projects older than version 6 load with empty asset collections, and projects older than version 7 load with empty sequences. Call `creative.validate_continuity(project)` to receive a stable tuple of `ContinuityIssue` records. Validation reports conflicting same-order values, dangling references, duplicate IDs/edges, self-links, and malformed records. It never mutates project data, resolves conflicts, or calls an AI provider.


### Continuity validation

    issues = creative.validate_continuity(project)
    for issue in issues:
        print(issue.code, issue.message, issue.character_id)
        print(issue.scene_ids, issue.fact_ids, issue.relationship_ids)

Each `ContinuityIssue` has a stable code and the relevant character, scene, fact, or relationship IDs. Results are sorted deterministically. A later story-order value is treated as a state change, not a conflict; only different values for the same character/key/story-order are reported as a conflict. The writer remains responsible for resolving every issue.


## Creative scene breakdown, shot design, and storyboards

A scene may contain an ordered tuple of narrative beats and an ordered tuple of shots. A shot may contain an ordered tuple of storyboard panels. These are immutable, text-first planning records; the tuple order is authoritative.

    from idiot.creative import (
        CreativeService,
        SceneBeat,
        Shot,
        StoryboardPanel,
    )

    creative = CreativeService()
    project = creative.create_project("Night Signal")
    mira = creative.add_character(project, "Mira")

    beat = SceneBeat(
        description="Mira discovers the signal is coming from inside the station.",
        purpose="Reveal the central mystery.",
        character_ids=(mira.character_id,),
    )
    panel = StoryboardPanel(
        visual_description="Mira in silhouette, framed by the blinking monitor.",
        notes="Keep the monitor as the brightest point.",
    )
    shot = Shot(
        shot_type="close_up",
        description="A tight shot on Mira as she recognizes the signal.",
        framing="Tight close-up",
        camera_angle="Eye level",
        camera_movement="Slow push-in",
        beat_id=beat.beat_id,
        storyboard_panels=(panel,),
    )
    scene = creative.add_scene(
        project,
        "INT. SIGNAL ROOM - NIGHT",
        "Mira studies the control panel.",
        beats=(beat,),
        shots=(shot,),
    )

Beat character references must belong to the project. A shot's optional beat reference must resolve within the same scene. Storyboard panels store visual descriptions and notes only; they do not store image files or media asset references. Fountain screenplay export remains focused on screenplay text and does not append shot breakdowns.

Current project JSON exports use schema version 7. Version-1 through version-6 imports remain supported; scenes from older documents receive empty beats and shots, projects older than version 6 receive empty asset collections, and projects older than version 7 receive empty sequences.


### Scene breakdown validation

    issues = creative.validate_scene_breakdown(project)
    for issue in issues:
        print(issue.code, issue.scene_id)
        print(issue.beat_ids, issue.shot_ids, issue.panel_ids)

The validator returns a stable tuple of `SceneBreakdownIssue` records. It checks malformed nested records, duplicate beat/shot/panel IDs, beat character references, and shot-to-beat references. Validation is deterministic and non-mutating; it does not reorder, delete, or repair scene data.



## Creative media asset management

Creative projects have a project-scoped media asset catalogue. `MediaAsset` stores a stable ID, display name, media category, descriptive metadata, optional MIME type/size/SHA-256 checksum, and an optional provider ID plus opaque storage key. `AssetAssociation` links an asset to a project, character, location, scene, scene beat, shot, or storyboard panel in the same project.

Binary content is handled by the provider-neutral `AssetStorage` protocol. The built-in `LocalFileSystemAssetStore` uses an explicitly configured root directory and generated opaque keys. It streams data, calculates byte size and SHA-256, rejects path-like keys and non-regular objects, and protects reads from symlink substitution. It does not fetch remote URLs or interpret filenames as paths.

    import io
    from tempfile import TemporaryDirectory

    from idiot.creative import (
        AssetTargetType,
        CreativeService,
        LocalFileSystemAssetStore,
    )

    creative = CreativeService()
    project = creative.create_project("Night Signal")

    with TemporaryDirectory() as directory:
        storage = LocalFileSystemAssetStore(directory)
        asset = creative.import_asset(
            project,
            storage,
            io.BytesIO(b"reference image bytes"),
            "Signal room reference",
            "image",
            mime_type="image/png",
            tags=("reference", "signal-room"),
        )

        creative.associate_asset(
            project,
            asset.asset_id,
            AssetTargetType.PROJECT,
            project.project_id,
            purpose="project reference",
        )

        with creative.open_asset(project, storage, asset.asset_id) as stream:
            content = stream.read()

        issues = creative.validate_assets(project)

`import_asset` stores the binary object before registering metadata and attempts cleanup if registration fails. `open_asset` returns a caller-owned stream; the caller must close it. `replace_asset_content` writes a new object, updates the same asset ID, and returns `(updated_asset, previous_asset)`; the previous object is retained until explicitly cleaned up with `delete_unreferenced_storage_object`.

`remove_asset_record` removes metadata only and never deletes binary content; it refuses removal while the asset is associated with Creative entities or referenced by timeline clips. `delete_asset` is the explicit destructive operation: detach all associations and timeline clips first, ensure no other asset record in the project shares the same storage object, then delete the binary object and metadata. If the binary is missing, the metadata record is retained. The host must coordinate references across projects and enforce authorization, retention, and backup policy.

Call `creative.validate_assets(project)` for deterministic, non-mutating checks of malformed records, duplicate IDs/associations, and dangling asset/target references.

Project JSON exports use schema version 7. Asset metadata, stable IDs, associations, and opaque storage references are serialized; binary bytes, absolute paths, credentials, and temporary URLs are not. Versions 1–6 remain importable and receive empty sequence collections when imported into schema version 7.


## Creative editing timeline

M31 introduces non-destructive edit sequences built from the M30 asset catalogue. The model consists of EditSequence, TimelineTrack, TimelineClip, TimelineTrackType, and TimelineTime. Times are exact rational seconds, normalized to integer numerator/denominator pairs; sequence frame rates are rational as well.

    from idiot.creative import (
        CreativeProject,
        CreativeService,
        EditSequence,
        MediaAsset,
        TimelineClip,
        TimelineTime,
        TimelineTrack,
        TimelineTrackType,
    )

    project = CreativeProject("Night Signal")
    footage = project.add_asset(
        MediaAsset(display_name="Station footage", category="video")
    )
    clip = TimelineClip(
        asset_id=footage.asset_id,
        timeline_start=TimelineTime(0),
        source_in=TimelineTime(1, 2),
        source_out=TimelineTime(9, 2),
    )
    video_track = TimelineTrack(
        name="Video 1",
        track_type=TimelineTrackType.VIDEO,
        clips=(clip,),
    )
    sequence = EditSequence(
        name="Main cut",
        frame_rate_numerator=30000,
        frame_rate_denominator=1001,
        tracks=(video_track,),
    )
    project.add_sequence(sequence)


For editing operations, use the CreativeService façade:

    creative = CreativeService()
    sequence = creative.create_sequence(project, "Assembly", 24)
    video_track = creative.add_timeline_track(
        project, sequence.sequence_id, "Video 1", "video"
    )
    clip = creative.insert_timeline_clip(
        project,
        sequence.sequence_id,
        video_track.track_id,
        footage.asset_id,
        TimelineTime(0),
        TimelineTime(1, 2),
        TimelineTime(9, 2),
    )
    creative.move_timeline_clip(
        project, sequence.sequence_id, video_track.track_id,
        clip.clip_id, TimelineTime(2),
    )
    creative.trim_timeline_clip(
        project, sequence.sequence_id, video_track.track_id,
        clip.clip_id, TimelineTime(1), TimelineTime(4),
    )

The service also exposes remove_timeline_clip, remove_timeline_track, and remove_sequence. Insert/move/trim operations reject same-track overlaps and invalid asset/track combinations without mutating the existing sequence. Track and clip order is deterministic; clips are sorted by exact rational timeline start.

Timeline tracks preserve their declared order; clips are kept in timeline-start order within each track. Clip duration is derived from source-out minus source-in. Same-track overlaps are rejected; clips on separate tracks may overlap. Video tracks accept image/video assets and audio tracks accept audio assets. The project rejects missing or incompatible asset references when sequences and clips are added.

M31.3 adds deterministic non-destructive operations through CreativeService: create_sequence, add_timeline_track, insert_timeline_clip, move_timeline_clip, trim_timeline_clip, remove_timeline_clip, remove_timeline_track, and remove_sequence. Operations build and validate replacement records before changing project state, so rejected moves/trims/inserts leave the timeline unchanged. Removing an asset record or deleting its stored content is blocked while any timeline clip references it. Call `creative.validate_timeline(project)` to receive a stable tuple of `TimelineIssue` records. Validation reports malformed and duplicate sequence/track/clip records, invalid rational times and frame rates, dangling or incompatible asset references, ordering violations, and same-track overlaps. It is deterministic and non-mutating; it does not repair or reorder the timeline.

Schema-v7 project JSON stores sequences, tracks, clips, asset IDs, and rational time pairs. Versions 1–6 remain importable and load with an empty sequence collection. No media bytes, storage paths, or temporary URLs are embedded.


## Creative rendering contracts

M32.2 defines immutable render contracts without introducing a concrete media engine:

- RenderProfile: output container, video codec, dimensions, and an optional rational frame-rate override.
- RenderAssetReference: the captured asset ID, provider ID, opaque storage key, category, checksum, byte size, and MIME type.
- RenderRequest: an immutable edit-sequence snapshot, render profile, exact asset manifest, request ID, and explicit warnings.
- RenderJobState and RenderJobStatus: normalized queued/running/succeeded/failed/cancelled states, bounded progress, and a bounded diagnostic.
- RenderJob and RenderResult: backend handle/job references and the ID of the newly registered output asset.
- RenderBackend and RenderAssetReader: runtime-checkable protocols for optional render engines and host-provided asset resolution.

A RenderRequest requires its manifest to exactly match the assets referenced by its sequence. The backend receives no project object or arbitrary file path. RenderBackend.open_output returns a caller-owned stream after successful completion; the host registers it as a new video asset with CreativeService.import_asset.

M32.2 defines contracts only. Render coordination, validation/snapshot creation, state transitions, cancellation handling, and output registration are implemented in M32.3. The initial pipeline is video-only; audio tracks must be reported as omitted until M33.


### Render coordination

M32.3 adds RenderCoordinator. It validates the selected sequence, captures an immutable sequence/asset manifest, resolves inputs only through registered storage providers, submits the request to the selected backend, and tracks normalized job state in memory. The asset reader refuses any asset ID/provider/key tuple outside the captured request manifest.

The caller polls refresh(job_id) for state and progress. cancel(job_id) requests cooperative cancellation; callers poll again for the terminal status. Output streams are available only after a succeeded status. register_output(project, job_id, storage, display_name, mime_type) registers the backend stream as a new video asset and is idempotent per job.

The coordinator is intentionally in-memory and creates no worker threads. Hosts own durable job persistence and scheduling. It reports audio-track omission warnings for the M32 video-only pipeline.


### Optional local FFmpeg backend

M32.4 adds FFmpegRenderBackend in the optional creative.ffmpeg_backend module. Importing Purple Idiot does not search for, install, or require FFmpeg. Construct the backend only when a configured executable is available:

    from idiot.creative import FFmpegRenderBackend, RenderCoordinator

    if FFmpegRenderBackend.is_available():
        backend = FFmpegRenderBackend()
        coordinator = RenderCoordinator(
            {"ffmpeg-local": backend},
            {storage.provider_id: storage},
            creative_service=creative,
        )
        try:
            job = coordinator.submit(project, sequence.sequence_id, profile, "ffmpeg-local")
            backend.wait(job.backend_handle, timeout=300)
            coordinator.refresh(job.job_id)
            result = coordinator.register_output(
                project, job.job_id, storage, "Main cut", "video/mp4"
            )
        finally:
            backend.close()

The local backend stages only the video/image assets in a private temporary directory, invokes FFmpeg with an argument array (never a shell), and composes video tracks in declared track order. It trims source ranges, places clips at rational timeline positions, scales/pads to the requested dimensions, and converts to the selected frame rate. Gaps render as black. Audio is explicitly disabled in the output. No transitions, effects, color grading, or audio mixing are performed.

FFmpegRenderBackend.close() cancels active work and removes temporary job directories. The host must close the backend when finished. The backend is optional and adds no package dependency; the FFmpeg executable remains a separately installed host prerequisite.


### M32 rendering closeout

The M32 rendering workflow is complete through M32.5. The public API includes immutable render contracts, manifest-scoped asset access, in-memory render coordination, output registration, and an optional local `FFmpegRenderBackend`. FFmpeg is a separately installed executable and is not a Python package dependency. The initial backend renders video tracks only; audio tracks remain in the edit timeline and are reported as omitted until M33. The repository CI matrix validates Python 3.9–3.13. See [the rendering design contract](creative-rendering.md) for supported behavior and current limitations.

 
## Creative audio timeline controls (M33.2)

Audio clips support `gain_db` (-60 to +24 dB), `pan` (-1.0 left to +1.0 right), and optional rational `fade_in`/`fade_out` durations. Audio tracks support `gain_db`, `pan`, and `muted`. Defaults are unity gain (0 dB), centered pan, no fades, and unmuted. Audio clips may overlap on the same track for layering and crossfades; video clips retain the non-overlap rule. These are non-destructive timeline values; M33.3 defines the deterministic mix plan and M33.4 applies them during rendering.

 
## Deterministic Creative audio mix planning (M33.3)

`build_audio_mix_plan(sequence, assets, sample_rate=48000)` returns an immutable `AudioMixPlan` with exact rational clip placement/source ranges, combined gain and pan, fade durations, stereo planar-float output settings, and the final active audio clip end time. The manifest must exactly match the sequence's referenced assets. Muted audio tracks are omitted; video clips are validated against image/video manifest categories but are not included in the audio plan. The planner does not decode media, access storage, or mutate the sequence.

 
## FFmpeg audiovisual rendering (M33.4)

The optional `FFmpegRenderBackend` now renders active audio tracks with video. `RenderProfile` adds `audio_codec` (default `"aac"`), `audio_sample_rate` (default 48000; 44100 and 96000 are also supported), and stereo-only `audio_channels`. Set `audio_codec=None` to explicitly disable audio; a sequence with active audio clips then fails validation rather than silently omitting audio. Video-only requests retain the existing `-an` path. Audio is trimmed/padded to the video duration, with all clip positions remaining anchored to rational sequence time.

 
## Audio production lifecycle (M33.5)

The Creative render coordinator captures every referenced video and audio asset in an exact immutable manifest. It uses the registered storage provider to stage inputs for the selected backend, tracks the render lifecycle, and registers a successful audiovisual master as a new project video asset. The source assets and edit sequence are not modified. Backends can advertise `supports_audio = True`; when audio is unavailable or `RenderProfile.audio_codec` is `None`, the request carries an explicit warning that audio tracks are omitted. The local FFmpeg backend advertises audio support and retains the video-only path for explicit video-only profiles.

 
## OpenTimelineIO interchange (M34.2)

Install the optional integration with `pip install purple-idiot[otio]`. `OpenTimelineIOAdapter.export_sequence` converts an `EditSequence` to an OTIO timeline; `import_sequence` restores a Creative sequence. `write_to_file` and `read_from_file` use OTIO's adapter registry. Supply `asset_urls` to export safe relative media paths, or use the default `purple-idot://asset/<id>` references. When importing third-party OTIO files without Purple Idiot asset metadata, provide `asset_resolver(target_url)`. Exact Creative rational times and metadata are preserved in the `purple_idiot` namespace. Overlapping audio clips are represented as OTIO lanes and reassembled during import. Unsupported items are rejected with `OTIOInterchangeError` rather than silently discarded.

 
## Portable production packages (M34.3)

`create_production_package(project, sequence_id, storage_providers, destination)` creates a portable directory with `timeline.otio`, `manifest.json`, and copied media under `media/`. Pass a mapping from each asset's `storage_provider` ID to its `AssetStorage` implementation. `verify_production_package(directory)` validates the manifest, relative paths, file types, sizes, and SHA-256 digests and returns a `ProductionPackage`. Use `package.asset_path(asset_id)` to resolve a verified asset file. Package creation never changes the source project or source media. The destination must not already exist.


## Creative production integrations (M34)

OpenTimelineIO is an optional integration. Install it with `pip install purple-idiot[otio]`; importing `idiot.creative` does not import the OpenTimelineIO library. `OpenTimelineIOAdapter` exports and imports Creative edit sequences, preserving rational timing and Purple Idiot identifiers in namespaced metadata. Foreign media references require an explicit `asset_resolver`; unsupported timeline items are rejected rather than silently discarded.

Portable handoff packages are created with `create_production_package(project, sequence_id, storage_providers, destination)`. The package contains an OTIO timeline, a manifest, and copied media. `verify_production_package(directory)` verifies manifest structure, confined relative paths, file types, sizes, and SHA-256 digests before returning a `ProductionPackage`.

The `DaVinciResolveAdapter` is an application handoff adapter, not a remote-control integration:

    from idiot.creative import DaVinciResolveAdapter

    adapter = DaVinciResolveAdapter()
    handoff = adapter.prepare_handoff("/path/to/production-package")
    print(handoff.timeline_path)
    print(handoff.instructions)

    proposal = adapter.propose_import(
        "/path/to/exported-timeline.otio",
        asset_resolver=resolve_media_reference,
    )
    sequence = proposal.sequence  # review before applying to a project

`capabilities()` reports OTIO handoff availability and accepts optional host-supplied Resolve state; it does not probe for or connect to Resolve. `prepare_handoff` verifies a package and returns manual import instructions. `propose_import` returns a reviewable sequence proposal and never mutates a Creative project. The adapter does not launch Resolve, execute scripts, or claim fidelity for Resolve-specific grades, effects, Fusion compositions, titles, retiming, keyframes, or markers. Direct scripting remains deliberately deferred.


## Face Recognition System (FRS)

The built-in FRS module exposes validated RTSP camera configuration and a backend protocol without adding camera or model-runtime dependencies to the base install.

    import idiot
    from idiot.frs import CameraConfig, FRSConfig

    runtime = idiot.create()
    frs = runtime.modules.get("frs").service
    frs.configure(FRSConfig(
        cameras=(CameraConfig("gate-1", "rtsp://camera-host/live"),),
        streaming_backend="ffmpeg",
        detection_model="yunet",
        recognition_model="arcface",
    ))

A concrete backend implementing `start(config, event_handler)` and `stop()` must be attached with `frs.use_backend(backend)` before calling `frs.start()`. The module currently supplies configuration, contracts, and lifecycle integration only; it does not itself decode streams or perform inference. Backends own camera reconnects, decoding, detection, recognition, tracking, and event delivery. Do not put credentials in camera URLs. Biometric enrollment, template storage, access control, retention, and audit policy must be designed explicitly before production deployment.


## Quenting quantum engineering module

Quenting is an independent package namespace and is not registered by default in `idiot.create()`.

    from idiot import quenting

    project = quenting.Project("QuantumProcessor")
    chip = project.chip(
        "QP-01", platform="superconducting", qubits=2,
        connectivity=((0, 1),),
    )
    circuit = chip.circuit()
    circuit.h(0).cnot(0, 1)
    result = chip.simulate(circuit, shots=1024, seed=42)

The `Circuit` API supports X/Y/Z/H/S/T, RX/RY/RZ, CNOT/CX and CZ. `StateVectorSimulator` executes small circuits and returns sampled counts, observed frequencies and the final state vector. Qubit 0 is the least-significant state-index bit. The default simulator limit is 20 qubits because state-vector memory grows exponentially. `NoiseModel` supplies stochastic Pauli bit-/phase-flip trajectories; it is an educational approximation, not a calibrated device channel.

`DeviceModel` accepts superconducting, trapped-ion, neutral-atom, silicon-spin and photonic platform identifiers, connectivity and declared parameters. These identifiers do not activate platform-specific physical solvers. `Chip.design()` / `verify()` perform structural metadata checks. `export_design()` writes an engineering manifest only, not a fabrication-ready layout or foundry package. Physical simulation, EDA/PDK integration, DRC/LVS, lab control, measured characterization, yield and production qualification remain future work. See `docs/quenting.md`.


Circuit inspection is available through `circuit.depth`, `circuit.count_ops()` and `circuit.draw()`. Simulation results provide `result.histogram()`. When a device declares `readout_error`, `Chip.simulate()` applies that per-bit classical readout-flip probability during sampling; it is not a calibrated detector model.


For small noisy circuits, `DensityMatrixSimulator` evolves a dense density operator and supports `DensityNoiseModel(amplitude_damping=..., phase_damping=..., depolarizing=...)` through trace-preserving Kraus channels. Its default bound is five qubits due to O(4^n) memory growth. `DensityMatrixResult` exposes the density matrix and purity. Noise values are user-supplied model parameters, not device-calibrated measurements.


`chip.configure_platform(**parameters)` validates and stores a platform-specific parameter record. Public schemas are `SuperconductingParameters`, `TrappedIonParameters`, `NeutralAtomParameters`, `SiliconSpinParameters` and `PhotonicParameters`; `platform_parameters(platform, **values)` constructs one directly. These are validated engineering inputs, not full physical models. The transmon helper estimate uses `sqrt(8 * EJ * EC) - EC` for GHz-valued EJ/EC inputs.


The chip-layout API is `chip.layout(width_um, height_um, min_spacing_um=5.0)`, returning a `QuantumChipLayout`. Add qubit sites with `place_qubit(id, x_um, y_um, diameter_um=...)`, couplers with `connect(id, source, target, width_um=...)`, then call `chip.layout_report()`. `export_json()` and `export_svg()` emit planning artifacts. Generic spacing/bounds checks are included in `chip.design()`; no foundry PDK or fabrication sign-off is implied.


Q7.6 adds `GeometryLayerBinding` and `validate_layout_geometry(design_id, design_revision, layout, pdk_manifest, layer_bindings, design_rule_deck=None)`. Supply one explicit PDK layer/purpose mapping for each geometry kind present in the layout; units must match exactly (the current layout is in `um`). The report records deterministic geometry and PDK/layout digests. Optional Q7.4 design-rule metadata is checked for exact PDK identity only; numeric rules are not evaluated. `GeometryExportRequest` can be created only from a passing report and selects `gdsii` or `oasis`; `GeometryExportRunner.run(request, adapter)` invokes only the adapter supplied by the caller. No built-in writer, DRC/LVS engine, artifact-byte verification or foundry sign-off is provided.

The chip facade also exposes `chip.fabrication_plan(process_name=...)`, `chip.virtual_lab()`, `chip.yield_analyzer()` and `chip.production_readiness(evidence)`. Fabrication plans are process-traveler drafts. `ExperimentRunner` requires a host-supplied `LabBackend`; no instrument calls occur without one. `YieldAnalyzer` computes observed yield and Wilson 95% bounds from `DieOutcome` records. `ProductionReadiness` checks a supplied evidence checklist and is not a certification authority.


The local Studio host serves the Quenting workbench at `GET /quenting`, lists platform identifiers at `GET /api/quenting/platforms`, and accepts validated circuit simulations at `POST /api/quenting/simulate`. The endpoint supports state-vector and density-matrix backends and does not access physical quantum hardware.


`ReliabilityAnalyzer` accepts `ReliabilityObservation` records and returns exposure, failures, observed MTBF and failure-condition counts. A sample with zero failures reports MTBF as unavailable. This is descriptive analysis, not reliability qualification.


`chip.hamiltonian()` creates a matrix-free `Hamiltonian` for the chip's qubit count. Add real-coefficient Pauli terms with `add_term(coefficient, ((qubit, axis), ...))`, calculate `energy(statevector)`, or call `chip.simulate_dynamics(hamiltonian, initial_state, duration, steps=...)`. Dynamics use fourth-order Runge–Kutta integration; users should perform step-size convergence checks. This is a generic Pauli-sum simulator, not a calibrated physical-device model.


Quantum-state helpers include `bloch_vector(statevector)`, `density_bloch_vector(density_matrix)`, `state_fidelity(first, second)` and `entanglement_entropy(statevector, qubit=0)`. Entanglement entropy computes the selected qubit's reduced-state von Neumann entropy for a pure multi-qubit input.


Call `optimized = circuit.optimize()` to receive a non-mutating `OptimizationResult` containing the rewritten circuit and `OptimizationReport`. The current local rewrite set cancels adjacent self-inverse gates, merges adjacent same-axis rotations, and simplifies T/T and S/S pairs. It does not yet route circuits to device connectivity or guarantee globally minimal depth.


The Studio layout planner submits qubit placements and couplers to `POST /api/quenting/layout`. The response includes generic layout/design checks, an engineering manifest and an SVG preview; no PDK or mask sign-off is performed.


`Circuit.swap(a, b)` adds a SWAP operation. `chip.compile(circuit)` performs shortest-path routing for non-adjacent CNOT/CX/CZ and SWAP operations using declared device connectivity, returning a non-mutating `CompilationResult` and `CompilationReport`. Disconnected endpoints raise an error. With no connectivity map, the compiler preserves gates and adds a warning rather than inventing topology.


For supplied decay measurements, `chip.characterize_t1(samples)` and `chip.characterize_t2(samples)` return a `DecayFit` with time constant, amplitude and R-squared. Store traceable calibration evidence with `chip.add_calibration(CalibrationRecord(...))`; inspect `chip.calibrations.latest(parameter)`. The fit assumes a zero-offset single exponential and is not a hardware acquisition/calibration system.


`BitFlipRepetitionCode` supports three-qubit encoding, syndrome distribution/analysis and explicit bit-flip correction of a supplied normalized state vector. It is an educational ideal-code helper, not a full fault-tolerant QEC stack.


`PhaseFlipRepetitionCode` provides Hadamard-conjugated three-qubit phase-flip encoding, syndrome analysis and explicit phase-error correction on supplied pure state vectors. Like `BitFlipRepetitionCode`, it is an ideal educational helper, not a fault-tolerant QEC implementation.


`Pulse`, `PulseSequence` and `PulseSimulator` provide sequential single-qubit rectangular pulse evolution with drive amplitude, duration, phase and detuning. Use `chip.pulse_sequence()` and `chip.simulate_pulses(sequence)`. This is a two-level rotating-frame model, not a calibrated pulse-control stack.


`Circuit.to_qasm(measure_all=True)`, `Circuit.export_qasm(path=...)` and `Chip.export_qasm(circuit, ...)` serialize the supported gate subset as OpenQASM 2.0. The export is quantum-circuit interchange, not a chip-layout or fabrication file.


`Chip.export_bundle(path, circuits=...)` writes a ZIP engineering bundle with manifest, available layout/process artifacts, calibration records and optional OpenQASM circuits. The bundle is explicitly marked as non-fabrication-ready.


When `DeviceModel` includes T1/T2, `chip.device_noise(gate_time_us)` derives amplitude- and pure-dephasing probabilities for a constant per-gate duration. Pass `gate_time_us` to `chip.simulate_density()` to apply the derived model, or pass an explicit `DensityNoiseModel`; the two inputs are mutually exclusive. The conversion assumes Markovian exponential decay and is an approximation.


The independent BOM API consists of `MaterialSpec`, `BOMLine`, `BillOfMaterials` and `BOMReport`. Attach it with `chip.bill_of_materials()`; add materials and lines, then call `validate()` or `export()`. The BOM is included in the chip manifest and engineering ZIP when attached. It is not connected to TACTO or procurement systems.


`HardwareRunner(backend)` implements the `QuantumHardwareBackend` contract for explicitly configured QPU adapters; it validates returned shots, bitstrings and job metadata. `FoundryHandoff(backend)` implements the `FoundryBackend` contract for explicitly configured foundry handoff services and requires a valid ZIP engineering bundle. Neither submits anything without a supplied backend.


## Quenting multiphysics and packaging adapters (Q7.7)

`MultiphysicsRequest`, `MultiphysicsCapabilities`, `MultiphysicsAdapter`, `MultiphysicsArtifact`, `MultiphysicsResult` and `MultiphysicsRunner` define explicit electromagnetic, optical, thermal and packaging analysis contracts. Requests bind exact design revision, geometry and PDK digests plus caller-supplied inputs and provenance. Packaging requests require an explicit package profile. Only the caller-selected adapter is invoked; required input names, request digest, analysis kind, adapter/tool identity and result status are checked. Provider artifacts are references, not independently fetched or authenticated bytes. No solver, unit inference, package stackup generator or physical qualification is bundled. See [Q7.7 contract](quenting-q7-7-multiphysics-packaging.md).


## Quenting physical-design release gate (Q7.8)

`PhysicalDesignReleaseRequest`, `PhysicalDesignEvidence`, `PhysicalDesignReleaseGate` and `PhysicalDesignEvidenceBundle` consolidate Q7 netlist, placement, PDK, design-rule, geometry, DRC/LVS, export, packaging, regression, package-audit, independent-review and foundry-signoff evidence. The gate enforces exact design ID/revision and PDK ID/revision/digest identity, required evidence coverage, unique evidence IDs and failed/missing evidence checks. Optional electromagnetic, optical and thermal evidence can be required explicitly. The bundle is deterministic and SHA-256 content-addressed. A passing checklist is not independent physical validation or manufacturing authorization; source identity, independence and artifact hashes remain caller-declared. See [Q7.8 release gate](quenting-q7-8-physical-design-release.md).


## Quenting reference design baseline (Q12.1)

`ReferenceDesignBaseline` binds an explicitly selected supported platform ID and validated platform parameters to a stable design ID/revision, qubit count/connectivity, a versioned logical `Netlist`, a technology-neutral `QuantumChipLayout`, toolchain metadata, layout-bound design constraints, explicit workflow-stage availability, vendor/foundry/PDK/instrument/DRC-LVS-engine dependency states, and an evidence classification. Numeric platform parameters require explicit units. `validate_reference_design_baseline(baseline)` checks platform schema, units, toolchain identity, dependency declarations, netlist validity, layout geometry, and layout/device connectivity consistency. `baseline.canonical_json()` and `baseline.digest()` provide deterministic serialization and SHA-256 identity.

The Q12.1 reference fixture is a provider-neutral two-qubit superconducting software design with synthetic parameter values. This selection is scoped to the reference case; it does not establish a framework-wide default. Vendor, foundry, PDK, instrument and DRC/LVS engine remain unselected. Validation is software/structural only and does not run a physical solver, DRC/LVS, instrument, foundry service or qualification process. See [Q12.1 reference baseline](quenting-q12-1-reference-baseline.md).


## Quenting reference design compile workflow (Q12.2)

`run_reference_design_workflow(baseline, circuit, target, shots=1024, seed=0, max_qubits=20)` binds a validated `ReferenceDesignBaseline` to an explicitly supplied `TargetProfile`, existing `compile_circuit_for_target` compiler and ideal `StateVectorSimulator`. The circuit width, target width and target connectivity must exactly match the reference design. No target, vendor or provider is selected implicitly.

The returned `ReferenceDesignWorkflowResult` records baseline/target/source-IR/compiled-IR digests, a metadata-only `DeviceModel` binding, compilation report, simulation report, statevector digest and ordered stage records. Each stage retains status, evidence classification and input/output digests. The workflow digest is deterministic for identical declared inputs, target, shots and seed.

The model binding retains synthetic T1/T2 values but does not run a device-physics solver or infer noise. Simulation is ideal state-vector software execution with no noise model. Physical DRC/LVS remains blocked without a selected PDK and engine; lab characterization remains blocked without an instrument. See [Q12.2 workflow integration](quenting-q12-2-design-to-compile-workflow.md).


## Q12.3 — Layout and physical-verification handoff

The public API build_reference_physical_handoff(baseline, workflow, bindings) requires a validated Q12.1 ReferenceDesignBaseline, its matching digest-verified Q12.2 ReferenceDesignWorkflowResult, and explicit NetlistLayoutBinding records for every logical component. It returns a ReferencePhysicalHandoffResult with the placement report, generic geometry status, JSON/SVG planning artifacts and SHA-256 digests. PDK mapping, rule-deck evaluation, GDSII/OASIS export, DRC, LVS and foundry sign-off remain blocked until real external dependencies are explicitly selected and executed.


## Quenting Q15.2 — Approved engineering requirements

The Q14 engineering case can explicitly capture discovery answers with `case.answer_discovery_question(question_id, answer)`. Each answer is recorded with actor, timestamp and case revision; repeated answers append history. Answers do not automatically infer or create requirements. The case can then create a proposal for an explicitly selected reference profile. Discover available profiles with `quenting.available_reference_design_profiles()`, then call `case.propose_reference_design(profile_id)`. The initial `two_qubit_transmon_reference` profile presents the physical elements represented by the existing two-qubit transmon reference design. Every requirement starts as pending; no profile or requirement is silently accepted.

Set a user-owned design name with `proposal.set_design_name(name)`, then record each decision with `proposal.accept(requirement_id)` or `proposal.reject(requirement_id)`. The proposal exposes current decision status, unresolved requirement IDs, a read-only decision-history snapshot, a deterministic content digest and JSON-compatible `as_dict()` serialization. `EngineeringProposal.from_dict()` reconstructs the proposal. A later decision appends to the history rather than overwriting the earlier decision.

`proposal.to_approved_specification()` is available only after a name is supplied, every proposal has a decision, and no required proposal is rejected. It returns an approved requirements document only; it does not yet generate a `ChipSpecification`, physical layout, GDSII or solver result. The actor field is caller-declared and is not authenticated. See [Q15.2 approved engineering requirements](quenting-q15-2-requirements.md).


### Quenting Studio engineering intake endpoints

- `GET /api/quenting/reference-design-profiles` — list profiles without selecting a default.
- `POST /api/quenting/projects/{project_id}/engineering-cases` — create a project-scoped objective case.
- `GET /api/quenting/projects/{project_id}/engineering-cases` — list the latest case snapshot per case.
- `POST /api/quenting/projects/{project_id}/engineering-cases/{artifact_id}/answers` — append one discovery answer as a new immutable case artifact.
- `POST /api/quenting/projects/{project_id}/engineering-cases/{artifact_id}/proposals` — create a proposal from an explicitly selected reference profile.
- `GET /api/quenting/projects/{project_id}/engineering-proposals` — list the latest proposal snapshot per proposal.
- `PATCH /api/quenting/projects/{project_id}/engineering-proposals/{artifact_id}/name` — append a design-name revision.
- `POST /api/quenting/projects/{project_id}/engineering-proposals/{artifact_id}/decisions` — append an accepted/rejected requirement decision.

Each mutation creates a new artifact through the project-scoped Quenting result store. Artifact type is `engineering_case` or `design_proposal`; classification is `engineering_record`. Parent artifact IDs preserve the revision chain. Cross-project artifact use is rejected. The approved requirements document is returned only when a design name is present, every proposal has a decision, and no required proposal is rejected.


### Quenting Q15.3 — Requirements-to-chip-specification API

`quenting.validate_approved_specification(document)` verifies the digest, profile identity, canonical requirement catalogue and complete decision history. `quenting.build_chip_specification_from_approved_requirements(document, parameter_source=...)` currently supports only the explicit `parameter_source="synthetic_reference"` mode. It reuses the Q13 two-qubit transmon reference generator and binds the approved-requirements digest, proposal ID and case ID into specification provenance.

Studio endpoints:
- `POST /api/quenting/projects/{project_id}/engineering-proposals/{artifact_id}/chip-specification` — generate a chip specification from a latest, approved proposal using the explicitly supplied parameter source.
- `GET /api/quenting/projects/{project_id}/chip-specifications` — list the latest specification artifact per design.

The generated artifact type is `chip_specification`, classified as `engineering_record`, and parent-linked to the approved proposal. Generation is idempotent for the same proposal artifact and parameter source. The output remains process-neutral synthetic design intent; it is not GDSII, process verification, EM simulation or fabrication sign-off.


### Quenting Q15.4 — Physical layout preview

- `POST /api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/physical-layout` — validate and compile a project chip-specification artifact into canonical layout JSON and SVG.
- `GET /api/quenting/projects/{project_id}/physical-layouts` — list the latest physical-layout artifact per design.

The output is an immutable `physical_layout` project artifact parent-linked to the exact chip specification. It includes the layout digest, canonical JSON, SVG, structural geometry report and source specification digest. Compilation is idempotent for the same source artifact. A passing structural report does not mean PDK DRC/LVS, minimum-clearance, impedance, EM, thermal, mask or fabrication checks passed.


### Quenting Q15.5 — PDK and GDSII workflow

- `GET /api/quenting/projects/{project_id}/pdk-manifests` — list imported project PDK manifests.
- `POST /api/quenting/projects/{project_id}/pdk-manifests` — import a manifest document in the exact Quenting schema.
- `POST /api/quenting/projects/{project_id}/pdk-manifests/synthetic-reference` — explicitly create the illustrative two-layer reference map.
- `POST /api/quenting/projects/{project_id}/physical-layouts/{artifact_id}/gdsii-exports` — export GDSII from a layout using a selected PDK manifest artifact and explicit `layer_bindings`.
- `GET /api/quenting/projects/{project_id}/gdsii-exports` — list saved GDSII exports.
- `POST /api/quenting/projects/{project_id}/gdsii-exports/{artifact_id}/klayout-readback` — run optional KLayout host read-back.
- `GET /api/quenting/projects/{project_id}/klayout-readbacks` — list persisted passed/failed KLayout read-back reports.

GDSII exports are immutable `gdsii_export` artifacts parent-linked to the layout, and include base64 GDSII bytes, byte digest, PDK digest, explicit layer bindings and in-process structural read-back. KLayout read-back reports `passed`, `not_available` or `failed`. Neither check performs foundry DRC/LVS. PDK source provenance is caller-declared and is not authenticated by Quenting.


### Quenting Q15.6 — Ideal transmon physics analysis

- `POST /api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/ideal-transmon-analysis` — run the ideal charge-basis spectrum model for each transmon in a saved synthetic reference specification.
- `GET /api/quenting/projects/{project_id}/physics-analyses` — list persisted physics analysis artifacts.

The analysis derives initial EJ/EC values from synthetic target frequency/anharmonicity using a leading-order approximation, then reports exact charge-basis spectrum values and target residuals. It is an ideal single-transmon model, not coupled-chip simulation, EM, thermal, fabrication or foundry validation.


### Quenting Q15.6 — Ideal transmon parameter optimization

- `POST /api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/ideal-transmon-optimization` — fit each isolated transmon's EJ/EC against its synthetic target frequency and anharmonicity.
- `GET /api/quenting/projects/{project_id}/physics-optimizations` — list persisted optimization reports.

The optimizer uses finite-difference Newton updates with backtracking and positive EJ/EC constraints. It records numerical settings, iterations, predicted spectrum and target residuals. It does not optimize coupling, readout, layout, PDK, EM or fabrication variables.


### Quenting Q15.6 — Host-configured DRC execution

- `POST /api/quenting/projects/{project_id}/gdsii-exports/{artifact_id}/drc` — request execution of the host-configured KLayout DRC deck against the exact saved GDSII export.
- `GET /api/quenting/projects/{project_id}/drc-runs` — list immutable DRC execution records and report metadata without transferring report bytes.
- `GET /api/quenting/projects/{project_id}/drc-runs/{artifact_id}` — retrieve one exact DRC record and retained report bytes.

The host must configure `QUENTING_KLAYOUT_EXECUTABLE`, `QUENTING_DRC_DECK_PATH`, `QUENTING_DRC_OUTPUT_ROOT` and `QUENTING_DRC_PDK_DIGEST`. The last value must exactly match the selected PDK manifest digest; otherwise execution is blocked. Clients cannot submit executable paths or deck scripts. A completed deck execution is not a zero-violation result; the saved `.lyrdb` report must be reviewed. No LVS or fabrication sign-off is inferred.


### Quenting Q15.7 — Pre-foundry engineering handoff

- `POST /api/quenting/projects/{project_id}/gdsii-exports/{artifact_id}/pre-foundry-package` — build a deterministic ZIP handoff from the exact GDSII export and its approved case/proposal, chip specification, layout and PDK lineage.
- `GET /api/quenting/projects/{project_id}/pre-foundry-packages` — list immutable handoff packages, their SHA-256 digests and release-gate assessments without transferring archive bytes.
- `GET /api/quenting/projects/{project_id}/pre-foundry-packages/{artifact_id}` — retrieve one exact archive and its base64 ZIP bytes for download.

The archive contains the available design and verification records plus a machine-readable manifest and blocked/missing evidence list. The existing `PhysicalDesignReleaseGate` is applied with its full Q7 core evidence requirements. A generated archive is a reproducible engineering handoff, not a passed release: missing DRC interpretation, LVS, independent review, foundry sign-off and other required evidence remain blocked. The current project result store imposes a 2 MiB JSON-data limit; package generation fails explicitly when the ZIP exceeds its bounded size rather than silently truncating it.
