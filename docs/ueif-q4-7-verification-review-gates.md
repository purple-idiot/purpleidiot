# UEIF Q4.7 — Verification Review Gates

## Purpose

Q4.7 composes the Q3.6 human review ledger with the Q4.6 integrity-checked evidence bundle. A review gate identifies the exact immutable design revision, evidence bundle ID and bundle digest, plus the human reviewers required to sign off.

This is a workflow contract, not an automated engineering acceptance decision. UEIF records declared human decisions; the host authenticates reviewers, authorizes decisions and provides durable storage.

## Contract

The opt-in `idiot.eda` API exposes:

- `VerificationReviewGate`: immutable review requirements bound to an exact `EvidenceBundleManifest` and its target revision.
- `VerificationReviewException`: a reasoned, revision- and bundle-bound request to make an exception visible to reviewers. Creating an exception never waives a check.
- `evaluate_verification_review_gate`: resolves the existing `ReviewDecisionLedger` against the gate, required reviewers, exceptions and an explicit timezone-aware evaluation instant.
- `VerificationReviewGateReport`: deterministic status and audit digest summary.

## Decision binding

A reviewer records decisions through the existing Q3.6 `ReviewDecisionRecord` and `ReviewDecisionLedger`:

- General gate sign-off uses `review_scope="verification_gate"`.
- Exception sign-off uses `review_scope="verification_gate_exception"` and includes the exception ID.
- Both require metadata keys `verification_review_gate_id` and `evidence_bundle_digest`; exception decisions also include `exception_id`.
- Every required reviewer must explicitly approve the gate and each listed exception.
- Rejection, change requests, expiry and revocation do not count as approval.
- Duplicate decisions for the same reviewer and scope are rejected as ambiguous; hosts should create a new gate for a new review round or changed evidence bundle.

The evaluator ignores decisions for another revision, gate or evidence-bundle digest. An exception requires non-empty rationale and remains pending until separately approved by every required reviewer. It cannot silently convert a failed or missing verification into a pass.

## Audit and integrity

The report includes sorted decision and review-event digests, reviewer statuses, exception rationale and exception digests. The report digest is deterministic for the supplied ledger snapshot and evaluation instant. The existing Q3.6 append-only decision/event contract remains the source of review history; Q4.7 does not introduce a second review ledger.

A changed design revision or evidence bundle digest requires a new gate and fresh human decisions. Revoked or expired approvals are not treated as current approval.

## Host boundary and non-claims

The host must authenticate reviewer identities, authorize review actions, retain the ledger durably and append-only, enforce access control and preserve the exact evidence bytes and manifest. UEIF does not authenticate actors, grant permissions, persist records, execute EDA tools, infer reviewer intent or decide engineering acceptability.

A gate status of `approved` means the configured human reviewers recorded the required approvals for the exact bundle and revision. It is not foundry approval, fabrication authorization, product certification or a substitute for domain-owner engineering sign-off outside the declared review scope.

## Example

```python
from idiot.eda import (
    ReviewDecisionLedger,
    VerificationReviewGate,
    VerificationReviewException,
    evaluate_verification_review_gate,
)

gate = VerificationReviewGate.from_bundle(
    gate_id="review-board-rev-17",
    bundle=evidence_bundle,
    required_reviewer_refs=("user:design-owner", "user:verification-owner"),
    created_at="2026-12-09T11:00:00+05:30",
)

# Record decisions in the existing Q3.6 ledger. Each ReviewDecisionRecord
# must bind metadata to this gate ID and gate.evidence_bundle_digest.
ledger = ReviewDecisionLedger()

report = evaluate_verification_review_gate(
    gate=gate,
    ledger=ledger,
    as_of="2026-12-09T12:00:00+05:30",
    exceptions=(),
)
```

The example shows contract composition only; the host remains responsible for the actual human review interaction and durable audit trail.
