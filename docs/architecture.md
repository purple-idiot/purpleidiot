# Purple Idiot Architecture

## Product architecture

Purple Idiot is a modular development ecosystem. The core provides shared lifecycle, configuration, module discovery, provider registration, and event services. Domain modules build on those contracts without coupling the core to a specific industry or AI vendor.

The initial implementation is Python-first. Public contracts are designed to remain portable so future SDKs and services can participate through versioned interfaces and language-neutral communication boundaries.

## Core boundaries

- Runtime: owns application lifecycle and shared registries.
- Module: defines metadata, initialization, and shutdown behavior.
- Module registry: validates registrations, discovers installed modules through explicit Python entry points, and resolves declared dependencies.
- Provider registry: manages named technology adapters shared across modules.
- Event bus: provides in-process event publication and subscription.
- Configuration: supplies immutable runtime environment and settings.

## Built-in modules

### AI

The AI module defines provider-neutral text-generation requests, responses, and adapter contracts. Its agent layer performs bounded tool orchestration using explicitly registered tools and structured JSON decisions. Applications register an implementation for a hosted or local model provider. Credentials and vendor-specific SDKs remain outside the core package.

### Creative

The Creative module provides project, character, location, and scene models; project operations; and AI-assisted scene drafting through the AI service contract. Production-grade screenplay, media, editing, rendering, and asset pipelines will be delivered as subsequent capabilities.

## Lifecycle

A runtime is created in the created state. Modules are registered or explicitly discovered before startup. Startup resolves dependencies and initializes modules in dependency order. Shutdown runs in reverse initialization order. A failed initialization marks the runtime as failed and rolls back modules that initialized successfully.

## Compatibility strategy

The core targets Python 3.9 and newer. Cross-language support will be introduced through explicit protocol and service boundaries rather than embedding Python assumptions in domain APIs.

## Security principles

Module discovery is explicit and loads code already installed in the environment. Agent tools are executable only when explicitly registered by the application; model output cannot introduce executable code. Provider credentials must be supplied by the application through a secure configuration mechanism. Core modules do not log secrets. Third-party modules and adapters must be versioned, reviewed, and installed from trusted sources.
