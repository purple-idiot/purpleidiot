# Public API

## Runtime

Create a runtime with the built-in modules registered:

    import idiot

    runtime = idiot.create()
    runtime.start()

The runtime exposes module, provider, and event registries. Module registration and installed-module discovery are available before startup. Runtime shutdown invokes module shutdown hooks in reverse initialization order.

    runtime.stop()

The runtime also supports context-manager lifecycle management.

## Module access

The built-in AI and Creative modules are available from the runtime module registry:

    ai = runtime.modules.get("ai").service
    creative = runtime.modules.get("creative").service

## AI providers

AI providers implement the TextGenerationProvider protocol. A provider exposes a stable name and a generate_text method that accepts TextGenerationRequest and returns TextGenerationResponse.

OpenAI-compatible chat-completions endpoints can use the built-in OpenAICompatibleProvider. It supports hosted endpoints and local inference servers that implement the same request format. API keys can be supplied directly or through the OPENAI_API_KEY environment variable.

    from idiot.ai import OpenAICompatibleProvider

    provider = OpenAICompatibleProvider(
        model="your-model",
        api_key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
    )
    runtime.providers.register(provider)

The AI service uses the shared runtime provider registry after module initialization. Provider implementations are responsible for their own transport, authentication, model selection, retries, and vendor-specific error handling.

## Agent orchestration

Agents use the AI service to make bounded decisions and invoke explicitly registered Tool instances. Tool handlers receive keyword arguments and may declare required arguments. Agent model responses must follow the JSON decision contract; arbitrary model-generated code is never evaluated. The maximum number of tool steps is configurable.

## Creative project model

CreativeService manages projects, characters, locations, and scenes. Project and scene management do not require a configured AI provider.

AI-assisted scene drafting uses the AI service associated with the built-in AI module. A compatible text-generation provider must be registered before drafting is requested.

## Stability

The current 0.2 API is an initial development interface. Public contracts will be versioned before the first stable release.
