# Purple Idiot

Purple Idiot is a modular development ecosystem designed to make complex technology accessible through simple, consistent interfaces.

## Architecture

The framework is Python-first and multi-language by design. Its core provides runtime lifecycle management, module registration, dependency ordering, provider interfaces, configuration, and event delivery.

## Built-in modules

- **AI** provides provider-neutral generative AI contracts and service orchestration.
- **Creative** provides creative project and scene management with AI-assisted scene drafting.

The AI module is provider-neutral. A compatible hosted or local model adapter must be registered before generation is available.

## Package

The distribution package is `purple-idot`. The Python import namespace is `idiot`.

## Project status

The core runtime and initial AI and Creative module foundations are under active development. Production integrations for model providers and professional media production workflows are planned as subsequent releases.

## Documentation

- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)

## License

MIT
