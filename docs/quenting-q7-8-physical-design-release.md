# Q7.8 — Integrated Physical-Design and Manufacturability Release Gate

Status: Verified as a deterministic software evidence-completeness gate. It does not run the underlying engineering tools.

## Scope

Q7.8 consolidates the Q7 logical netlist, placement, PDK manifest, design-rule metadata, geometry, DRC/LVS, export, multiphysics, packaging, regression and package-audit evidence into a deterministic release manifest. The gate checks evidence completeness, design/revision identity and exact PDK identity, revision and digest binding. It does not run the underlying engineering tools.

This is the final numbered Q7 checkpoint. No Q7.9 is planned.

## Public API

- `PhysicalDesignReleaseRequest`: release/design/revision identity, PDK identity and digest, and explicit required evidence categories. The required set must include the complete Q7 core gate.
- `PhysicalDesignEvidence`: one evidence assertion with kind, status, design/revision, exact PDK ID/revision/digest, source, artifact reference, SHA-256 and provenance. Independent-review and foundry-signoff records must declare independence.
- `PhysicalDesignReleaseGate.evaluate(request, evidence)`: rejects duplicate evidence IDs and design/revision/PDK digest mismatches; blocks on missing or failed required evidence.
- `PhysicalDesignEvidenceBundle`: deterministic, canonical manifest of the request, sorted evidence records and evaluation report, with SHA-256 digest.

## Required Q7 core evidence

1. Technology-neutral logical netlist
2. Logical-to-physical placement
3. PDK manifest
4. Design-rule deck metadata
5. Validated parametric geometry
6. DRC report
7. LVS report
8. GDSII/OASIS export record
9. Packaging analysis and package-profile record
10. Regression evidence
11. Wheel/source package audit
12. Independent engineering review
13. Foundry sign-off record

Electromagnetic, optical and thermal evidence can be added to the explicit required set for a selected design/technology flow. No analysis domain is silently assumed applicable.

## Acceptance behavior

- All evidence is bound to the exact design ID, design revision and PDK manifest digest.
- Every record requires a source, artifact name/location, SHA-256 and non-empty finite JSON provenance.
- Required categories need at least one passed record; missing categories and any failed evidence block the gate.
- Duplicate evidence IDs and identity mismatches reject the bundle.
- The evidence manifest sorts records deterministically and hashes canonical JSON.
- Independent review and foundry sign-off require an explicit caller declaration of independence.

## Important trust boundary

The `independent` field, source identity, PDK provenance, foundry authority, artifact locations and artifact hashes are caller declarations. This module does not authenticate people or organizations, fetch artifact bytes, verify signatures, rerun tools, create a real foundry PDK fixture, execute DRC/LVS, or authorize fabrication.

A passing report means only that the declared evidence checklist is complete and internally identity-consistent. It is not independent physical validation, foundry acceptance, product certification or manufacturing authorization. Production use still requires a real technology-specific PDK/package fixture and independently verified engineering/foundry sign-off.

## Tests

`tests/test_quenting_q7_8_physical_design_release.py` covers required core evidence, missing/failed evidence, design and PDK mismatch, duplicate IDs, explicit independence declarations, optional domain evidence, digest/provenance validation, deterministic bundle ordering and trust-boundary warnings.

## Exit criteria

- Public API, tests, documentation and wheel/sdist package audit are integrated.
- Full Python 3.9–3.13 CI, MPS optional-extra jobs and package audit pass.
- Post-merge main CI and tracker deployment succeed.
- Real PDK/package fixture and independent engineering/foundry review are tracked as external qualification dependencies, not fabricated as software test results.
