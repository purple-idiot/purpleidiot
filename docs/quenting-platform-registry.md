# Quenting Platform Plugin Registry — Q3.4

Status: **Verified implementation**, merged in PR #186; CI run `47659608006` passed all ten jobs across Python 3.9–3.13, including packaging audits and MPS optional-extra tests.

## Purpose

The registry makes platform-model choice an application/user decision. Quenting does not choose a preferred hardware family or silently select a model. Multiple plugins may target the same platform, and applications select a specific model by its stable identifier.

## Public API

- `PlatformModelRegistry`: in-memory registry for plugin instances supplied by the application.
- `register(plugin, replace=False)`: register a structural plugin; duplicate identifiers are rejected unless replacement is explicit.
- `list_models(platform=None)`: list declared plugin capabilities in stable model-ID order, optionally filtered by platform.
- `get(model_id)`: retrieve a plugin by exact identifier.
- `select(model_id, device)`: explicitly select a plugin only after core input-contract checks and the plugin's own validation pass.
- `unregister(model_id)`: remove a registered plugin.
- `len(registry)`: number of registered plugins.

## Selection behavior

- There is no default platform and no implicit fallback.
- Several plugins can support the same platform; the application chooses the model ID.
- Selection validates platform, required parameters, per-qubit scope and exact units using Q3.3 contracts.
- The plugin's own validation report must also be valid.
- Selection does not call `evaluate`; evaluation remains a separate, explicit application action.
- Missing plugins and incompatible devices fail with clear errors.

## Extension boundary

The registry accepts structural plugin instances; providers do not inherit from a Quenting base class. This increment does not dynamically import packages, execute arbitrary entry points, download plugins, or manage credentials. Applications control which plugin code is installed and registered.

## Limitations

The registry does not implement physical models, Hamiltonians, unit conversion, uncertainty propagation, reference-data ingestion or hardware access. A registered plugin is not thereby experimentally validated. Each plugin must document its own model assumptions and reference evidence.

## Q3.4 acceptance

- Multiple independently identified plugins can coexist for one platform.
- Users select by exact model ID; no platform or plugin is auto-selected.
- Duplicate registration, explicit replacement and unregistration are deterministic.
- Device compatibility and plugin validation are checked before selection.
- Unit tests use synthetic fixtures and require no physical hardware.
