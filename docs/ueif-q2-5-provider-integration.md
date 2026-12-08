# UEIF Q2.5 — External Provider Integration Plan

Status: Q2.5.1 architecture and acceptance plan complete. Q2.5.2 is gated on an explicit provider selection.

## 1. Objective

Connect a real external EDA tool to the existing Studio workbench through the neutral `idiot.eda.EDAAdapter` protocol. Keep the core dependency-free and preserve independent TACTO and Quenting design ownership.

Q2.5 is not a generic executable launcher. It adds one deliberately selected provider integration, with its dependencies isolated from the default installation and with explicit host configuration.

## 2. Verified baseline

The merged baseline already provides:

- Versioned neutral project, request, result, artifact and capability contracts.
- Explicit in-process adapter registration; no package discovery or import-by-string.
- Capability matching and explicit adapter selection.
- Durable Studio jobs, refresh/cancellation requests, result summaries and provenance.
- Input payload digest verification and bounded public evidence.
- TACTO and Quenting project bridges without cross-domain imports.

The remaining gap is a concrete external tool adapter, its optional dependency boundary, host-side configuration/availability diagnostics, and provider-specific conformance tests.

## 3. Integration shape

```text
Studio host configuration (trusted code / operator)
       |
       | constructs explicitly selected adapter instance
       v
UEIF AdapterRegistry
       |
       v
Existing EDAService -> durable job store -> provenance/evidence
       |
       v
Provider adapter (optional integration package)
       |
       v
External EDA tool / local service
```

Rules:

1. Provider-specific imports live only inside the optional adapter module or its optional dependency group.
2. The default Purple Idiot install must not import a vendor SDK or require an EDA executable.
3. Adapter instances are constructed by trusted host code and passed to `EDAStudioWorkspace`; no automatic discovery, import-by-string, auto-install, or hidden default.
4. User selection remains explicit when more than one adapter is configured.
5. Provider credentials remain in the host's environment/secret manager. They are never accepted in UI request options or persisted in jobs, manifests, or provenance.
6. Provider execution uses structured argument/data APIs. No shell interpolation, arbitrary command strings, or user-controlled executable paths.
7. Provider output is treated as an assertion. Artifact bytes are verified only when the adapter can supply them; a reported pass is not fabrication/foundry sign-off.
8. TACTO and Quenting bridges remain independent; no domain-specific model is imported by UEIF core.

## 4. Required adapter responsibilities

A concrete provider adapter must:

- Declare stable adapter/tool identity, version, operations, and supported media formats.
- Validate the selected operation and immutable request before side effects.
- Submit a request and return a provider-scoped job identifier.
- Normalize provider states into UEIF lifecycle states.
- Implement cancellation as a request, not as an assumed terminal result.
- Return bounded, sanitized error information.
- Expose structured result metadata and artifact references through the optional adapter result hooks where supported.
- Supply artifact bytes only through a confined/approved host integration path; never make the Studio server fetch arbitrary URLs supplied by a provider.
- Be testable without installing or running the real provider, using deterministic fake-provider fixtures.

## 5. Provider selection gate

The provider must be selected before Q2.5.2 implementation. The choice determines the correct integration surface and avoids pretending one EDA engine serves every design domain.

Candidate categories and their implications:

| Candidate | Strong fit | Important limitation |
|---|---|---|
| KiCad CLI | TACTO electronics/PCB workflows, schematic/PCB checks and manufacturing exports | Not a quantum-chip layout or foundry physical-verification engine |
| KLayout | IC/photonic layout viewing, GDSII/OASIS processing and scriptable geometry workflows; useful to Quenting | Not a complete schematic capture, SPICE simulator or full DRC/LVS sign-off stack by itself |
| ngspice | TACTO circuit simulation and supported analog models | Does not perform PCB layout, IC layout or quantum-chip physical verification |
| OpenROAD | Digital ASIC implementation and physical-design flows; potentially relevant to Quenting | Requires a technology/platform flow and is not a general PCB tool |

The initial provider should be chosen for a concrete first workflow, not marketed as a universal EDA backend. Additional providers can be added later through the same adapter protocol.

## 6. Q2.5 milestones

- **Q2.5.1 — integration boundary and acceptance plan:** complete. Audited the current protocol, Studio registration path, dependency policy and security boundaries; documented provider-selection criteria.
- **Q2.5.2 — selected provider adapter:** pending explicit provider choice. Implement optional dependencies, adapter implementation, host construction/configuration and deterministic conformance tests.
- **Q2.5.3 — Studio and operational acceptance:** pending Q2.5.2. Verify availability diagnostics, explicit selection, submit/refresh/cancel, normalized failures, result/evidence integrity, no-secret persistence, and Python 3.9–3.13 CI.

## 7. Q2.5.2 acceptance criteria

1. Default install and unrelated Studio/domain imports work without provider dependencies installed.
2. The selected adapter registers only when trusted host code explicitly enables it.
3. Capabilities match the real provider operations and formats; unsupported operations fail before execution.
4. Provider requests are validated and bound to the UEIF request digest.
5. Job lifecycle, cancellation, result identity and error normalization conform to UEIF.
6. Credentials and provider-private identifiers are not exposed in public API responses or evidence.
7. Provider output artifacts are bounded and digest-checked when bytes are available; otherwise marked unavailable.
8. Fake-provider tests cover success, violations/failure, unavailable provider, cancellation, malformed result and artifact integrity without requiring the real tool.
9. Python 3.9–3.13 build/test and optional-extra CI pass.
10. Documentation clearly states provider prerequisites and what a provider-reported pass does not certify.

## 8. Out of scope

- Automatically discovering/installing tools or plugins.
- Arbitrary shell execution or user-supplied executable paths.
- Storing provider secrets in Studio settings, jobs, manifests or evidence.
- Claiming physical/foundry sign-off or certification.
- Replacing domain-owned TACTO/Quenting design models.
- Selecting a provider silently or asserting that one engine supports every EDA discipline.
