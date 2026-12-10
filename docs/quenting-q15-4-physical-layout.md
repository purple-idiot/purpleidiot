# Q15.4 — Project-backed physical layout preview

Status: **Implementation on `quenting/q15-quantum-lifecycle-closure`; CI acceptance pending**

## Purpose

Q15.4 connects the Q13 `ChipSpecification` to the existing deterministic physical layout compiler and exposes its JSON/SVG outputs in Quenting Studio. The generated layout is a process-neutral structural preview linked to the exact chip-specification artifact.

## Workflow

1. Generate a `ChipSpecification` from an approved proposal using explicit `synthetic_reference` targets (Q15.3).
2. Select **Compile structural layout** from the saved chip specification.
3. Quenting reconstructs the specification, runs `validate_physical_geometry()`, and compiles the canonical layout JSON and SVG preview.
4. The layout artifact is saved as `physical_layout`, classified as `engineering_record`, and parent-linked to the exact `chip_specification` artifact.
5. Repeating the same compilation for the same specification artifact is idempotent.

## API

- `POST /api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/physical-layout`
- `GET /api/quenting/projects/{project_id}/physical-layouts`

The returned artifact includes the layout digest, canonical JSON, SVG, structural validation report, source specification digest and parent artifact ID.

## Verification boundary

The current Q13 geometry validator checks primitive integrity (for example, polygon self-intersection and zero-length path segments). A passing report is only structural geometry validation.

The report explicitly warns that the workflow has not checked:
- process design rules or a PDK layer map;
- minimum clearance, spacing or overlap;
- impedance or electrical connectivity beyond the specification's declared nets;
- electromagnetic or thermal behavior;
- junction-process compatibility or critical dimensions;
- LVS, mask readiness or fabrication sign-off.

The SVG is a review preview, not a mask or manufacturing artifact. Process mapping, independent GDSII read-back and real DRC/LVS execution remain Q15.5.
