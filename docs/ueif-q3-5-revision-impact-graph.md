# Q3.5 — Revision and Change-Impact Graph

## Purpose

Q3.5 introduces immutable revision identities and explicit dependency edges so a host can identify records that may be affected by a changed engineering input. The graph spans typed UEIF references without interpreting TACTO or Quenting domain payloads.

## Contracts

- `RevisionNodeRef` identifies a project, domain, object kind, object ID and exact revision, with an optional SHA-256 content digest.
- `RevisionImpactEdge` declares that its target may be affected when its source changes. Each edge carries a typed relationship, timestamp, rationale and finite JSON metadata.
- `RevisionImpactGraph` is an append-only in-memory reference graph. It rejects duplicate node identities/edge IDs, unregistered endpoints, cross-project links and cross-domain links.
- `impact_closure` returns deterministic breadth-first impact candidates with their exact edge path and depth. Cycles are handled without repeated nodes.

## Relationship semantics

The initial neutral vocabulary is `depends_on`, `derived_from`, `implements`, `generated_from`, `verifies`, `references` and `constrains`. Hosts/domain bridges decide which relationships are appropriate and register edges in the direction “upstream source changed → downstream target may be affected.”

## Boundaries and non-goals

- An impact candidate is not an automatic stale/invalid verdict. UEIF does not invalidate jobs or artifacts, claim a requirement is unmet, or infer engineering correctness.
- No mutable revision replacement: a new revision is a new node. Existing graph records remain intact.
- No durable database, authorization, change notification, approval or review workflow; host persistence is required in production.
- Q3.6 owns review/approval. Q3.7 owns verification mapping. This milestone only records and traverses declared dependency lineage.
- TACTO and Quenting retain ownership of native object identities, semantic interpretation and domain-specific impact confirmation.

## Acceptance evidence

Tests cover exact-revision identity/digests, transitive breadth-first impact paths, cycle handling, duplicate IDs, registered endpoint enforcement, cross-project/domain isolation, invalid relationships and schema/digest validation.
