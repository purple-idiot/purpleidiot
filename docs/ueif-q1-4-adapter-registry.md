# UEIF Q1.4 — Explicit Adapter Registry

Status: Implementation in progress.
Prerequisites: Q1.1 repository audit, Q1.2 common contract, and Q1.3 neutral contracts are merged.
Package: `src/idiot/eda/`

## Scope

Q1.4 adds explicit in-process adapter registration and capability lookup. It does not execute tools, create jobs, discover installed plugins, load Python modules dynamically, or select a provider on behalf of the host.

## Adapter contract

`EDAAdapter` is a runtime-checkable structural protocol. A host-supplied adapter exposes:

- `capabilities`: immutable `ToolCapabilities` declaration.
- `validate(request)`: domain/tool-specific request validation.
- `submit(request)`: submission boundary returning a provider-scoped job identifier.
- `status(job_id)`: provider job-state query.
- `cancel(job_id)`: cancellation request; acceptance is not proof that cancellation completed.

The protocol defines the adapter surface only. Execution semantics, state normalization, timeouts and retries are implemented by the later orchestration milestone.

## Registry behavior

`AdapterRegistry` provides:

- Explicit registration of already-constructed, trusted adapter instances.
- Adapter identity based on `ToolCapabilities.adapter_id`.
- Duplicate identity rejection by default; replacement requires `replace=True`.
- Direct lookup and explicit unregister operations.
- Capability filtering by operation, input format and output format.
- Deterministic result ordering by adapter ID.
- Read-only capability listing for host selection and UI presentation.

An empty capability-filter result is returned as an empty tuple. The registry never chooses a default adapter.

## Security and dependency boundaries

- No entry-point scan, import-by-string, arbitrary plugin discovery or project-controlled code execution.
- No subprocess, shell, network, filesystem or credential handling.
- No external runtime dependency.
- UEIF imports neither TACTO nor Quenting.
- TACTO and Quenting remain independently usable without registering UEIF.
- Registered adapters are trusted host-supplied Python objects; process isolation for untrusted adapters requires a separate future design.

## Q1.4 acceptance criteria

1. Incomplete adapter objects are rejected.
2. Adapter capabilities must be a valid `ToolCapabilities` instance.
3. Duplicate IDs fail closed unless replacement is explicit.
4. Lookup, removal and missing-ID behavior are deterministic.
5. Operation and format filters are intersected, not unioned.
6. Capability results are sorted deterministically.
7. No dynamic plugin loading or implicit adapter selection is introduced.
8. Python 3.9–3.13 CI and the existing Quenting Q7 regression suite remain green.

## Next milestone

Q1.5 implements the bounded execution/job lifecycle on top of the adapter contract. It will own job identity, state transitions, cancellation reporting, timeout policy and normalized adapter failures. Q1.4 does not pre-empt that work.
