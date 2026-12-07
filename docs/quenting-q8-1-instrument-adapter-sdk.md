# Quenting Q8.1 — Instrument Adapter SDK

Status: verified and merged in PR #252 as `6869cb61096a36dc874dd36e518ad47ed87feef5`.

## Scope

Q8.1 introduces a provider-neutral asynchronous contract for laboratory instruments. Quenting core remains usable without vendor SDKs, credentials, network access or physical equipment. An application must explicitly supply the adapter and authorize each operation.

## Public API

The API is exported from `idiot.quenting`:

- `INSTRUMENT_ADAPTER_SCHEMA_VERSION`
- `InstrumentCapabilities` — stable instrument identity, provider/model, supported operations, required safety-check declarations, maximum operation timeout and cancellation support.
- `InstrumentIdentity` — adapter-reported instrument identity.
- `InstrumentRequest` — request ID, operation, finite JSON parameters, timeout, operator and authorization identifiers, safety-check acknowledgements and provenance.
- `InstrumentMeasurement` — typed finite value, unit, non-negative uncertainty and JSON metadata.
- `InstrumentExecutionResult` — request/instrument identity, status, measurements, timezone-aware timestamps, provider job ID and provenance.
- `InstrumentAdapter` — async connect, identify, configure, execute, cancel and disconnect protocol.
- `InstrumentAdapterRunner` — explicit adapter lifecycle, capability/identity validation, safety declaration checks, timeout/cancellation and result validation.
- `InstrumentAdapterError` and `InstrumentTimeoutError` — fail-closed adapter errors.
- `DeterministicInstrumentSimulator` — software-only reference adapter for deterministic tests and local examples.

## Contract behavior

- Capability declarations are versioned and require a non-empty, unique operation list.
- The runner accepts only an explicitly supplied adapter. It does not auto-discover or select devices.
- The adapter's identified instrument ID and model must match its declared capabilities.
- Each request requires operator and authorization identifiers, and includes explicit safety-check acknowledgements.
- Required safety checks must be present before execution; operations and requested timeouts must be within declared capabilities.
- Parameters, configuration, measurement metadata and provenance must be finite JSON-compatible mappings.
- The runner bounds execution using the request timeout and asks the adapter to cancel when the timeout expires and cancellation is declared.
- Completed results must match the submitted request and selected instrument and include typed measurements.
- The deterministic simulator identifies its results as software simulation.

## Trust and safety boundary

Operator names, authorization IDs and safety-check acknowledgements are caller declarations. The SDK does not authenticate an operator, validate an approval in an external authorization service, inspect a physical interlock, enforce laboratory procedures, or independently verify provider-reported identity. Vendor credentials, transport, device discovery, safety systems and live execution authorization remain the responsibility of the host application and selected adapter.

No vendor integration, physical instrument connection or laboratory measurement is bundled or claimed. The simulator is not evidence of hardware operation.

## Tests and acceptance

`tests/test_quenting_q8_1_instrument_sdk.py` covers schema and input validation, explicit lifecycle, identity mismatch, configuration, unsupported operations, missing safety acknowledgements, timeout bounds, cancellation, malformed results, fail-closed behavior and deterministic software simulation.

Acceptance additionally requires the complete Python 3.9–3.13 CI matrix, all five MPS optional-extra jobs, wheel/sdist package audits, latest-head PR checks, merge, post-merge main CI and tracker deployment.


## Corrected-head CI evidence

PR CI run [#47827097952](https://github.com/purple-idiot/purpleidiot/actions/runs/47827097952) passed all ten jobs across Python 3.9–3.13 and the five MPS optional-extra jobs. The Python 3.11 full suite ran 1,331 tests (23 skipped), including all 22 focused Q8.1 tests. Wheel/sdist package-content audits, clean installs and optional-extra package checks passed. Post-merge main CI #47827729949 passed all ten jobs and tracker deployment #47827730457 succeeded. Q8.1 is verified.
