# Quenting Q10.2 — Process Traveler Revisions and Operator Evidence

## Purpose

Q10.2 adds a provider-neutral process-traveler ledger that records which version of a manufacturing route was used, what happened at each step, who recorded the execution, and which evidence, approvals, deviations or rework records support it. It complements Q10.1 genealogy without coupling Quenting to an MES or equipment vendor.

## Public API

- `ProcessStepDefinition`: ordered route step with stable ID, name, required evidence types, and explicit operator/approval requirements.
- `ProcessRouteRevision`: immutable-by-interface route revision with effective timestamp, author, source reference, evidence classification and metadata.
- `OperatorEvidence`: append-only evidence reference with type, source, capture actor/time, explicit evidence classification, optional SHA-256 content digest and metadata.
- `ProcessStepExecution`: append-only execution record bound to one exact route ID/revision/step and manufacturing entity; records status, operator, start/completion times, evidence IDs, approval, deviation and rework references.
- `ProcessTravelerLedger`: append-only registration, revision/execution/evidence queries, validation and canonical JSON export/restore with SHA-256 integrity verification.
- `ProcessTravelerReport`: validation status, route revision/evidence/execution counts and issues.

## Integrity and workflow rules

- Route revisions start at 1 and are appended sequentially. Existing revisions cannot be replaced. Executions always identify the exact revision and step used.
- Step IDs and sequence numbers are unique; sequence numbers are contiguous from 1.
- Evidence IDs and execution IDs are append-only and unique.
- Completed and rework executions must satisfy the step's required evidence types and completion timestamp. Approval references are required only when the step declares approval and the execution is completed or rework.
- Operator references are required when declared by the step. Evidence IDs must already exist.
- Deviation and skipped statuses require an explicit deviation reference.
- Rework must point to a prior failed, deviation or skipped execution for the same entity, route revision and step.
- Timestamps must include a timezone and completion cannot precede start. Evidence classification is explicit and is never inferred.
- Export uses deterministic canonical JSON. Restore verifies the digest, schema, revision ordering and all referenced records.

## Boundaries

This is an in-memory, provider-neutral evidence ledger and data contract. It does not execute process steps, dispatch equipment, authenticate operators, implement an approval workflow, persist to a database, synchronize with MES/foundry systems, verify external evidence bytes, or authorize production. A source reference or actor ID is caller-declared; it is not authenticated. A SHA-256 digest detects content changes relative to a supplied digest but does not prove source authenticity or truth.

## Validation

Focused tests are in `tests/test_quenting_q10_2_process_traveler.py`. They cover route revision immutability, required operator/approval/evidence gates, exact route-step references, deviation and rework linkage, timestamps, duplicate IDs, evidence classification, canonical round trips and tamper detection.
