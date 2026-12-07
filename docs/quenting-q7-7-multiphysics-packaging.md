# Q7.7 — Multiphysics and Packaging Adapter Contracts

Status: verified and merged to `main` in PR #249 as `753b7e7b8c1b1808f7d805821e5a0a5fe32a79be`. PR CI #47820344678 and post-merge main CI #47822657556 passed all ten jobs; tracker deployment #47822657856 succeeded.

## Scope

Q7.7 establishes provider-neutral execution contracts for four explicitly selected analysis kinds: electromagnetic, optical, thermal and packaging. It does not bundle solvers, infer missing material/process properties, generate package stackups, or claim physical qualification.

## Public API

- `MultiphysicsRequest`: immutable request bound to design identity/revision, exact geometry and PDK SHA-256 digests, finite JSON-compatible inputs, non-empty provenance, and (for packaging only) an explicit package profile.
- `MultiphysicsCapabilities`: adapter/tool identity, supported analysis kinds and per-kind required input names.
- `MultiphysicsAdapter`: structural protocol exposing capabilities and `run(request)`.
- `MultiphysicsArtifact`: provider-reported report/log/field-data/package-report reference with media type and SHA-256.
- `MultiphysicsResult`: exact request digest, provider/tool identity, status, artifact references and metadata.
- `MultiphysicsRunner`: invokes only the supplied adapter and rejects unsupported kinds, missing inputs, exceptions, malformed results, mismatched request digests and mismatched tool identity.

## Analysis domains

| Kind | Intended contract boundary | Explicitly not included |
|---|---|---|
| Electromagnetic | Field/solver request, geometry and material input references | Maxwell solver, meshing, boundary-condition inference |
| Optical | Optical-material and waveguide analysis request | Mode solver, ray tracing, photonic solver |
| Thermal | Thermal boundary/load and material inputs | Heat-transfer solver, inferred thermal properties |
| Packaging | Explicit package profile/stackup and assembly analysis request | Substrate/board design, SI/PI solver, package co-design engine |

Inputs are provider-defined JSON-compatible data. Adapter capabilities can declare required input names; the core does not assign universal units or interpret domain-specific fields.

## Validation and evidence

- Requests require exact lowercase SHA-256 digests for geometry and PDK identity.
- Canonical JSON hashing is stable across mapping insertion order and rejects non-finite numbers.
- Packaging requests require an explicit package profile; other analysis kinds reject one.
- Completed results require a report (or package report) and a reproducibility log.
- The runner checks request digest, analysis kind, adapter identity and completed status.
- Artifact locations and digests are declarations from the provider; the core does not fetch or independently verify artifact bytes.
- A completed provider result means only that the adapter contract accepted a provider assertion. It is not proof of physical accuracy, package reliability, thermal safety, electromagnetic/optical correctness or foundry acceptance.

## Acceptance tests

`tests/test_quenting_q7_7_multiphysics.py` covers all four request kinds, package-profile gating, provenance/digest validation, finite JSON inputs, canonical digest stability, required inputs, unsupported kinds, adapter exceptions, malformed artifacts, request digest mismatch and adapter identity mismatch.

## Deferred

Concrete EM/optical/thermal/package solvers, meshing, material libraries, unit conversion, coupled multi-domain iteration, calibration against measurements, independent artifact-byte verification, vendor integrations and external qualification are deferred. A real PDK/package fixture and independent engineering review remain necessary for a technology flow.
