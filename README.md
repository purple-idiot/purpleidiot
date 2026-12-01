# Purple Idiot

Purple Idiot is a modular development ecosystem designed to make complex technology accessible through simple, consistent interfaces.

## Architecture

The framework is Python-first and multi-language by design. Its core provides runtime lifecycle management, module registration and discovery, dependency ordering, shared provider interfaces, configuration, and event delivery.

## Built-in modules

- **AI** provides provider-neutral generative AI contracts and bounded agentic tool orchestration.
- **Creative** provides project, character, location, and scene management with AI-assisted scene drafting.

The AI module is provider-neutral. A compatible hosted or local model adapter must be registered before generation is available. Agent tools must be explicitly registered by the application. No vendor credentials or model SDKs are required by the core package.

## Package

The distribution package is `purple-idot`. The Python import namespace is `idiot`.

## Project status

The core runtime and initial AI and Creative module foundations are under active development. Production integrations for model providers and professional media production workflows are planned as subsequent capabilities.

## Documentation

- [Architecture](docs/architecture.md)
- [Public API](docs/api.md)
- [Roadmap](docs/roadmap.md)

## License

MIT
