# UEIF Q2.7 — Lazy Provider Lifecycle Architecture

**Status:** Q2.7.1–Q2.7.5 complete; PRs #330–#334 merged  
**Date:** 2026-12-08  
**Scope:** Provider discovery, explicit installation, configuration and lifecycle entry points for KiCad, KLayout, ngspice, OpenROAD and future integrations.

## 1. Decision

UEIF remains a lightweight Python integration framework. The core package does not bundle EDA executables and does not require provider-specific SDKs to be installed. A provider is discovered or installed only through an explicit lifecycle request handled by a trusted host service.

A missing provider never causes a silent download. Normal job submission never installs software. It returns a structured unavailable/blocked result and, where policy permits, a user-facing installation action.

## 2. One lifecycle service, three entry points

- **CLI:** operator-facing commands such as `idiot eda providers list`, `doctor`, `plan-install` and `install`.
- **Host API:** authenticated local/host API used by Studio or another trusted application. It can inspect, plan and request installation subject to host authorization.
- **SDK:** typed Python interface for TACTO, Quenting and third-party host applications. It calls the same lifecycle service; it is not a second installer.

The entry points must not duplicate provider policy or installation logic. API/SDK requests from an untrusted client can request a plan but cannot authorize privileged installation.

## 3. Proposed lifecycle states

`unknown → catalogued → not_installed | installed_unverified → available`

Installation flow:

`not_installed → install_plan_created → awaiting_authorization → installing → post_install_verification → available`

Failure and recovery states:

- `blocked_policy`: host policy disallows the provider or source.
- `blocked_license`: license acceptance or entitlement is required.
- `install_failed`: installer returned a failure.
- `verification_failed`: post-install version/capability probe failed.
- `partial_install`: backend reports incomplete changes; preserve details and provide safe recovery guidance.
- `cancelled`: cancellation acknowledged by backend.

Do not collapse installed, available, qualified or live-smoke-passed into one status. Installation and version discovery do not prove design processing capability or physical correctness.

## 4. Provider manifest

A versioned declarative manifest should include:

- stable provider ID and manifest schema version;
- display name, adapter compatibility and supported operations;
- supported OS/architecture and version constraints;
- executable names and fixed version/capability probes;
- installation backend identifier and reviewed backend parameters;
- package identity, repository/source identity and pinned version;
- checksum/signature verification metadata where the ecosystem provides it;
- license/entitlement and administrator-permission requirements;
- post-install verification rules and known limitations.

Manifests are data, not executable scripts. They cannot contain arbitrary shell snippets, Tcl, Python, URLs to be fetched without policy, credential values, environment mutation instructions or unrestricted filesystem paths.

## 5. Installation safety

1. Existing compatible provider installations are detected and reused.
2. Installation requires an explicit CLI action or an authenticated host request plus trusted host authorization.
3. A dry-run/install plan is shown before consequential changes.
4. Installer backends are fixed, reviewed implementations selected by a trusted registry.
5. Process execution uses fixed executable identities and argument arrays with no shell interpolation.
6. Sources and versions are allowlisted/pinned; integrity is verified before installation where supported.
7. Network access, privilege escalation, license acceptance and OS package-manager changes follow host policy and user/admin consent.
8. Time, output size and process lifetime are bounded; cancellation and partial failure are recorded.
9. No AI model, project file, adapter payload or browser client can choose installer commands, executable paths, sources, versions or credentials.
10. Proprietary tools are not redistributed; UEIF may guide users to vendor-managed installation and then verify the configured executable.

## 6. Runtime discovery and reuse

Discovery checks configured executable paths and trusted host PATH resolution. It records resolved executable identity, version output and probe status. A path supplied by a user is accepted only through a trusted host configuration workflow and validated against host policy. Discovery does not execute arbitrary provider operations.

An installed provider can be:
- `available`: executable and required version probe pass;
- `installed_unverified`: location exists but verification has not passed;
- `incompatible`: version/platform does not satisfy manifest constraints;
- `blocked`: absent or inaccessible.

The existing Q2.6.3 preflight report should evolve compatibly or be wrapped by the lifecycle service; preserve its honest distinction between version preflight and live smoke.

## 7. Implemented CLI, host API and SDK contract

All three entry points delegate to `ProviderLifecycleService`; none implements a second installer.

### Python SDK

`idiot.eda.ProviderLifecycleService` exposes:

- `list_providers()`
- `inspect_provider(provider_id)`
- `plan_install(provider_id, version=None)`
- `request_install(plan_id)`
- `verify_provider(provider_id)`

A host may inject trusted `authorize_install` and `is_admin` callbacks when constructing the service. These callbacks are constructor-owned and cannot be supplied by an SDK request. Plans are in-memory, bounded to 64 pending entries and consumed once when installation is requested.

### CLI

The optional console entry point is `idiot-eda`:

- `idiot-eda providers list`
- `idiot-eda doctor [provider]`
- `idiot-eda plan-install PROVIDER [--version VERSION]`
- `idiot-eda install PROVIDER [--version VERSION]`
- `idiot-eda audit` (read and verify local installation evidence)

The install command displays the pinned package/version and requires the operator to type the exact `provider@version` confirmation in an interactive terminal. It does not invoke sudo or elevate privileges. The caller must already have administrator rights.

### Studio host API

The local Studio host exposes:

- `GET /api/eda/providers`
- `GET /api/eda/providers/{provider_id}`
- `POST /api/eda/providers/{provider_id}/install-plan` (body may contain only optional `version`)
- `POST /api/eda/providers/install/{plan_id}` (no client-supplied authorization payload)
- `GET /api/eda/install-audit` (digest-verified audit records)

The API defaults to read-only lifecycle access. Installation requests are denied unless the trusted host injects both authorization and administrator callbacks (or a preconfigured lifecycle service). A host deploying outside the default loopback-only Studio process must enforce client authentication and request authorization at its own middleware boundary. A client cannot supply a callback, actor identity or authorization context in the request body.

A successful package-manager operation is reported only as `installed_unverified`; the fixed provider version probe must separately pass before status becomes `available`. Version discovery is not live-tool smoke or engineering qualification.

## 8. Evidence and audit

Q2.7.5 implements a host-configured append-only JSONL audit store. It records a pre-install request event before any installer execution and a separate outcome event afterward. Records include provider/manifest identity, source policy, backend, package/version, platform, plan digest, host actor (when supplied), outcome state, return code and bounded output excerpts. Each record carries a unique event ID and SHA-256 digest, and the store exposes digest verification when reading records; the file is created with owner-only permissions and no-follow protection for its final path component where supported.

Sensitive field names and common inline bearer/token/password patterns are redacted before persistence. Audit storage is host-owned and request payloads cannot select its path. Installation is blocked if a durable audit sink is not configured or the pre-install event cannot be written. If the outcome event cannot be written after the package manager has run, the result explicitly reports \`audit_status=outcome_write_failed\`; the pre-install event remains available.

Package-manager nonzero exit and timeout are reported as \`partial_install\` because system changes may already have occurred. An interrupted operation is reported as \`cancelled\` with partial state unknown. UEIF does not claim rollback where the package manager cannot guarantee it; the operator must inspect the host package-manager state and rerun provider verification. A completed package-manager command remains \`installed_unverified\` until the fixed provider probe passes.

Installation evidence is distinct from EDA job evidence. A provider becoming available does not close Q2.6 live-tool smoke acceptance.
## 9. Acceptance plan

| Milestone | Acceptance |
|---|---|
| Q2.7.1 Architecture and contracts | State model, manifest schema, authorization boundary, entry-point semantics and non-goals reviewed | Complete — PR #330 |
| Q2.7.2 Catalog and compatibility | Built-in declarative manifests validated; malformed/untrusted manifests rejected | Complete — PR #331 |
| Q2.7.3 Install backends | Explicit pinned install plan, integrity checks, existing-install reuse, bounded failure and no-shell tests | Complete — PR #332, merge `0c7a876` |
| Q2.7.4 CLI/API/SDK | All entry points share one service; unauthorized requests cannot install; ordinary jobs never auto-install | Complete — PR #333, merge `728c577`; CI 10/10 |
| Q2.7.5 Evidence and recovery | Auditable install records, secret redaction, cancellation/partial failure tests, Python 3.9–3.13 CI and clean core dependency report | In progress — branch `ueif/q2-7-5-evidence-recovery`; append-only audit store, redaction and honest partial/cancelled states implemented; validation pending |

## 10. Out of scope

- Bundling EDA binaries or provider SDKs into the core package.
- Automatic installation on import, project open, adapter selection or job submission.
- Arbitrary user/model-provided installer commands or download URLs.
- Circumventing vendor licensing, administrator policy or operating-system security.
- Treating version probes or installation success as live-tool qualification, DRC/LVS pass, simulation correctness, foundry approval or certification.
