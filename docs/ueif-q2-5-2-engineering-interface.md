# Q2.5.2 — Typed AI-to-UEIF Engineering Interface

Status: Initial implementation proposed for review; focused CI and review pending.

## Purpose

Q2.5.2 establishes the guarded boundary between Purple Idiot's AI engineering layer and UEIF's deterministic execution services. The AI may propose a typed `EDARequest`; it cannot register adapters, choose executables or endpoints, invoke providers directly, or bypass UEIF jobs.

The gateway lives in `idiot.ai.engineering` because it is an AI orchestration boundary. It depends on UEIF's neutral contracts, adapter registry and job service; UEIF core does not depend on AI.

## Implemented contracts

- `EngineeringOperationPolicy`: trusted-host declaration binding one registered adapter and operation to an options JSON Schema, allowed design domains, accepted input media types, permitted artifact URI schemes, input-count limit and approval requirement.
- `EngineeringActionProposal`: immutable lifecycle envelope binding a proposal to the exact request and policy SHA-256 digests.
- `EngineeringActionRegistry`: explicit policy registration, fail-closed proposal validation, approval/rejection and dispatch through the existing `EDAService`. Its `as_ai_tool` helper exposes only proposal creation through Purple Idiot’s existing `ToolRegistry`; the model cannot approve or execute.

## Execution lifecycle

1. A trusted host registers an adapter in `AdapterRegistry`.
2. The same host registers an `EngineeringOperationPolicy` for an operation the adapter actually declares.
3. The host exposes `as_ai_tool` with a host-owned request schema and decoder; the model can submit a proposal envelope and proposal ID.
4. The gateway checks the adapter-operation allowlist, design domain, input count, input media types, artifact URI schemes and options schema.
5. Consequential operations enter `pending_approval`; only a reviewer accepted by the trusted host authorization callback can approve or reject them. A host may explicitly register a low-risk policy that does not require approval.
6. Before dispatch, the gateway rechecks request and policy digests and verifies that the supplied `EDAService` uses the exact trusted adapter registry.
7. The request is submitted only through `EDAService.submit`; the resulting job remains subject to UEIF lifecycle and evidence rules.

## Security boundaries

- Model-provided adapter IDs are only selectors into an explicit host allowlist; unknown IDs/operations fail closed.
- Model options are validated against a host-owned JSON Schema that is required to set `additionalProperties: false`.
- Artifact locations must use host-approved URI schemes (default: `workspace` and `artifact`). Raw `file://` and arbitrary `http(s)://` locations are rejected by default.
- Executable paths, endpoints, scripts, shell fragments, environment variables, credentials and raw process arguments are not represented by these contracts.
- Request and policy digests are rechecked at dispatch to detect mutation after proposal/approval. Reviewer identity is checked by a host-supplied authorization callback; without one, approval and rejection are denied. Reviewer identity is checked by a host-supplied authorization callback; without one, approval and rejection are denied.
- Dispatch exceptions are not copied verbatim into proposal records; potentially sensitive host/provider diagnostics remain in the trusted host.
- No provider adapter is auto-discovered or auto-installed.

## Scope limitations

The proposal registry is currently in-memory and is a reference implementation for tests and single-process hosts. Production deployment must add durable, access-controlled approval and audit persistence before enabling consequential operations. The gateway does not itself run an EDA tool, resolve artifact bytes, or prove engineering correctness. Real provider integrations and durable approval records are separate milestones.

## Focused acceptance coverage

The new `tests/test_eda_engineering.py` exercises schema/allowlist validation, approval and rejection, approved dispatch, repeat-execution idempotency, domain/media/URI restrictions, artifact-count bounds, registry identity, and request/policy digest mutation detection.

Fake-adapter tests do not constitute real-tool integration or fabrication sign-off. Full Python 3.9–3.13 CI remains a required acceptance gate.
