# UEIF Q5.8 — Security and Operational Acceptance

**Status:** In progress — exact-head CI passed 10/10; merge pending  
**Branch:** `ueif/q5-8-security-operational-acceptance`  
**Baseline:** Q5.7 backup integrity and evidence retention  
**Scope:** threat review, dependency review and cross-milestone operational regression.

## Objective

Close Q5 with an explicit security posture for the execution lifecycle. Review the trust boundaries introduced in Q5.1–Q5.7, record residual host responsibilities, inspect the runtime dependency surface and add regression tests that exercise critical fail-closed behavior across those contracts.

This is a software and architecture acceptance review. It is not a penetration test, independent security certification, live-host hardening assessment or guarantee that a deployment is secure.

## Threat model

### Assets

- Design inputs, native artifacts, generated outputs, provenance and backup manifests.
- Provider credentials and short-lived secret material.
- Host execution profiles, executable locations, remote runner identities and deployment allowlists.
- Job state, idempotency claims, resource budgets, telemetry and operational audit evidence.
- Workspace separation and TACTO/Quenting domain-owned design identity.

### Trust boundaries and adversaries

| Boundary | Threat / abuse case | UEIF control | Residual host responsibility |
|---|---|---|---|
| Project/request/model → host policy | Untrusted data attempts to select an executable, path, endpoint, provider or privilege | Explicit host-configured profiles and provider manifests; strict identifiers; remote deployment disabled by default; no model-supplied authorization | Authenticate operators and protect host configuration; validate API payloads at every entry point |
| Remote identity → runner authorization | Spoofed issuer, audience, deployment, runner ID, scope or expired identity | Host-authenticated identity contract, issuer/audience/scope/runner allowlists and explicit deployment enablement | Cryptographic token verification, key rotation, TLS trust, replay defense and network egress controls |
| Request → secret provider | Unauthorized purpose or unknown provider attempts to obtain credentials | Opaque references, purpose allowlists, mandatory host authorization and short-lived closeable lease | Vault security, access policy, rotation/revocation, process isolation and preventing trusted adapter copies |
| Job → resource consumption | Excessive runtime, memory, disk, output or concurrency | Immutable quota policy and deterministic evaluation | Measure and enforce limits in the process/container supervisor; terminate and reap processes |
| Retry/recovery → duplicate work | Replayed request or crash causes duplicate provider dispatch | Request/adapter-bound idempotency claims, atomic-store contract, bounded retry decisions and conservative reconciliation | Durable transactional store, atomic dispatch handoff, provider-side idempotency and operator handling of indeterminate jobs |
| Telemetry → information disclosure | Secrets, credentials, paths or high-cardinality identifiers leak through logs/metrics | Redaction, bounded attributes/labels and explicit host-supplied observations | Review custom exporters, logs, dashboards, retention, access control and downstream processors |
| Backup/evidence → corruption or premature deletion | Tampered bytes, incomplete inventory, legal hold ignored or deletion performed from advisory result | Exact manifest inventory, byte-size/SHA-256 verification, protected roles, keep-last and legal-hold precedence | Authenticated storage, encryption, atomic snapshots, semantic restore tests, legal review and separately authorized deletion |
| Workspace/domain → cross-tenant or cross-domain access | Artifact or project reference is replayed across workspace or domain | Workspace-scoped records and TACTO/Quenting identity checks in the existing regression suite | Enforce authorization in durable stores, API routes, object storage and deployment tenancy |

### Security invariants

1. No request, project file, browser client or model output may create or replace trusted host authorization.
2. Remote execution remains disabled unless a trusted host explicitly enables a configured deployment.
3. Secret material is resolved only after host authorization and is not serialized into UEIF records.
4. Quota decisions are not enforcement: the host must enforce them before/during execution.
5. A repeated idempotency key cannot authorize a second execution; uncertain dispatch is reconciled, not blindly replayed.
6. Telemetry must not contain raw credentials; metric labels remain bounded and exclude identifiers with unbounded cardinality.
7. Backup verification must fail closed on missing, extra, size-mismatched or digest-mismatched bytes. Retention eligibility is not deletion authorization.
8. Provider success, artifact integrity and software CI are not physical design sign-off, fabrication approval or certification.

## Dependency review

The repository's package metadata declares **no mandatory runtime dependencies** for the base distribution. Optional integrations are isolated under extras: Studio (FastAPI, Uvicorn and a version-bounded OpenTelemetry API for Python 3.10+), images (Pillow), OTIO, MPS (NumPy) and KiCad Python bindings. EDA provider executables are external host-managed tools and are not bundled in the core package.

Review findings and follow-up:

- Preserve the empty base `dependencies` list; importing `idiot.eda` must not require provider SDKs or external EDA tools.
- Keep optional dependencies behind their named extras and test the supported Python 3.9–3.13 matrix.
- The CI workflow uses GitHub-hosted actions referenced by major tags. Pinning third-party actions to reviewed full commit SHAs is a supply-chain hardening follow-up; the current workflow's read-only repository permission is a useful least-privilege baseline.
- No repository-wide lockfile or complete transitive dependency inventory is asserted by this source-level review. CI resolves version ranges at run time; deployment owners should generate and retain environment-specific lock/SBOM records and scan them on release.
- Provider package installation is a privileged host action. UEIF only plans and authorizes the supported fixed backend; OS package repository trust, signatures, patching and installed executable provenance remain host/operator responsibilities.

## Operational regression acceptance

The focused Q5 security acceptance suite exercises these cross-milestone invariants:

- Local executable paths reject parent traversal.
- A remote deployment is denied while disabled, even with an otherwise well-formed authenticated identity.
- Secret authorization denial occurs before the configured provider is called.
- Resource quota excess is surfaced as a host enforcement decision.
- Telemetry redacts credential-like values before serialization.
- Reusing an idempotency key returns reconciliation rather than a second execute decision.
- Backup verification rejects tampered bytes.

Existing Q5-specific suites remain required for complete coverage of profile lifecycle, remote identity allowlists, secret leases, quota boundaries, telemetry bounds, recovery concurrency, manifest integrity and retention policy.

## Acceptance criteria

- Threats, controls, trust boundaries and residual host responsibilities are documented without overstating UEIF guarantees.
- Dependency review accurately distinguishes base dependencies, optional extras and external host-managed tools.
- Cross-milestone security regression tests pass alongside the full existing suite.
- Python 3.9–3.13 CI and MPS optional-extra jobs pass on the exact PR head.
- Roadmap and interactive tracker agree on Q5.7 completion and Q5.8 status.
- No new mandatory dependency, network service, implicit execution, automatic deletion or secret persistence is introduced.

## Explicit non-goals

No penetration test or independent audit is claimed. No token cryptography, vault backend, process/container sandbox, OS resource enforcement, durable transactional store, backup storage engine, semantic restore, deletion engine, SBOM generator or vulnerability scanner is implemented by this milestone.

## Implementation sequence

1. Review Q5.1–Q5.7 contracts, repository dependency metadata and CI permissions.
2. Record the threat model, dependency findings and residual deployment risks.
3. Add cross-milestone operational regression tests without changing trusted-host ownership.
4. Run exact-head Python 3.9–3.13 and optional-extra CI; resolve every failure.
5. Update roadmap and tracker with the exact-head CI result; mark complete only after merge.
