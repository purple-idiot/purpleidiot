# UEIF Q3.1 — Domain-Owned Requirement Intake

**Status:** Complete — merged in PR #337 (`9105fcd`); 10/10 CI jobs passed  
**Parent:** Q3 — Engineering Intent, Traceability and Revision Control  
**Baseline:** 2026-12-09

## Objective

Introduce a stable way for UEIF to receive and identify engineering requirements from TACTO and Quenting without moving requirement ownership into the shared framework or flattening their domain semantics.

UEIF coordinates identity, provenance and references. Each product remains authoritative for its requirement content, vocabulary, lifecycle and validation rules.

## Existing baseline

- TACTO already defines `ProductRequirement` in `src/idiot/tacto/models.py`, including a stable requirement ID, statement, category, priority, status, verification method and source.
- Quenting owns its quantum/netlist/device models, but the current inspected model surface does not expose an equivalent general requirement record.
- UEIF currently carries project/design identity and opaque payload/artifact references. It has no requirement intake or trace-link contract.

The implementation must extend these existing boundaries rather than duplicate TACTO's model or invent a universal quantum/electronics requirement schema.

## Ownership and data boundary

| Concern | Owner |
|---|---|
| Requirement statement, category, priority, status and domain-specific attributes | TACTO or Quenting |
| Units, tolerances, operating conditions and constraint semantics | Owning domain |
| Requirement source and accountable owner | Owning domain; source/owner identity is preserved in the intake evidence |
| Stable cross-system requirement identity and source revision reference | Domain bridge, represented in UEIF as an opaque reference |
| Intake timestamp, source digest, project/design binding and provenance | UEIF host service |
| Requirement interpretation, approval and engineering adequacy | Owning domain and its human reviewers |

UEIF must not infer units, convert values, normalize domain taxonomies, silently approve requirements or treat an untrusted client-supplied owner as an authenticated actor.

## Proposed intake envelope

The shared contract is an identity/provenance envelope, not a universal requirement body. The envelope should carry:

- `requirement_ref_id`: stable UEIF-side reference ID;
- `domain`: exact domain namespace, such as `tacto.product` or `quenting.quantum`;
- `domain_requirement_id`: stable ID assigned by the owning domain;
- `design_ref`: exact domain design identity and revision;
- `source_ref`: opaque source identifier plus source revision/digest when available;
- `owner_ref`: opaque accountable-owner reference from the trusted domain/host boundary;
- `payload_ref`: opaque pointer to the domain-native requirement record;
- `payload_digest`: SHA-256 of the canonical native requirement bytes;
- `recorded_at`: host-generated UTC timestamp;
- `schema_version`: explicit version for the neutral intake envelope.

The native payload remains authoritative for statement, units, constraints, category, priority, status, verification method and domain-specific metadata. The UEIF envelope may expose safe display summaries, but those summaries must not replace or mutate the native payload.

## Intake flow

1. The owning domain validates a requirement using its own model and rules.
2. The trusted domain bridge serializes the native record canonically and computes its digest.
3. The host stores the bytes and returns an opaque payload reference; the bridge does not invent storage paths.
4. UEIF validates the domain/design binding, identifier, digest format and envelope schema.
5. UEIF records immutable intake provenance and returns the accepted reference.
6. Later changes create a new source revision/intake record; they do not overwrite the prior payload or digest.

## Validation and rejection rules

- Reject an unknown domain, empty identifiers, malformed digests, unsupported schema versions and mismatched design identity.
- Reject payload bytes whose computed digest differs from the declared digest.
- Reject duplicate requirement references within the same intake batch.
- Reject attempts to bind a requirement to a project/design in another domain.
- Do not accept a host identity, owner identity or approval actor from requirement payload content as authenticated identity.
- Preserve units and values exactly as supplied by the domain; no implicit unit conversion.
- A missing source or owner must be represented as explicitly unknown/unassigned, never fabricated.
- Intake acceptance means the record was structurally accepted and bound to its source digest; it does not mean the requirement is approved, complete, feasible or verified.

## Planned implementation slices

1. Add a frozen, versioned neutral requirement-reference/intake contract under `src/idiot/eda/`.
2. Add TACTO bridge mapping from the existing `ProductRequirement`; do not duplicate its model.
3. Add a Quenting-owned requirement record and bridge mapping using Quenting-specific payload semantics.
4. Add trusted host byte-ingestion hooks and immutable digest-bound intake records; do not choose a storage backend inside domain models.
5. Add/expand tests for canonical serialization, digest mismatch, domain isolation, revision identity, missing source/owner, duplicate intake and Python 3.9 compatibility.
6. Add trusted batch intake/persistence integration if required by the host, then document API examples and close the milestone only after CI and review.

## Non-goals

- A universal requirement language or universal constraints schema.
- Automatically generating or approving requirements with AI.
- Requirements-to-component traceability (Q3.2).
- A constraints/assumptions register (Q3.4).
- Verification planning or claims that requirements are satisfied.
- Changing existing TACTO requirement IDs, serialized data or APIs.
- Making UEIF mandatory for standalone TACTO or Quenting operation.

## Acceptance gate

Q3.1 is complete only when both domain bridges can intake their own validated native requirement records; every accepted record is immutable, digest-bound and tied to the correct domain design revision; malformed, tampered and cross-domain records are rejected; source/owner uncertainty is explicit; focused tests and Python 3.9–3.13 CI pass; and the API/ownership boundaries are documented.


## Implementation status (2026-12-09)

- Added frozen neutral `RequirementRef` with canonical digest, schema version, design binding and digest calculation from exact native payload bytes.
- Added TACTO mapping from its existing `ProductRequirement`; the bridge rejects a requirement not present on the supplied product.
- Added Quenting-owned `QuantumRequirement` with explicit quantum-domain categories, target value/unit, constraints, source and owner references, plus its UEIF bridge.
- Added focused tests for both domain mappings, payload digest behavior, invalid payloads, cross-domain rejection and finite JSON constraints.
- Merged and verified in PR #337; all 10 CI jobs passed. Host-side persistence and batch orchestration remain runtime integration responsibilities outside this neutral contract. No requirement is marked approved or verified by intake.
