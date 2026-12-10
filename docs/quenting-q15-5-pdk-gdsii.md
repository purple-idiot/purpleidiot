# Q15.5 — PDK manifest, GDSII export and read-back

Status: **Implementation on `quenting/q15-quantum-lifecycle-closure`; CI acceptance pending**

## Purpose

Connect the Q13 PDK manifest, layer-binding, GDSII writer and in-process validation modules to the project-backed Studio workflow.

## PDK input

The user can import a PDK manifest in Quenting's declared JSON schema. Quenting validates the manifest structure, units and layer metadata, and stores it as an immutable project artifact. The manifest's `source_provenance` is caller-declared; the tool cannot authenticate a foundry or confirm that the manifest is an official process kit.

For demonstration only, the user may explicitly create the built-in `quenting-synthetic-transmon-reference` two-layer map:
- `metal` → layer 1 / datatype 0
- `junction` → layer 2 / datatype 0

This map is synthetic, not a foundry PDK, and is marked `not_for_fabrication`.

## GDSII export

The user explicitly supplies a PDK manifest artifact and geometry-role bindings. The writer rejects missing/duplicate roles, unknown layer names, purpose mismatches, non-µm units and source layout digest mismatches. It creates a GDSII stream and runs the existing in-process structural read-back validator.

The export is stored as an immutable `gdsii_export` artifact with the GDSII bytes (base64), byte digest, source layout digest, PDK manifest digest, explicit bindings and read-back report. It is parent-linked to the physical layout. Repeating the same export is idempotent; distinct PDK or content digests remain distinct artifacts.

## Optional KLayout read-back

The Studio exposes an optional host KLayout read-back. It runs only if a KLayout executable is available on the Studio host. The response distinguishes `passed`, `not_available` and `failed`. Executed passed/failed reports are persisted as parent-linked `klayout_readback` artifacts; `not_available` means no KLayout execution occurred. It is a read-back check, not DRC or LVS.

## Verification boundary

No trusted foundry DRC deck or LVS deck is included or inferred. No minimum spacing, process-specific DRC/LVS, electrical connectivity extraction, EM, thermal, mask readiness or fabrication sign-off is claimed. The synthetic layer map is never a substitute for a real process PDK.

The next gate must require a real, authorized process kit and trusted rule decks before process-specific verification can be accepted.
