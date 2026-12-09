# UEIF Q3.3 — Native Artifact Intake and Export Registry

**Status:** Complete — merged in PR #339 (`9f6d1d317a10ec15b3b3054bd9d851738d0e1370`); 10/10 CI jobs passed on the merged head before merge  
**Parent:** Q3 — Engineering Intent, Traceability and Revision Control  
**Depends on:** Q1.6 provenance and artifact verification; Q2.6 native-artifact handoff; Q3.1 domain-owned requirement intake; Q3.2 revision-bound traceability

## Objective

Give TACTO and Quenting a shared, domain-neutral registry for native engineering artifacts and explicitly converted derivatives. Preserve exact media type, content digest, size, design revision, source tool/version and conversion lineage. Export must return only bytes that the trusted host supplies and UEIF re-verifies.

## Ownership and trust boundaries

- TACTO and Quenting remain authoritative for their native design models, export semantics and source object revisions.
- The source tool identity/version and artifact bytes are asserted by a trusted domain bridge or host. UEIF does not independently authenticate a tool binary or infer which tool produced a file.
- UEIF owns immutable artifact metadata, digest verification, project/design binding, registry identity and conversion lineage.
- The host owns durable byte storage, URI resolution, access control, filesystem/network operations, retention and export destinations.
- A human reviewer or trusted host policy owns conversion approval. A conversion record marked approved is a recorded decision, not proof that the converted engineering content is physically equivalent.

## Native artifact record

`NativeArtifactRecord` wraps the existing `ArtifactRef` and binds it to:

- project ID and exact `DesignRef` revision;
- media type, role, location, SHA-256 digest and optional byte size from `ArtifactRef`;
- source tool and source tool version;
- declared native format name and format version;
- recorded timestamp, schema version and origin kind (`native` or `converted`).

The registry never parses or normalizes domain-native CAD, netlist, layout, simulation or fabrication formats. TACTO and Quenting retain their own native payload schemas.

## Intake contract

1. A trusted domain bridge or host constructs the immutable metadata record from a specific domain design revision.
2. The host supplies the artifact bytes to `intake_artifact_bytes`.
3. UEIF calculates SHA-256 and byte size and compares them with the declared `ArtifactRef`.
4. A mismatch rejects registration; no record is stored.
5. The registry rejects duplicate artifact IDs. Revisions and changed bytes require new artifact IDs/records; existing records are not overwritten.
6. A production host implements the `ArtifactRegistry` protocol using its chosen durable store. `MemoryArtifactRegistry` is a reference/test implementation only.

## Export contract

- UEIF asks the trusted host reader callback for bytes associated with the registered `ArtifactRef`; it never opens a path or fetches a URI itself.
- The returned bytes are re-hashed and size-checked before being returned to the caller.
- Unavailable or modified bytes fail export verification.
- The caller/host is responsible for writing or transmitting the verified bytes to an authorized destination.
- The host must enforce user/project authorization before invoking the reader; a registry lookup is not an access-control decision.

## Conversion boundary

A conversion is a separate immutable `ArtifactConversionRecord` linking one source artifact to one converted output and recording the conversion tool/version, operation and review state.

- Source and output must belong to the same exact design revision.
- The output record must explicitly identify itself as `converted` and reference the conversion ID.
- Review state is one of `pending`, `approved` or `rejected`.
- Approval requires a reviewer reference and review timestamp. Rejection requires rationale.
- A converted artifact cannot be exported through the registry unless its conversion record is approved.
- No conversion is launched, inferred or silently accepted by this contract. The actual conversion remains a domain/adapter/host operation with its own execution policy and provenance.

## Acceptance tests

- Native intake verifies bytes and stores metadata only after successful digest/size validation.
- Tampered or mismatched bytes are rejected without registration.
- Duplicate artifact IDs are rejected and records remain immutable.
- Artifact lookup is scoped by exact design revision.
- Export reads only through a host-supplied callback and re-verifies returned bytes.
- Tampered or unavailable export bytes are not returned as verified output.
- Converted output requires a matching conversion record; pending/rejected conversions cannot be exported.
- Approved conversion requires reviewer identity and timestamp and can be exported only after byte verification.
- Python 3.9–3.13 CI passes and public API exports are tested.

## Non-goals

- Parsing or editing native CAD/netlist/layout formats.
- Selecting, launching or installing conversion tools.
- Filesystem, URI, cloud-storage or network implementations in the core package.
- Automatic conversion or automatic review approval.
- Proving semantic/physical equivalence between source and converted files.
- Replacing Q2.6 host byte handoff or Q1.6 provenance; this milestone adds an immutable registry and explicit conversion lineage on top of those boundaries.
- Revision-impact invalidation (Q3.5), approval workflow (Q3.6), verification mapping (Q3.7) or readiness reporting (Q3.8).

## Closure gate

Q3.3 closes only when the neutral contracts, registry protocol/reference implementation, host-mediated verified intake/export, reviewed conversion boundary, focused tests, public exports, documentation, roadmap/tracker and Python 3.9–3.13 CI are merged and reviewed. Durable storage, live TACTO/Quenting native artifact runs and real conversion-tool smoke tests remain host acceptance work and must not be claimed from in-memory tests.

## Implementation status (2026-12-09)

- Merged PR #339, merge commit `9f6d1d317a10ec15b3b3054bd9d851738d0e1370`.
- All 10 CI jobs passed for head `d943f9e150b35baa39d67311dc646f87f72cd509` before merge.
- Native artifact metadata, host-mediated byte verification, immutable in-memory reference registry and conversion review gating are merged. Durable registry persistence, host authorization/storage integration, and live TACTO/Quenting native artifact acceptance remain host/runtime work and are not claimed complete by this milestone.
