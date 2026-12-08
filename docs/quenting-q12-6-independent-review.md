# Quenting Q12.6 — Independent Review and Qualification Gate

Status: verified. Q12.6 is complete as the final software evidence review gate. Q12.6 is the final milestone in Q12; there is no Q12.7.

## Purpose

Q12.6 creates an immutable, reviewer-facing decision record bound to the exact Q12.5 evidence bundle digest. It checks the integrity of the submitted bundle, records the independent reviewer's declared identity and role, captures a complete checklist, records findings and preserves external evidence references without claiming to authenticate them.

## Public API

- `ReviewFinding`: finding identifier, severity, status, description and resolution/acceptance rationale.
- `ReferenceIndependentReview`: immutable review record, exact bundle digest, reviewer and submitter declarations, timestamp, scope, checklist, findings, external references, decision, qualification boundaries and review digest.
- `build_reference_independent_review(bundle, reviewer_identity, reviewer_role, submitter_identity, reviewed_at_utc, review_scope, checklist, findings=(), external_evidence_references=())`: verifies Q12.5 first, requires distinct reviewer and submitter identity strings, timezone-aware review timestamp, all required checklist responses and valid finding records.
- `verify_reference_independent_review(review, bundle)`: rechecks bundle binding, reviewer separation, decision logic, qualification boundaries and review digest.

## Required checklist

1. Q12.5 bundle integrity
2. Q12.1–Q12.5 upstream traceability
3. Reproducibility metadata
4. Evidence classification preservation
5. Calibration provenance
6. Physical handoff limitations
7. External dependencies
8. Risks and findings

Each item must be answered `pass`, `fail` or `not_applicable`. A not-applicable response requires a written rationale. A failed check blocks acceptance. Open major or blocking findings also block acceptance. Resolved or accepted findings require a rationale.

## Decision and qualification boundaries

The decision applies only to software evidence review. An accepted review means the declared Q12.5 software evidence passed this gate; it does not certify a chip, device, layout, process or product.

Physical qualification, foundry sign-off and production authorization remain `not_established` regardless of the software review decision. External evidence references are retained as caller-supplied references and remain `provided_not_independently_validated`; the gate does not authenticate external reports, signatures, identities or issuing authorities.

Reviewer independence is enforced by requiring distinct declared reviewer and submitter identity strings. The framework does not authenticate those identities or prove organizational separation. No instrument acquisition, physical DRC/LVS, foundry review, qualification testing or production release is performed.

## Reproducibility and integrity

Canonical JSON and SHA-256 produce a deterministic review digest over the full decision record. The record is immutable after construction. Verification binds it to the exact Q12.5 bundle digest and fails if the bundle, checklist, findings, qualification status or review content changes. A digest establishes local content integrity, not signer authenticity or trusted timestamping.

## Acceptance coverage

Tests cover exact bundle binding, independent reviewer declaration, timezone-aware timestamps, required checklist completeness, not-applicable rationale, fail-closed checklist decisions, finding severity/status, resolution rationale, external-reference boundaries, deterministic serialization, immutability, tamper detection and replay against a different evidence bundle.
