# Quenting Hardware Adapter Contract — Q3.11

Status: provider-neutral adapter capability contract implemented; platform compatibility is enforced by the runner when a backend declares supported platforms.

## Purpose

Q3.11 defines the software boundary between Quenting and an explicitly configured quantum-hardware provider. Quenting remains usable without a provider SDK, credentials, network access or a physical device. Provider-specific integrations remain optional adapters selected and configured by the application.

## Public API

```python
from idiot.quenting import (
    HardwareBackendCapabilities,
    HardwareRunner,
)

capabilities = HardwareBackendCapabilities(
    backend_id="provider.backend-id",
    provider="Provider name",
    display_name="Backend display name",
    program_formats=("openqasm",),
    supported_platforms=("superconducting",),
    max_shots=10000,
)

runner = HardwareRunner(backend=my_adapter)
declared = runner.get_capabilities()
result = runner.run(circuit, shots=1024, target_platform="superconducting")
```

An adapter implements `get_capabilities()` and `run(qasm, shots, options)`. The capability declaration is versioned and reports stable backend identity, provider, display name, supported program formats, optional platform identifiers and an optional maximum shot count.

## Contract behavior

- Capability schema version is explicit (`1.0`); unknown versions are rejected.
- Backend identity fields and declared program formats are validated.
- Duplicate or empty format/platform declarations are rejected.
- A declared maximum shot count must be a positive integer; `None` means the adapter has not declared a limit.
- The runner checks declared OpenQASM support, explicit target-platform compatibility and shot limits before invoking the adapter.
- If `supported_platforms` is non-empty, callers must pass `target_platform` and it must exactly match one declared identifier. Missing or incompatible targets fail before submission.
- If `supported_platforms` is empty, no platform restriction is declared; Quenting does not infer one.
- Hardware results retain the existing result contract and are checked against requested shots and circuit bitstring width.
- Adapters that predate capability discovery remain usable; their capabilities are reported as unknown (`None`), not inferred.
- No backend is selected by default. No provider is contacted unless the application supplies an adapter and calls the runner.

## Compatibility

The existing `QuantumHardwareBackend`, `HardwareRunner`, `HardwareExecutionResult`, `FoundryBackend` and `FoundryHandoff` APIs remain available. The existing foundry handoff contract is unchanged. The capability model is additive and does not require a provider SDK.

## Boundaries and limitations

- This is an adapter contract, not a provider implementation or a physical-device connection.
- Credentials, authentication, transport, provider job lifecycle, cancellation, queue management and polling are not implemented here.
- Platform identifiers are adapter-declared software compatibility constraints. The runner enforces the declared identifier match, but does not independently verify the provider's claim or physical compatibility/calibration.
- Declared capabilities are provider-supplied metadata, not independently verified facts.
- The contract does not claim hardware qualification, execution reliability or physical accuracy.
- The runner is synchronous and preserves the existing call shape.

## Q3.11 tests

The focused tests cover capability schema/version validation, invalid declarations, explicit discovery, pre-submission rejection for unsupported program format and shot limits, legacy adapter compatibility, and invalid capability providers.
