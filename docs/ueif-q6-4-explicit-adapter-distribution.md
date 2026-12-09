# UEIF Q6.4 — Explicit Adapter Distribution

**Status:** In progress  
**Scope:** administrator-controlled installation and update of third-party adapter distributions.

## Design

Q6.4 adds a host-owned distribution service for trusted, locally staged Python wheels. It is separate from Q2.7 provider installation: Q2.7 installs EDA executables such as KiCad and ngspice; Q6.4 installs third-party Python adapter packages implementing the UEIF adapter contract.

A trusted host constructs an AdapterDistributionManifest catalog. Each entry pins the adapter ID, Python distribution name/version, local wheel filename, SHA-256 digest and inclusive UEIF API compatibility range. Manifests are supplied by trusted host configuration, not project or browser payloads.

## Explicit workflow

1. An administrator stages a wheel in a host-controlled package directory.
2. The host creates a manifest after reviewing the package source, license and trustworthiness.
3. AdapterDistributionService.plan_install(adapter_id) verifies the wheel digest and embedded wheel METADATA and checks UEIF API compatibility.
4. A separate direct operator action calls install(plan_id). The service requires host-owned administrator and authorization callbacks plus a durable audit sink.
5. The service re-verifies the exact wheel before installation, records a pre-install audit event and invokes a fixed installer.
6. Successful installation is reported as installed_unverified. UEIF does not import the package, inspect entry points, instantiate an adapter or register it. Trusted host code must separately review and explicitly register an adapter instance.

Updates use the same workflow: stage and approve a new wheel/version, create a new manifest and plan, then explicitly authorize installation. No automatic replacement occurs because a newer version exists.

## Security boundaries

- Local wheel files only; no URLs, package downloads, source distributions or package-index access.
- SHA-256 is checked during planning and again immediately before installation.
- Wheel name/version metadata must match the trusted manifest.
- Fixed python -m pip install --upgrade --no-deps --no-index invocation; no shell or dependency resolution.
- Plans are one-use, bounded in memory and tied to the exact manifest and wheel digest.
- Installation requires trusted host authorization, administrator confirmation and a pre-install audit write.
- No dynamic imports, entry-point scanning, plugin discovery, auto-registration or automatic installation.
- No claim of sandboxing: an installed third-party Python package is executable code and must be treated as trusted administrator-approved software. Package installation can modify the Python environment; use a dedicated environment and review package provenance.
- Install success is not adapter conformance, runtime availability or EDA qualification. Run Q6.2 conformance separately and explicitly register only trusted instances.

## Current implementation

src/idiot/eda/adapter_distribution.py provides immutable manifests/plans, strict validation, wheel metadata and digest verification, a host-controlled plan/install service, one-use plans and audit events. pip_install_adapter_wheel is an optional fixed local-wheel installer; callers can inject a host-specific installer. No runtime dependency is added.

## Acceptance still required

- Full Python 3.9–3.13 and MPS optional-extra CI.
- Tests for malformed manifests, incompatible API ranges, digest/metadata mismatch, symlink/path escape, authorization denial, one-use plans, audit failure and update behavior.
- Host integration review for a dedicated environment and trusted catalog persistence.
- Explicit statement that install success does not imply import, registration, conformance or tool qualification.
