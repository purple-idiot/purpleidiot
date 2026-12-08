# UEIF Q2.7 — Lazy Provider Lifecycle Architecture

**Status:** Architecture baseline / Q2.7.1 in progress  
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

## 7. API/SDK contract shape (conceptual)

The public contract should expose typed operations equivalent to:

- `list_providers()`
- `inspect_provider(provider_id)`
- `plan_install(provider_id, version=None)`
- `request_install(plan_id, authorization_context)`
- `verify_provider(provider_id)`

The API must not accept raw command strings, arbitrary URLs, shell fragments, environment dictionaries or caller-selected executable paths. Authorization context is minted/validated by the host, never trusted from an AI-generated request body. SDK calls should return structured states and evidence references, not imply installation success before the host process confirms it.

## 8. Evidence and audit

For every install attempt retain provider/manifest version, source identity, selected package/version, authorization actor and policy decision, timestamps, installer backend/version, bounded stdout/stderr references, exit state, integrity verification result and post-install probe. Secrets and license keys must never enter logs or provenance records.

Installation evidence is distinct from EDA job evidence. A provider becoming available does not close Q2.6 live-tool smoke acceptance.

## 9. Acceptance plan

| Milestone | Acceptance |
|---|---|
| Q2.7.1 Architecture and contracts | State model, manifest schema, authorization boundary, entry-point semantics and non-goals reviewed |
| Q2.7.2 Catalog and compatibility | Built-in declarative manifests validated; malformed/untrusted manifests rejected |
| Q2.7.3 Install backends | Explicit pinned install plan, integrity checks, existing-install reuse, bounded failure and no-shell tests |
| Q2.7.4 CLI/API/SDK | All entry points share one service; unauthorized requests cannot install; ordinary jobs never auto-install |
| Q2.7.5 Evidence and recovery | Auditable install records, secret redaction, cancellation/partial failure tests, Python 3.9–3.13 CI and clean core dependency report |

## 10. Out of scope

- Bundling EDA binaries or provider SDKs into the core package.
- Automatic installation on import, project open, adapter selection or job submission.
- Arbitrary user/model-provided installer commands or download URLs.
- Circumventing vendor licensing, administrator policy or operating-system security.
- Treating version probes or installation success as live-tool qualification, DRC/LVS pass, simulation correctness, foundry approval or certification.
