# Public API

## Runtime

Create a runtime with the built-in modules registered:

    import idiot

    runtime = idiot.create()
    runtime.start()

The runtime exposes module, provider, and event registries. Module registration and installed-module discovery are available before startup. Runtime shutdown invokes module shutdown hooks in reverse initialization order.

    runtime.stop()

The runtime also supports context-manager lifecycle management.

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

The embedding registry is separate from the text-generation provider registry, so a provider can support either capability without name collisions. The service validates result count and requested dimensions. No vector database, embedding model, network client, or external dependency is bundled; storage and concrete adapters remain separate optional integrations.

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

Search results are ordered by descending cosine similarity, with record ID as a deterministic tie-breaker. All records in one in-memory collection must use the same vector dimensions. The backend is process-local and non-persistent; database adapters, durable storage, advanced filtering, and RAG orchestration remain separate capabilities.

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
