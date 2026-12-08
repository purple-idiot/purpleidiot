# UEIF Q2.6.2 — Quenting Geometry Export Handoff

**Status:** Bridge helper implemented in branch `ueif/q2-6-2-quenting-geometry-handoff`; CI verification pending.

## Existing Quenting boundary

Quenting already defines:
- a technology-aware geometry validation report bound to design ID/revision and PDK identity;
- a `GeometryExportRequest` that requires a passing validation report;
- a caller-supplied GDSII/OASIS export adapter contract;
- a `GeometryExportRunner` that checks declared adapter identity and exact request digest.

No GDSII/OASIS writer is bundled. The export runner does not authenticate the tool or independently verify the bytes at the adapter's reported location. It also does not perform foundry DRC/LVS or manufacturing qualification.

## New UEIF bridge

`idiot.quenting.ueif.attach_quenting_geometry_export(...)` connects a successful Quenting export report to the trusted UEIF native-artifact handoff.

The helper:
1. Requires the typed Quenting `GeometryExportRequest` and `GeometryExportReport`.
2. Requires an accepted, exported report whose request digest exactly matches the submitted export request.
3. Loads the target UEIF project and checks its domain, design ID and design revision against the export's geometry validation report.
4. Requires the declared GDSII/OASIS media type.
5. Calls a trusted host-provided `artifact_reader` to obtain bytes from the export adapter's own output store. No client path or URL is accepted.
6. Independently verifies SHA-256 of those bytes against the Quenting export artifact reference.
7. Attaches the verified bytes through `EDAStudioWorkspace.attach_native_artifact`, using a controlled `.gds` or `.oas` suffix and a deterministic artifact ID unless the host supplies one.

The helper does not parse or certify GDSII/OASIS. The original Quenting export report remains the authoritative source for its PDK and geometry-validation context; retain it in Quenting's own evidence store and link it by export request digest and artifact SHA-256.

## Host integration outline

A trusted Quenting host:
- creates/loads the immutable Quenting design revision and its UEIF project;
- runs Quenting's own PDK-bound geometry validation;
- selects a configured, caller-supplied geometry writer and runs `GeometryExportRunner`;
- supplies an `artifact_reader` that reads the artifact from the writer's trusted output store;
- calls `attach_quenting_geometry_export` with the exact request and report;
- selects the resulting UEIF artifact ID for a compatible configured provider operation.

The UEIF handoff is content-addressed and verified. Provider selection, PDK files, design-rule decks, credentials and executable paths remain host-controlled.

## Acceptance boundary

Unit tests use synthetic bytes and a fake geometry writer to test request/report matching, design identity, digest verification and the trusted-reader boundary. These tests are not real GDSII/OASIS exports and do not prove the writer can produce a valid mask layout.

Q2.6.3 still requires actual writer/tool versions, real technology files and reproducible live-tool smoke evidence. DRC/LVS, independent review, foundry sign-off and fabrication authorization remain separate gates.
