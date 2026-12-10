# Q15.7 — Reproducible pre-foundry engineering handoff

Status: **Implementation on draft PR #387; CI acceptance pending**

## Purpose

Build a deterministic engineering handoff archive from the exact saved GDSII export and its parent-linked approved requirements, chip specification and physical layout, plus the selected project PDK manifest. Include any available downstream reports without inventing missing evidence.

## Included archive contents

- Original engineering case and approved proposal/requirements.
- Versioned chip specification.
- Canonical physical layout JSON and SVG preview.
- Selected PDK manifest and its digest.
- Exact GDSII bytes and in-process structural read-back report.
- Optional KLayout read-back, host DRC execution/report, ideal-transmon spectrum and EJ/EC fit records when they exist.
- Machine-readable `manifest.json`, per-file SHA-256 values, source artifact IDs/content digests and explicit blockers.

The ZIP uses stable entry ordering, fixed timestamps and uncompressed entries so identical source records produce identical archive bytes. Repeated generation is idempotent. The package artifact is parent-linked to the source GDSII export.

## Release gate

The existing `PhysicalDesignReleaseGate` is reused with the full Q7 core evidence requirements. Available PDK schema, structural geometry and GDSII structural evidence can be represented with their precise scopes. A DRC execution record is not treated as a passed DRC result until its report has been interpreted; LVS, independent review and foundry sign-off remain missing unless separately supplied and verified through their own workflows.

A blocked release assessment is expected for the current synthetic reference workflow. The ZIP is a pre-foundry engineering handoff, not a passed release, foundry acceptance or fabrication authorization.

## Storage limit

The project result store caps JSON artifact data at 2 MiB. The current implementation rejects ZIP archives larger than 1.3 MB so the base64 payload and metadata remain within that limit. Larger real chip layouts require external artifact/object storage before this workflow can scale to production-sized GDSII.

## Verification

Focused Studio tests cover package contents, hashes, deterministic/idempotent regeneration, lineage and blocked missing-evidence reporting. CI acceptance is pending on the draft Q15 PR.
