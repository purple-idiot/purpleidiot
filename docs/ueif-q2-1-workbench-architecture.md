# UEIF Q2.1 — Shared EDA Workbench Architecture

Status: Architecture definition complete; implementation is gated on Q2.2.
Prerequisites: Q1.1–Q1.7 merged.
Host: existing Purple Idiot Studio.
Core: existing opt-in `idiot.eda` contracts and services.

## 1. Objective

Define one user-facing EDA workbench that can serve both TACTO and Quenting without merging their engineering models. The workbench is the Studio experience and orchestration boundary; UEIF remains the neutral integration layer; domain packages remain authoritative for design data.

The first release is a local, single-workspace experience consistent with the current Studio host. Multi-user collaboration, remote execution infrastructure and cloud tenancy are not implied.

## 2. Existing architecture to extend

The repository already has a FastAPI Studio host in `idiot.studio.server.create_app`, a local workspace root, TACTO and Quenting Studio surfaces, and the UEIF contracts/registry/job/provenance modules.

Q2 extends that host rather than creating a second server, a new application shell, or a duplicate project store. EDA routes and services must be opt-in and must not change the default behavior of Creative, TACTO or Quenting Studio.

## 3. Layer boundaries

```text
Purple Idiot Studio UI
  ├── Shared EDA Workbench (project list, tool selection, jobs, evidence)
  ├── TACTO engineering surface
  └── Quenting engineering surface
           │
           ▼
Studio EDA API / application service
  ├── Workspace-scoped project onboarding
  ├── Explicit adapter configuration and capability discovery
  ├── Request validation and job orchestration
  └── Artifact/provenance presentation
           │
           ▼
UEIF neutral core (idiot.eda)
  ├── Project / request / result contracts
  ├── Explicit adapter registry
  ├── Job lifecycle and stores
  └── Artifact verification / provenance
       ▲                         ▲
       │                         │
 TACTO bridge               Quenting bridge
       │                         │
 TACTO Product model        Quenting Netlist / quantum models
```

Dependency rules:

- Studio may compose UEIF and domain bridge APIs.
- UEIF core must not import Studio, TACTO or Quenting.
- TACTO and Quenting must not import each other.
- The TACTO and Quenting bridge modules remain explicit opt-in imports.
- UI code communicates with the backend through Studio API contracts; it does not import Python domain models.
- No vendor SDK or native CAD package is imported by the Studio host merely to render the workbench.

## 4. Shared workbench navigation and information model

The workbench owns a shared view of the EDA lifecycle, not a shared engineering schema.

Primary navigation:
1. **Projects** — UEIF project identity, originating domain, design revision and current state.
2. **Tools** — explicitly configured adapters, their declared capabilities and health/availability as reported by the host.
3. **Jobs** — requests, selected adapter, lifecycle state, timestamps and normalized errors.
4. **Evidence** — input/output artifact references, digest verification outcomes and provenance records.

A project card always identifies its domain (TACTO or Quenting) and links back to the domain-owned design. Domain-specific details are rendered by the owning TACTO or Quenting surface. The workbench does not reinterpret a quantum netlist as a PCB schematic or a TACTO BOM as a universal component model.

## 5. Core user flows

### A. Onboard a design

1. User selects an existing TACTO product or Quenting design.
2. Studio invokes only the matching domain bridge.
3. The bridge creates a neutral `ProjectManifest`; the host supplies and stores the domain payload and URI.
4. Studio persists the manifest in the workspace and records its source domain/design identity.
5. The project appears in the shared EDA project list.

No implicit copy, migration or rewrite of domain-native data is performed. A project manifest is a reference envelope, not a replacement for the source design.

### B. Configure and select a tool

1. A developer/host explicitly configures an adapter instance.
2. Studio displays its declared `ToolCapabilities`, supported operations and formats.
3. User chooses an eligible adapter for the requested operation.
4. Studio validates the request against that adapter.
5. No adapter is silently selected when multiple candidates match; the user/host must make the selection.

The initial UI supports registered/configured adapters only. It does not download tools, discover Python packages, import arbitrary module names, execute shell commands, or install vendor software.

### C. Submit and monitor a job

1. Studio builds an `EDARequest` bound to the selected project and adapter.
2. UEIF creates and updates an `EDAJob` through the host-provided job store.
3. The UI refreshes job status from the API; it does not hold the authoritative lifecycle state.
4. Cancellation is displayed as a request until the provider reports a terminal state.
5. Failures show normalized error code/message and preserve provider-neutral job identity.

### D. Review evidence

1. Studio displays output artifact metadata and provenance.
2. Host-provided bytes may be passed to the UEIF digest verifier.
3. Unavailable artifacts remain explicitly unverified.
4. The UI distinguishes provider-reported success from verified artifact integrity.
5. No UI state may label a provider run as fabrication-ready, certified or sign-off complete unless a separately defined and verified domain workflow supports that claim.

## 6. Workspace persistence boundary

The first workbench release follows the existing local Studio workspace model. EDA persistence is isolated beneath a dedicated EDA workspace/service boundary and must not write into Creative, TACTO or Quenting storage formats.

The architecture requires host-provided interfaces for:
- Project manifest persistence and lookup.
- Explicit adapter configuration/registration.
- Job persistence.
- Provenance persistence.
- Artifact byte access and storage.

The in-memory UEIF stores remain test/demo implementations only. Q2 must not quietly promote them to durable user history. The initial persistence implementation should use the repository's established local-workspace conventions; the exact storage format and migration strategy are specified and tested in Q2.2 before runtime implementation.

## 7. Proposed Studio API surface

The following is a design target, not an assertion that these routes already exist:

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/eda/projects` | List onboarded EDA projects |
| POST | `/api/eda/projects` | Onboard a TACTO or Quenting source design |
| GET | `/api/eda/projects/{project_id}` | Read project envelope and source link |
| GET | `/api/eda/tools` | List explicitly configured adapters/capabilities |
| POST | `/api/eda/tools` | Configure/register an allowed adapter through a trusted host path |
| GET | `/api/eda/jobs` | List jobs with bounded filters/pagination |
| POST | `/api/eda/projects/{project_id}/jobs` | Validate and submit a selected-adapter request |
| GET | `/api/eda/jobs/{job_id}` | Read authoritative job state |
| POST | `/api/eda/jobs/{job_id}/cancel` | Request cancellation |
| GET | `/api/eda/projects/{project_id}/evidence` | List artifact and provenance summaries |
| GET | `/api/eda/evidence/{provenance_id}` | Read a provenance record |

Route payloads must use versioned neutral contracts and strict field allowlists. API responses must not expose filesystem paths, secrets, environment variables or arbitrary provider configuration values. Artifact downloads require a separate bounded, path-confined host API; a raw URI must never be treated as a filesystem path.

## 8. Security and operational constraints

- Bind to the existing Studio local-host security posture; do not imply internet-facing authentication or multi-user authorization.
- Keep adapter registration explicit and developer/host controlled. No import-by-string, automatic entry-point discovery, arbitrary executable paths or shell interpolation.
- Provider credentials are not stored in project manifests, job payloads, UI responses or provenance metadata. Secret storage is a separate host responsibility.
- Validate every project ID, job ID, artifact ID and adapter ID at the API boundary.
- Constrain artifact reads to host-approved workspace storage; never fetch arbitrary network URLs from user-supplied artifact references.
- Apply request-size, result-size and pagination bounds before enabling provider execution from the UI.
- Preserve error normalization and avoid returning raw tracebacks or secrets to the browser.
- Keep long-running provider work out of the request/response event loop; execution strategy is selected in a later implementation milestone.

## 9. Delivery sequence after Q2.1

- **Q2.2 — Workbench workspace and project onboarding:** persistence boundary, source selectors, TACTO/Quenting bridge invocation, project list/detail APIs and UI shell.
- **Q2.3 — Adapter configuration and selection:** trusted host registration, capability presentation, explicit selection and request validation.
- **Q2.4 — Job operations and evidence viewer:** job list/detail/cancel, status refresh, artifact summaries, provenance and verification display.
- **Q2.5 — External provider integration:** one deliberately selected provider adapter behind the existing protocol, with isolated optional dependencies and conformance tests. Provider choice is not baked into the core.
- **Q2.6 — End-to-end acceptance and release:** TACTO and Quenting onboarding, configured adapter flow, lifecycle/error/cancellation cases, evidence integrity, packaging and regression CI.

## 10. Q2.1 acceptance criteria

1. The existing Studio host is identified as the workbench host; no parallel application/server is proposed.
2. UI, Studio application service, UEIF core and domain bridges have explicit dependency boundaries.
3. Shared project/tool/job/evidence views are defined without a universal design schema.
4. TACTO and Quenting onboarding flows preserve domain ownership and source data.
5. Adapter choice is explicit; no automatic provider installation, discovery or execution is introduced.
6. Job lifecycle and evidence trust semantics match the merged Q1 contracts.
7. Local workspace persistence and artifact access boundaries are specified without claiming durable storage from in-memory stores.
8. Q2.2 has a bounded, testable implementation scope.

Q2.1 is architecture-only. It adds no runtime routes, UI controls, provider integrations, storage migrations or execution behavior.
