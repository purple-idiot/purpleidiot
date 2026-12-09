# UEIF Q5.7 — Backup and Evidence Retention

**Status:** Implementation committed; exact-head CI and review pending  
**Branch:** `ueif/q5-7-backup-retention`  
**Baseline:** Q5.6 idempotency and interrupted-job recovery  
**Scope:** immutable workspace backup manifests, supplied-byte restore verification and host-evaluated evidence retention.

## Objective

Make workspace snapshots verifiable before a host restores them, and provide conservative evidence-retention decisions without introducing implicit storage, restore writes or deletion.

## Deliverables

1. **Backup manifest:** immutable workspace/backup identity, timezone-aware creation time and unique artifact inventory. Every artifact records an opaque host storage reference, role, media type, byte size and SHA-256 digest. The manifest has a deterministic content digest.
2. **Restore verification:** compare a host-resolved mapping of artifact IDs to raw bytes against the manifest. Detect missing, unexpected, wrong-sized and digest-mismatched payloads. Verification is fail-closed and does not unpack archives, resolve paths or write restored data.
3. **Evidence retention policy:** explicit bounded age, per-workspace keep-last count and protected artifact roles. Evaluation accepts a host-supplied current time and explicit legal-hold backup IDs.
4. **Retention decisions:** return artifact-level `retain` or `eligible_for_deletion` decisions with stable reasons and policy digest. Legal holds, protected roles and the newest configured backups take precedence.
5. **Tests and documentation:** cover deterministic manifest identity, exact byte verification, tampering, missing/extra artifacts, size mismatch, retention boundaries, per-workspace ordering and legal holds.

## Safety boundaries

- UEIF does not create archives, read directories, resolve storage references, copy files, restore files, schedule backups or delete evidence.
- Storage references are opaque identifiers, not filesystem paths or URLs to be fetched by UEIF.
- The trusted host must authenticate/authorize storage access, atomically persist manifests with snapshot metadata, encrypt backups where required, and independently verify the destination before exposing a restored workspace.
- A successful byte check proves only that supplied bytes match the manifest's declared digest and size. It does not prove the backup is semantically usable, complete relative to an application, malware-free or recoverable by a particular tool.
- Retention evaluation is advisory. `eligible_for_deletion` is not a deletion authorization. Hosts must enforce legal holds, regulatory obligations, audit requirements, approvals and durable deletion records before removing anything.
- Evidence and manifest roles are protected by default. Policy changes are explicit, digest-bound and host-controlled.
- No network, filesystem access, archive extraction, background worker, automatic deletion or mandatory dependency is introduced.

## Acceptance criteria

- Strictly validated immutable backup/artifact records and deterministic manifest/policy digests.
- Exact artifact inventory, size and SHA-256 verification; missing, unexpected or tampered bytes never produce a verified report.
- Retention age and keep-last rules are deterministic for an explicit timezone-aware `now`, scoped per workspace.
- Legal holds and protected roles always override expiry.
- No deletion or restore side effects occur inside UEIF.
- Focused tests and Python 3.9–3.13 plus existing MPS optional-extra CI pass.
- Roadmap and interactive tracker describe the same status and scope.

## Implementation sequence

1. Add dependency-light backup manifest, restore-verification and retention-policy contracts.
2. Export the contracts from `idiot.eda`.
3. Add focused regression tests and this acceptance document.
4. Update the master roadmap and interactive tracker.
5. Require exact-head CI and review before acceptance.
