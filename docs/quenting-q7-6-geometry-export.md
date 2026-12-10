# Q7.6 — Validated Geometry and GDSII/OASIS Export Boundary

Status: Verified as a software geometry/export boundary; a built-in GDSII writer is present.  
Scope: validate the existing parametric geometry against an explicitly supplied PDK layer map and emit the current supported geometry subset as GDSII. OASIS remains unsupported by the built-in writer.

## Public API

- `GeometryLayerBinding(geometry_kind, layer_name, purpose)`: caller-declared mapping for existing `qubit` and `coupler` geometry.
- `validate_layout_geometry(design_id, design_revision, layout, pdk_manifest, layer_bindings, design_rule_deck=None)`: validates PDK schema/layer identity, exact layout/PDK units, complete mappings for present geometry kinds, layer purposes, generic layout bounds/spacing and coupler width bounds.
- `GeometryValidationReport`: deterministic geometry records, PDK/layout digests, errors and explicit scope warnings.
- `GeometryExportRequest(export_id, output_format, validation_report)`: immutable GDSII/OASIS export intent; construction requires a passing validation report.
- `GeometryExportCapabilities`, `GeometryExportArtifact`, `GeometryExportResult`: provider-neutral adapter identity, supported formats and provider-reported artifact contract.
- `GeometryExportRunner.run(request, adapter)`: invokes only the explicitly supplied adapter and validates exact request/tool identity and status.

## Validation behavior

- Current geometry is limited to circular qubit footprints and straight coupler centerlines from `QuantumChipLayout`.
- Every geometry kind present in the layout must have exactly one caller-declared PDK layer mapping. Layer names and purposes must match the imported PDK manifest exactly.
- Layout units are micrometres; a PDK with another unit is rejected. No unit conversion is inferred.
- Existing generic layout bounds/spacing checks are retained. Coupler width must remain within the chip outline.
- An optional Q7.4 design-rule deck must validate against the exact PDK manifest digest. Its numeric rules are provenance metadata only and are not evaluated against geometry.
- Canonical layout serialization and SHA-256 digest are deterministic across insertion order.
- Export requires a passing validation report and one explicit adapter supporting the requested format. No adapter is auto-discovered or selected.

## Explicit limitations

The built-in `GDSIIGeometryWriterAdapter` emits actual GDSII stream records for polygonal approximations of circular qubit footprints and PATH records for straight couplers, using the exact validated PDK layer/datatype mapping. It supports only this limited geometry subset; arbitrary polygons, resonators, capacitor fingers, junction structures, vias, routing synthesis and OASIS are not implemented here. The writer does not execute numeric rule-deck evaluation, DRC/LVS, artifact parsing/round-trip validation, foundry authentication, manufacturing readiness or sign-off. A real PDK-backed fixture and independent engineering/foundry review remain external requirements.

## Tests

`tests/test_quenting_q7_6_geometry_export.py` covers explicit layer mapping, missing/duplicate mappings, unknown layers, purpose mismatch, unit mismatch, coupler bounds, exact design-rule/PDK binding, deterministic geometry digest, export gating, supported-format checks, adapter identity mismatch, adapter exceptions and malformed results.

