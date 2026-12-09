# UEIF Q3.2 — Requirement-to-Design Traceability

**Status:** Complete — merged in PR #338 (`5a2147a7ec1dda2ea7be8ad06300b3b953bd3c5c`); 10/10 CI jobs passed  
**Parent:** Q3 — Engineering Intent, Traceability and Revision Control  
**Depends on:** Q3.1 — domain-owned requirement intake

## Objective

Connect each exact, digest-bound requirement intake record to domain-owned design objects at immutable revisions. UEIF stores relationship identity and explicit coverage assertions; it does not interpret product or quantum design semantics.

## Ownership boundary

- TACTO owns product/electronics object identity, object types, revision creation and design validation.
- Quenting owns quantum/IC object identity, object types, revision creation and design validation.
- UEIF owns only neutral trace-link identity, requirement-envelope binding, opaque design-object references, relationship labels and coverage-state recording.
- Human/domain review owns whether a coverage assertion is adequate. A recorded `covered` state is an assertion, not an independently verified engineering fact.

## Neutral contract

`DesignObjectRef` identifies a domain-owned object using its exact domain, object ID, immutable revision, object kind and optional SHA-256 content digest.

`RequirementTraceLink` binds:
- the UEIF requirement reference ID;
- the digest of the complete immutable requirement envelope;
- one exact design-object revision;
- a relationship (`implements`, `decomposes_into`, `allocated_to`, `constrains`, or `derived_from`);
- an explicit coverage state (`covered`, `partial`, `uncovered`, `unknown`, or `not_applicable`);
- rationale for every state other than `covered`; and
- the recording timestamp and schema version.

The requirement and target design object must have the same domain. Cross-domain links are rejected rather than silently bridged.

## Revision and coverage rules

1. A link is bound to the exact requirement envelope digest and exact target object revision.
2. Editing a requirement or design object creates a new immutable revision and a new trace link; existing links are not rewritten.
3. A changed requirement envelope changes the link's requirement digest.
4. `partial`, `uncovered`, `unknown` and `not_applicable` require an explicit rationale.
5. `covered` means a domain/human assertion only; it does not imply verification, approval, simulation success or fabrication readiness.
6. This milestone does not calculate aggregate coverage percentages or infer missing links. A future readiness report can derive gaps from a complete domain-owned trace set.
7. No domain object payload is copied into UEIF; references and optional content digests are retained.

## Acceptance tests

- Exact requirement envelope digest and exact design-object revision are preserved.
- New requirement revisions produce different trace bindings.
- Cross-domain links are rejected.
- Invalid object digests, relationship names and schema versions are rejected.
- Every non-covered state requires a rationale.
- Python 3.9–3.13 CI passes and the public neutral contract is exported.

## Non-goals

- Universal TACTO/Quenting design-object schemas.
- Automatically deciding whether a requirement is satisfied.
- Verification plans or test-result mapping (Q3.7/Q4).
- Revision impact graph or stale-evidence invalidation (Q3.5).
- Review/approval identity and workflow (Q3.6).
- Native artifact registry (Q3.3).

## Closure gate

Close Q3.2 only after the neutral contract, tests, documentation and public exports are merged and CI/review pass. Domain-specific object resolvers and persistence remain host/domain responsibilities; no live design database is claimed by this contract-only slice.


## Implementation status (2026-12-09)

- Merged PR #338, merge commit `5a2147a7ec1dda2ea7be8ad06300b3b953bd3c5c`.
- Neutral `DesignObjectRef` and digest-bound `RequirementTraceLink` are public exports. The contract preserves exact design revisions, rejects cross-domain links and requires rationale for non-covered states.
- All 10 CI jobs passed before merge. Domain object resolution and durable trace-link persistence remain host/domain responsibilities.
