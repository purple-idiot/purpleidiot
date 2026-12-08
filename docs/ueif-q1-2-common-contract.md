# UEIF Q1.2 — Common Contract and Compatibility Design

Status: Design proposal; no runtime code or public API changed.
Parent: Q1.1 repository audit.
Target package boundary: `src/idiot/eda/` (opt-in, domain-neutral).
Compatibility baseline: preserve existing TACTO and Quenting APIs and standalone operation.

## 1. Decision summary

UEIF is a shared EDA integration and orchestration service, not a universal CAD authoring engine. It standardizes how a host identifies a design, selects an explicitly configured tool adapter, submits bounded work, tracks its lifecycle, and retains attributable artifacts and provider assertions.

The core MUST NOT own PCB, schematic, quantum-chip, mechanical-CAD, PDK, or product-requirement semantics. Those remain in their domain modules. UEIF carries a typed envelope plus an opaque, domain-owned payload reference. Adapters translate between that payload and a particular external tool.

The first implementation is an opt-in Python package in the existing monorepo. No new repository, mandatory dependency, external tool, provider, or hardware target is selected.

## 2. Dependency and ownership rules

```text
TACTO requirements/product architecture -> TACTO EDA adapter --+
                                                               +--> idiot.eda core
Quenting logical netlist/placement/PDK --> Quenting EDA adapter -+
                                                                  |
                                                                  +--> explicitly configured tool adapters
```

- `idiot.eda` MUST NOT import `idiot.tacto` or `idiot.quenting`.
- TACTO and Quenting MUST NOT import one another.
- Both domain modules remain usable when UEIF is not installed or registered.
- Domain adapters live with their owning domain package.
- Tool adapters are opt-in and explicitly registered; no automatic executable discovery or implicit code loading.
- Existing Quenting Q7 public contracts remain in place. Extraction uses compatibility facades or adapters, never a breaking move.

## 3. Neutral project envelope and file format

A UEIF project envelope identifies work without interpreting domain content. The initial interchange format is UTF-8 JSON, with a required format identifier and schema version. A project can be stored as a single `.ueif.json` manifest alongside referenced source and evidence artifacts; the manifest does not embed arbitrary binary payloads.

Required envelope fields:

| Field | Meaning |
|---|---|
| `format` | Constant `purple-idiot-ueif-project` |
| `schema_version` | Versioned envelope contract, initially `1.0` |
| `project_id` | Stable caller-supplied identifier |
| `name` | Human-readable project name |
| `domain` | Namespaced domain key, e.g. `tacto.electronics` or `quenting.quantum` |
| `design_ref` | Domain-owned design identifier and revision |
| `payload_ref` | Opaque reference to domain-owned source data |
| `artifacts` | Optional immutable input/output artifact references |
| `metadata` | Finite JSON-compatible, non-authoritative extension data |

The envelope MUST NOT require a shared universal component, pin, net, layer, geometry, requirement, or PDK schema. Unknown optional metadata is preserved where possible; unknown major schema versions are rejected. A minor compatible version may add optional fields only.

Example:

```json
{
  "format": "purple-idiot-ueif-project",
  "schema_version": "1.0",
  "project_id": "controller-board-a",
  "name": "Controller board",
  "domain": "tacto.electronics",
  "design_ref": {"id": "product-42", "revision": "rev-3"},
  "payload_ref": {"kind": "domain-native", "uri": "workspace://product-42/eda/source"},
  "artifacts": [],
  "metadata": {}
}
```

The URI above is illustrative, not a mandated storage backend or a promise that a workspace resolver is implemented. Resolvers belong to the host/domain integration and must enforce their own path and access boundaries.

## 4. Component and design model boundary

There is no single UEIF electrical component class. The shared core uses only identity-bearing references and capability-neutral descriptors:

- `DesignRef`: domain, design ID, revision, optional content digest.
- `PayloadRef`: media/type hint and opaque URI or host-resolved key.
- `ArtifactRef`: artifact ID, role, media type, immutable location/reference, SHA-256 digest, and optional size.
- `ToolDescriptor`: adapter ID/version, tool name/version, declared operations, input/output formats, and capability metadata.

Domain ownership:

- TACTO owns product requirements, architecture components, BOM identity, reference designators, and electronics/PCB-specific design models.
- Quenting owns logical netlists, qubit/coupler placement, PDK manifests, design-rule metadata, geometry, and quantum physical-design models.
- Domain adapters validate and translate their own native models. The core validates only envelope shape, identity, artifact integrity metadata, and adapter contract compliance.

## 5. Core contracts and public API proposal

The following are conceptual names; final Python symbol names are fixed during Q1.3 implementation review.

| Contract | Responsibility |
|---|---|
| `DesignRef` / `ProjectManifest` | Stable design identity and neutral project envelope |
| `ArtifactRef` | Content-addressed input/output/evidence reference |
| `ToolCapabilities` | Declared operations, formats, limits and feature flags |
| `EDARequest` | Request ID, design ref, operation, input refs, options and idempotency key |
| `EDAResult` | Request digest, status, summary, artifact refs and provider metadata |
| `EDAAdapter` | Adapter protocol: capabilities plus validate/submit/status/cancel boundary |
| `AdapterRegistry` | Explicit registration, lookup and capability matching |
| `JobStore` | Host-provided persistence boundary for job state |
| `EDAService` | Validation, selection, submission, polling, cancellation and result capture |

Proposed host-facing flow:

1. Construct a domain-owned design and translate it to a `ProjectManifest` plus input artifact references.
2. Register a caller-selected adapter instance.
3. Query declared capabilities and explicitly select a compatible adapter.
4. Submit a validated immutable request.
5. Receive a job identifier and poll or cancel through the service.
6. Validate the returned result envelope and artifact digests; persist provenance and evidence references.
7. Let the domain adapter map provider assertions into domain-specific review/evidence records.

No default adapter is selected. No shell command, executable path, network endpoint, or plugin package is loaded from untrusted project data.

## 6. Job lifecycle and failure semantics

Canonical states: `queued`, `running`, `succeeded`, `failed`, `cancel_requested`, `cancelled`, `unknown`.

- Terminal states are `succeeded`, `failed`, `cancelled`, and `unknown`.
- State transitions are monotonic; terminal states cannot silently return to running.
- Cancellation is a request, not proof that the provider stopped. The final provider state must be recorded.
- Adapter exceptions are normalized to stable error codes with bounded, sanitized messages; raw tracebacks are host diagnostics, not user-facing result payloads.
- Timeouts, retries, concurrency limits and persistence are explicit host/service policy, not hidden adapter behavior.
- An idempotency key prevents accidental duplicate submission only when the selected adapter declares support; otherwise the service reports that limitation.

## 7. Artifact trust, provenance and evidence

Every artifact reference carries a SHA-256 digest and a role. The service verifies available bytes against the digest when bytes are accessible; if only an external URI is supplied, it records the digest as provider/host asserted and marks verification as unavailable rather than claiming verification.

Provenance records bind:
- request and result digests;
- project/design identity and input artifact digests;
- adapter identity/version and declared tool identity/version;
- submission/completion timestamps and terminal state;
- provider-reported summary and output artifact references.

A successful provider result means the provider reported success under its own tool semantics. It is not independent proof of physical correctness, certification, DRC/LVS sign-off, fabrication readiness, or foundry acceptance. Human/domain review gates remain external.

## 8. Adapter loading and security policy

Q1 implementation begins with explicit in-process registration only. No automatic Python entry-point loading, import-by-string, arbitrary plugin discovery, shell interpolation, or execution of project-supplied commands is permitted in the baseline.

Adapters are trusted code supplied by the host. Any future out-of-process adapter requires a separate design for process isolation, executable allowlists, environment control, resource/time limits, cancellation, filesystem confinement, and network policy. Credentials must not be stored in project manifests or logs.

## 9. Compatibility and versioning

- Python baseline remains 3.9+.
- Core has no mandatory third-party runtime dependencies.
- UEIF is opt-in; it is not automatically registered by the framework.
- Envelope and API versions are explicit. Reject unsupported major versions; preserve compatible optional metadata.
- Existing Quenting Q7 APIs, serialized records, digests and behavior remain unchanged through Q1. No direct class relocation is planned.
- TACTO and Quenting adapters are optional extras/modules and must not introduce cross-domain imports.
- Contract changes require fixtures for both domain adapters and compatibility tests against existing Quenting Q7 examples.
- No migration of existing TACTO or Quenting workspaces is required for the first release.

## 10. Q1.2 acceptance criteria

1. A documented, versioned, domain-neutral project envelope exists.
2. Domain-owned design/component schemas are explicitly kept outside the core.
3. Tool, capability, request, result, artifact and adapter responsibilities are defined.
4. Job lifecycle, cancellation, failure normalization and idempotency limits are explicit.
5. Artifact integrity and provider-assertion trust boundaries are explicit.
6. Adapter loading is opt-in and safe by default.
7. Python 3.9+, zero mandatory dependencies, and standalone TACTO/Quenting operation are preserved.
8. Quenting Q7 compatibility is a hard regression gate.
9. No real external EDA tool, CAD engine, simulator, PDK, or hardware is selected by this design.

## 11. Q1.3 implementation gate

After review and acceptance of this contract, Q1.3 may implement the neutral project/artifact/capability/request/result contracts and validation tests in `src/idiot/eda/`. Registry, job orchestration, provenance persistence and domain adapters remain separately gated milestones; no implementation is smuggled into this design-only step.
