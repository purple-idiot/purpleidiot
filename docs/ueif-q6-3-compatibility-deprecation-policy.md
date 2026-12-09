# UEIF Q6.3 — Compatibility and Deprecation Policy

Status: implementation proposal for review in PR.
Scope: stable API version identity, host/adapter compatibility negotiation, and machine-readable deprecation lifecycle.
Non-goals: automatic adapter discovery/loading, package installation, runtime migration, forced removal, or changes to TACTO/Quenting domain contracts.

## 1. Version layers

UEIF distinguishes three version concepts; they are not interchangeable:

- **UEIF API version** identifies the host-facing API surface. The initial stable baseline is `1.0.0`.
- **Contract schema version** identifies the serialized shape of a particular record family (for example, `EDA_CONTRACT_SCHEMA_VERSION = "1.0"`). A schema version is not a package or adapter API version.
- **Adapter and tool versions** identify the adapter implementation and external tool release. They remain declared independently in `ToolCapabilities`.

Stable UEIF API versions use strict `MAJOR.MINOR.PATCH` semantic versioning:

- MAJOR: breaking public API changes; adapters must explicitly declare a compatible major line.
- MINOR: backward-compatible additive API changes.
- PATCH: backward-compatible fixes and clarifications.

Stable negotiation currently accepts numeric `MAJOR.MINOR.PATCH` values only. Prerelease/build metadata is deliberately outside this first policy contract.

## 2. Adapter compatibility declaration and negotiation

A trusted host supplies its UEIF API version and the adapter's declared inclusive minimum/maximum compatible API versions to `negotiate_api_compatibility`. Negotiation returns an immutable, serializable decision with the normalized versions, compatibility boolean and reason.

Rules:

1. The minimum must not exceed the maximum.
2. An adapter compatibility range must stay within one major API line.
3. The host must use that same major line and fall inside the inclusive range.
4. A mismatch is a deterministic incompatible result; malformed declarations raise validation errors.
5. The check is metadata-only. It does not import, instantiate, execute, install or discover adapter code. The trusted host remains responsible for obtaining declarations and deciding whether to register an adapter.

The first version deliberately does not mutate the existing `ToolCapabilities` serialized shape or its digest. Hosts can carry compatibility declarations in trusted configuration until a separately reviewed schema evolution adds first-class fields.

## 3. Deprecation lifecycle

A `DeprecationNotice` identifies a public symbol/behavior, the API version in which deprecation begins, a later target removal version, and an optional replacement.

- Before `deprecated_in`: `active`.
- From `deprecated_in` up to (but excluding) `removal_in`: `deprecated`.
- At or after `removal_in`: `removal_due`.

The evaluator reports policy state; it does not emit warnings, alter imports, delete symbols, or guarantee removal. Removal remains a separately reviewed major-version/API change. A notice must have a strictly later removal version in the same major line.

## 4. Migration and support policy

- Keep the current stable API line supported while a replacement is introduced.
- Publish the replacement and migration guidance with every deprecation notice.
- Do not deprecate solely to rename an internal implementation detail that is not public.
- Do not silently reinterpret existing request fields, artifact digests, domain payloads or provider evidence.
- Preserve existing Quenting Q7 contracts and independent TACTO/Quenting domain ownership.
- Compatibility failures must be explicit and fail closed; no best-effort invocation across an unknown major version.
- Any future schema migration must define old/new fixtures, deterministic conversion rules, and round-trip or loss accounting before implementation.

## 5. Security and architecture boundaries

Compatibility metadata is untrusted until validated by the host. It cannot supply code locations, package sources, commands, executable paths, credentials, environment variables or network endpoints. Negotiation never triggers installation or dynamic loading. Adapters remain trusted host-supplied code under the existing execution boundary.

## 6. Acceptance evidence

- Strict semantic version parser and immutable version value.
- Deterministic inclusive range negotiation with major-version guardrails.
- Immutable, serializable deprecation notice/state and lifecycle evaluator.
- Tests for valid boundaries, malformed declarations, major mismatch and deprecation transitions.
- Public exports and Python 3.9–3.13 CI.
- No mutation to existing contract serialization/digests and no new runtime dependency.

## 7. Deferred decisions

Prerelease negotiation, cross-major compatibility shims, automatic warning emission, automated code removal, package metadata discovery and adapter manifest integration require separate evidence and review. They are not implied by this milestone.
