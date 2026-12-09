# Quenting Q3.12 — Integration and Release Gate

Status: Verified — PR #199 integration gate plus PR #201 platform-compatibility enforcement; both full CI matrices passed.

## Purpose

Q3.12 is the integration and release gate for the original Q3 platform-physics
and device digital-twin foundations. It verifies that provider-neutral software
contracts can be exercised together. It does not claim physical accuracy,
predictive digital-twin behavior, vendor qualification, or real hardware
execution.

This original milestone is distinct from later benchmark-regression and
benchmark-evidence extension work. Those deliverables remain preserved and
are not renumbered or treated as substitutes for this gate.

## Required integration paths

### A. Platform physics and reference path

1. Create and round-trip a versioned device digital twin.
2. Create and round-trip a versioned reference dataset.
3. Discover an installed platform-model entry point as metadata only.
4. Require explicit host approval before loading plugin code.
5. Register the loaded plugin and select it by exact model ID.
6. Validate device/platform compatibility and exact input units before evaluation.
7. Evaluate the selected plugin explicitly.
8. Validate output identity, declared outputs, scope, units and uncertainty.
9. Compare outputs with a reference dataset using complete explicit mappings
   and caller-supplied exact-unit tolerances.
10. Preserve reference/model uncertainty semantics and provenance in the report.

### B. Hardware adapter path

1. Declare versioned hardware adapter capabilities.
2. Inspect the configured adapter's declared formats, supported platforms
   and shot limit.
3. Require an explicit `target_platform` when `supported_platforms` is non-empty,
   and reject an unsupported platform before adapter submission.
4. Keep adapter selection and provider configuration explicit; no default
   provider or silent fallback is introduced.
5. Submit a circuit only through an explicitly configured adapter and an
   explicitly compatible target platform.
6. Validate the returned execution result, including shot count, measurement
   counts and bitstring width.
7. Fail closed when no adapter is configured, a declared platform is missing or
   mismatched, or declared limits are exceeded. Empty platform declarations are
   treated as no declared platform restriction, not as inferred compatibility.

The integration test uses a synthetic adapter to exercise the complete
software contract without credentials, network calls, or a physical QPU.
Real provider adapters and physical execution require their own provider-
specific qualification; they are not implied by this software gate.

## Acceptance gate

- The platform/reference path passes end-to-end using synthetic, explicitly
  identified fixtures.
- Discovery does not load plugin code; loading without explicit approval fails.
- Incompatible device/platform selection fails before model evaluation.
- Reference mappings are explicit and exact-unit; tolerance status is not
  inferred when no tolerance is supplied.
- The hardware path exposes capabilities and executes through a configured
  fake adapter; no-backend and over-limit paths fail before submission.
- Execution result validation confirms shot count and bitstring structure.
- Integrated evidence is finite, JSON-serializable and labels synthetic
  execution accurately.
- Focused tests and the repository's complete Python 3.9–3.13 CI/build/package
  matrix pass before Q3.12 is marked verified.

## Explicit limitations

- A passing synthetic comparison is not experimental validation or proof of
  physical accuracy.
- Plugin loading executes third-party Python code in-process; approval is not
  a sandbox or cryptographic trust mechanism.
- Hardware capabilities are declarations by the adapter. The runner enforces a
  declared platform identifier match, but does not independently verify provider
  claims or physical suitability.
- The fake hardware adapter verifies contract integration only. It does not
  connect to or qualify a real QPU.
- No default platform, provider, adapter, unit conversion, uncertainty
  propagation, or automatic physical-parameter inference is introduced.

## Release decision

Q3.12 is complete only when its end-to-end tests and required CI checks pass
and the phase exit criteria are documented against merged source. This gate
does not authorize a package release, provider deployment, real hardware job,
or claim of physical qualification.
