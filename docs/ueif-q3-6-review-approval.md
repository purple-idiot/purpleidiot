# Q3.6 — Review and Approval Workflow

## Purpose

Q3.6 records human review decisions against exact immutable project/domain revisions. It preserves reviewer identity references, decision, rationale, timestamps, optional expiry and subsequent terminal events.

## Contracts

- `ReviewDecisionRecord` binds an approval, rejection or change request to one exact `RevisionNodeRef`. It records the reviewer reference, decision time, rationale, review scope, optional expiry and finite JSON metadata.
- `ReviewDecisionEvent` records a later revocation or expiry as a separate immutable event with actor reference, timestamp and rationale.
- `ReviewDecisionLedger` is an append-only in-memory reference implementation. It prevents duplicate decision/event IDs and more than one terminal event per decision.
- `status_at` resolves the declared state at an explicit timezone-aware instant, including not-yet-effective and expired decisions.

## Trust and authorization boundaries

Reviewer and actor references are identifiers asserted by the host, not authenticated identities. The host must authenticate the human, authorize the requested review action, preserve identity mappings and provide durable storage. UEIF does not grant permissions, approve its own changes, or infer a person's authority from a reference string.

## Boundaries and non-goals

- Decisions are immutable. Re-review creates a new decision record; revocation and expiry are separate events.
- Expiry is evaluated at an explicit query instant. An expiry event can be appended for audit; the decision is not mutated.
- A terminal event cannot be appended more than once. The host must enforce any richer appeal or re-review policy through new decisions.
- No UI, notification delivery, quorum, delegation, electronic signature, identity provider or durable database is included.
- Q3.7 owns verification mapping and Q3.8 readiness reporting. This milestone only records review decisions and their lifecycle.

## Acceptance evidence

Tests cover immutable digest-bound decisions, exact revision scope, rationale requirements, timezone-aware timestamp and expiry validation, append-only unique records, status resolution, revocation, expiry, and terminal-event constraints.
