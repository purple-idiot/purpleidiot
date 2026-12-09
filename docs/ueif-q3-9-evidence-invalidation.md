# Q3.9 — Evidence Invalidation and Revalidation Propagation

## Purpose

Q3.9 connects immutable revision changes to the evidence that may depend on them. It makes potential staleness explicit and records human/host dispositions without silently rewriting or deleting prior evidence.

## Contracts

- `EvidenceDependencyRef` binds an evidence kind, stable evidence ID, exact evidence SHA-256 digest and exact `RevisionNodeRef`.
- `assess_evidence_invalidation` takes an old immutable revision, its replacement revision, the declared `RevisionImpactGraph`, and a host-supplied dependency snapshot.
- The assessment includes evidence attached directly to the changed revision and evidence attached to reachable downstream impact candidates.
- Each candidate carries its exact dependency record and the IDs and digests of the graph edges that establish the declared path.
- `EvidenceInvalidationDecision` records an append-only disposition: `confirmed_stale`, `not_affected`, or `revalidated`.
- A confirmed-stale record may transition to revalidated only with a new evidence digest. A terminal not-affected or revalidated disposition cannot be contradicted by another disposition for the same evidence digest and change.

## Safety and ownership

- A candidate is `potentially_stale`, not automatically stale. Graph edges express declared dependencies, not proof of technical effect.
- TACTO and Quenting own engineering impact interpretation, whether a check must be repeated, and domain acceptance.
- Hosts authenticate actors, authorize dispositions, retain evidence bytes, validate their digests and persist dependency/decision records durably.
- Old evidence and decisions are never overwritten. Revalidation references a new evidence digest.
- Project/domain crossing and mismatched immutable revision digests are rejected.
- The assessment does not execute tools, alter artifacts, revoke approvals, or declare a design ready.
- Q2.6.5 real-tool acceptance remains independent and open.

## Acceptance tests

Tests cover direct and transitive impact candidates, unrelated evidence exclusion, project/domain isolation, exact revision digest binding, changed-revision identity, digest-bound revalidation and append-only disposition transitions.
