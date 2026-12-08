# UEIF Q1.6 — Provenance and Artifact Integrity

Status: Implementation in progress.
Prerequisites: Q1.1–Q1.5 merged.
Package: `src/idiot/eda/`

## Scope

Q1.6 binds project, request, provider result, job and artifact references into a deterministic provenance record. It also provides digest/size verification for bytes supplied by the host and an explicit unavailable status when an external artifact cannot be read.

The module does not read file paths or URIs, access the network, store artifact bytes, or provide a durable database. Hosts own artifact access and provenance persistence.

## Artifact verification

`verify_artifact_bytes(artifact, content)` accepts bytes-like content supplied by a host and checks:

- SHA-256 against the declared artifact digest;
- byte length when the artifact declares a size.

Results are explicit: `verified`, `digest_mismatch`, `size_mismatch`, or `unavailable`. A `verified` status must have matching digest and size. A mismatch remains recorded as a mismatch; it is never promoted to verified.

`mark_artifact_unavailable` records the declared digest/size without claiming that the bytes were read or checked. External URIs are never fetched by UEIF.

## Provenance chain

`build_provenance_record` verifies that:

1. The request project ID and design reference match the project manifest.
2. The result and job bind to the exact request digest.
3. The job request ID and adapter identity match the request/result.
4. The job is terminal and its state matches the provider result status.
5. Every supplied verification refers to an input/output artifact in this chain.
6. Every input/output artifact receives exactly one integrity outcome; missing checks become `unavailable`.

The immutable record includes project, request, result and job identities; adapter/tool identity and versions; submitted/completed timestamps; input/output artifact references; verification outcomes; and metadata. A canonical digest supports reproducible record comparison.

## Persistence boundary

`ProvenanceStore` is a host-provided create/get protocol. `MemoryProvenanceStore` is an ephemeral reference implementation for tests and demos, not durable evidence storage. A host must choose and configure its own durable storage, retention, access controls and backup policy.

## Trust semantics

- A matching SHA-256 verifies the bytes supplied to the function against the declared digest; it does not prove the artifact is correct or safe.
- An unavailable artifact remains unverified.
- A provider result remains a provider assertion.
- Provenance is an auditable chain of declared identities and evidence references, not a certification or foundry sign-off.

## Q1.6 acceptance criteria

1. Digest and optional size verification distinguish success, mismatch and unavailable bytes.
2. Verification statuses cannot make contradictory integrity claims.
3. Provenance binds manifest, request, result and terminal job identity.
4. All input/output artifact references receive one verification outcome.
5. Foreign artifact references and mismatched request/result/job identities are rejected.
6. Persistence remains host-provided; the bundled memory store is explicitly ephemeral.
7. Python 3.9–3.13 and Quenting Q7 regression tests pass.
