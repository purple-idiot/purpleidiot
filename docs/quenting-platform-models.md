# Quenting Platform Model Plugin Contract — Q3.3

Status: **Verified implementation**, merged in PR #184; CI run `47657945054` passed all ten jobs. No concrete physical solver is included.

## Purpose

Q3.3 defines a provider-neutral boundary for future platform-specific physical models. The contract can be tested on CPU-only systems with synthetic device descriptions. It does not select a platform or imply physical accuracy.

## Public API

- `ParameterRequirement`: input parameter name, exact unit and device/per-qubit scope.
- `ModelOutputSpec`: declared model output name, unit, device/per-qubit scope and required/optional status.
- `PlatformModelCapabilities`: model identity/version, supported platform, required and optional inputs, and declared outputs.
- `PlatformModelPlugin`: structural protocol exposing capabilities, validation and evaluation methods.
- `PlatformModelValidationReport`: structured list of contract issues.
- `PlatformModelOutput` and `PlatformModelResult`: finite, versioned outputs with device/model identity, units, uncertainty semantics and diagnostics.
- `validate_platform_model_inputs` and `validate_platform_model_result`: reusable contract checks.

## Input rules

- Platform must match the device's declared platform.
- Required device-scoped parameters must be present once at device scope.
- Required qubit-scoped parameters must be present for every qubit.
- Optional inputs may be absent, but their units are checked when supplied.
- Units are exact string matches; no conversion or dimensional inference is performed.
- Missing and mismatched values are reported; the contract does not invent defaults.

## Output rules

- Results identify the model ID/version, device ID and platform.
- Required device outputs must be present; required per-qubit outputs must be present for every qubit. Optional declared outputs may be omitted.
- Undeclared outputs and unit mismatches are reported.
- Output values may be signed but must be finite; uncertainty values must be finite and non-negative.
- Expanded uncertainty requires a positive coverage factor; uncertainty meaning is never inferred.
- Diagnostics must be JSON-compatible and finite.

## Plugin boundary

A plugin implements `capabilities`, `validate(device)` and `evaluate(device)`. The protocol is structural: providers do not need to inherit from a Quenting base class. The Q3.4 `PlatformModelRegistry` manages plugin instances explicitly supplied by the application. It supports discovery, registration, exact model-ID lookup, explicit selection and unregistration. It does not dynamically import third-party code or execute a solver.

## Explicit non-goals

No platform solver, Hamiltonian generation, coupling/decoherence calculation, unit conversion, uncertainty propagation, vendor adapter, hardware connection or physical validation is implemented. No framework-wide target platform is selected. Applications choose a specific registered plugin; each physical model must provide its own reference evidence before claiming experimental validation.

## Q3.3 acceptance

- Structural plugin protocol and explicit capability declaration.
- Required/optional parameter checks at device and per-qubit scope.
- Exact unit validation and platform compatibility checks.
- Model result identity, output declaration, unit and qubit-scope validation.
- Synthetic contract tests across Python 3.9–3.13; no hardware dependency.
