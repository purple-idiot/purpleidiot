# UEIF Q4.6 — Integrity-Checked Evidence Bundles

## Purpose

Q4.6 defines a deterministic, revision-bound manifest for the evidence produced by a verification workflow. It brings the normalized result set, exact revision identity, plan/workflow digests, artifact references, byte-verification outcomes, tool versions and provenance digests under one content-derived bundle digest.

This is a software evidence contract. It does not certify a design, judge engineering acceptability, execute tools, or prove that a host's reported tool identity is truthful.

## Contract

The opt-in `idiot.eda` API exposes:

- `EvidenceToolVersion`: provider, adapter/version and tool/version identity reported by the trusted host.
- `EvidenceBundleManifest`: immutable manifest tied to a `VerificationResultSet` and therefore its exact execution and target revision.
- `verify_evidence_artifact`: verifies caller-supplied bytes against an `ArtifactRef` SHA-256 digest and optional byte count.
- `build_evidence_bundle`: creates a manifest only when every listed artifact has exactly one successful verification.

The manifest records:

- bundle schema version, ID and timezone-aware creation timestamp;
- project ID, immutable target revision and revision digest;
- verification plan and workflow digests;
- execution ID/digest and normalized result-set ID/digest;
- artifact IDs, roles, media types, opaque host locations, SHA-256 digests and sizes;
- matching artifact verification records;
- provider, adapter and tool versions;
- optional unique provenance-record digests.

Artifacts are sorted by artifact ID, tool versions by provider/adapter/tool identity, and provenance digests lexically before canonical hashing. Input ordering therefore does not change the bundle digest.

## Integrity rules

- Artifact IDs and verification IDs must be unique.
- Every artifact must have exactly one verification record.
- Each verification must name the artifact's expected digest and size.
- A bundle accepts only `verified` artifact outcomes; unavailable or mismatched bytes cannot be represented as a complete integrity-checked bundle.
- Tool-version identities and provenance digests must be unique.
- Plan, workflow and provenance digests must be lowercase SHA-256 values.
- The result set supplies the execution and immutable target revision binding; no second, potentially conflicting revision is accepted.

## Host boundary

The host supplies bytes to `verify_evidence_artifact` and is responsible for storing them, packaging/transferring archives, resolving opaque locations, retaining the manifest, authenticating tool identity, access control, authorization and audit retention. UEIF does not open paths, dereference URIs, fetch remote content, install providers, execute tools or persist bundles. The reference API does not claim durable storage.

A host should retain the manifest alongside the referenced immutable bytes and re-run byte verification after transfer or restore. A matching digest establishes byte integrity against the declared reference; it does not establish source authenticity, tool correctness or physical design validity.

## Example

```python
from idiot.eda import (
    EvidenceToolVersion,
    build_evidence_bundle,
    verify_evidence_artifact,
)

# result_set is the exact VerificationResultSet produced for this execution.
# artifact_refs and artifact_bytes are supplied by the trusted host.
verifications = tuple(
    verify_evidence_artifact(ref, artifact_bytes[ref.artifact_id])
    for ref in artifact_refs
)
bundle = build_evidence_bundle(
    bundle_id="run-2026-12-09-001",
    result_set=result_set,
    plan_digest=plan.digest(),
    workflow_digest=workflow.digest(),
    artifacts=artifact_refs,
    verifications=verifications,
    tool_versions=(
        EvidenceToolVersion(
            provider_id="kicad-provider",
            adapter_id="kicad-ipc",
            adapter_version="1.2.0",
            tool_name="KiCad",
            tool_version="9.0",
        ),
    ),
    created_at="2026-12-09T10:15:00+05:30",
    provenance_digests=(provenance_record.digest(),),
)
manifest = bundle.as_dict()
bundle_digest = bundle.digest()
```

The example describes the host's integration responsibility; it does not imply that UEIF has run KiCad or validated a live tool installation.

## Acceptance boundary

Q4.6 software acceptance covers immutable manifest validation, exact execution/revision binding, artifact coverage, digest/size verification, deterministic serialization and digest stability. Host persistence, archive transport, signature/authenticity, live-tool qualification and engineering sign-off remain separate concerns.
