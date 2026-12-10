# Q13 — Autonomous Quantum Chip Design and Pre-Foundry Engineering

Status: **Active — Q13.1–Q13.5 software components merged and CI-verified; Q13.6–Q13.7 and physical host/PDK/solver validation remain open**  
Branch: `quenting/q13-pre-foundry-chip-design`  
Reference design: provider-neutral two-qubit superconducting transmon prototype  
Hardware ownership: not required for design and pre-foundry software validation  
Foundry/PDK: deliberately unselected; no foundry-ready claim is permitted until a real process kit is selected and independently validated.

## Objective

Turn Quenting from a collection of quantum simulation, geometry, EDA and evidence contracts into an integrated engineering workflow that can take an explicit two-qubit transmon specification and produce a reproducible, inspectable pre-foundry design package.

The work must produce real engineering artifacts and invoke real tools where available. A passing schema, synthetic fixture, adapter declaration or evidence checklist is not a substitute for tool execution or physical validation.

## Platform and process selection

The research-backed platform comparison and recommended pilot sequence are maintained in [Q13 Platform and Process Selection Report](quenting-q13-platform-selection.md). No QPU provider or foundry is locked. IBM Open Plan is the zero-cost first QPU smoke test; IQM Garnet via AWS Braket is the recommended paid hardware pilot; QPDK is the optional open component/simulation foundation; TII QFoundry is a process-specific candidate pending external access confirmation.

## Product boundary

Q13 targets a **complete reference chip design**, not merely a circuit or circular qubit placement. The reference design is expected to describe:

- die outline, substrate/process assumptions and coordinate system;
- two transmon qubits, capacitor structures and Josephson-junction design intent;
- readout resonators, coupling structures and feedline ports;
- qubit-qubit coupling structure and explicit connectivity;
- ground/reference plane, clearances, keep-outs, bond pads and alignment features where required by the chosen process;
- logical-to-physical and physical-to-layer mappings;
- parameterized materials, stack, layer thicknesses and process assumptions;
- design constraints, model assumptions, provenance and uncertainty.

The geometry and physical abstractions must be extensible and must not pretend that one generic layer map or geometry is valid for every foundry.

## Workstreams and exit criteria

### Q13.1 — Chip specification and design architecture

- Define a versioned, immutable chip specification for the two-qubit transmon reference.
- Separate logical netlist, physical component model, geometry, process stack, simulation configuration and fabrication intent.
- Require units, explicit coordinate frames, parameter provenance and evidence classification.
- Provide deterministic serialization, validation, design revision identity and round-trip tests.

Exit: a complete reference specification can be created, validated, serialized and reopened without losing design intent or provenance.

### Q13.2 — Physical component library and layout generation

- Extend geometry beyond circular qubit markers and straight coupler centerlines.
- Model capacitor pads/fingers, junction intent, resonators, feedlines, coupling structures, ground clearances, ports, pads, keep-outs and die features.
- Add polygon/path/region primitives, boolean/offset operations where justified, routing constraints and connectivity references.
- Generate a deterministic physical layout and human-inspectable preview.
- Preserve an explicit process-independent geometry model and a separate technology mapping.

Exit: the two-qubit reference produces a complete physical layout model with every required component and connectivity reference represented. No generic geometry is labelled fabrication-ready.

### Q13.3 — Native mask-data export

- Produce real GDSII output from the approved geometry and explicit layer/datatype mapping.
- Add OASIS only through a verified writer; unsupported formats fail closed.
- Reopen exported files with an independent parser/tool and compare expected cells, layers, shapes, units and bounds.
- Bind output bytes, tool versions, source design revision, PDK digest and export settings into the evidence record.

Exit: a generated native artifact is parsed independently and passes structural round-trip checks. This is not foundry acceptance.

### Q13.4 — Process technology and design-rule execution

- Define a strict technology/process-stack input with layer definitions, materials, thicknesses, critical dimensions, junction process intent and rule-deck provenance.
- Support a real, explicitly selected PDK or a clearly labelled open research process kit.
- Execute the selected rule deck against the generated layout using a real DRC engine (for example, KLayout when a compatible deck is supplied).
- Add connectivity/LVS checks appropriate to the selected process and design representation.
- Keep generic geometric sanity checks distinct from foundry-specific DRC/LVS.

Exit: a real process kit and executable rule deck run against the exact exported layout; reports and logs are retained and independently reviewable. If no compatible PDK/deck is available, this gate remains blocked.

### Q13.5 — Device physics and electromagnetic analysis

- Establish a parameterized transmon Hamiltonian model with explicit units and uncertainty.
- Connect layout-derived geometry and process/material data to an explicitly configured electromagnetic solver.
- Support mesh/boundary-condition convergence evidence, extracted capacitances/couplings, resonator modes and parasitic/crosstalk analysis as appropriate.
- Integrate circuit-level solvers and EM solvers as distinct stages; do not infer EM results from ideal circuit simulation.
- Record solver version, model settings, inputs, convergence and output artifacts.

Exit: the reference design completes a reproducible solver run using real configured tools and reports convergence/limitations. Synthetic solver fixtures remain test-only.

### Q13.6 — Design optimization and engineering closure

- Provide constraint-driven iteration for frequency targets, coupling, readout separation, geometry constraints and process tolerances.
- Track design revisions and compare candidate results without overwriting prior evidence.
- Run parameter sweeps and sensitivity analysis; expose trade-offs rather than silently optimizing one metric.
- Require explicit acceptance thresholds and retain failed runs.

Exit: a design candidate is selected through traceable measured/simulated trade-offs and passes the configured engineering checks.

### Q13.7 — Pre-foundry release package

- Produce GDSII (and OASIS only if independently verified), process/layer map, design specification, BOM/material/process assumptions, solver reports, DRC/LVS reports, parameter tables, toolchain manifest, provenance, risk register and reproducibility instructions.
- Verify artifact bytes and all design/PDK/revision bindings.
- Produce a human-readable engineering dossier and machine-readable release manifest.
- Keep foundry sign-off, fabrication authorization and production qualification as external approvals.

Exit: a third-party engineer can reproduce the package checks and review the exact design revision, tool results, process assumptions and unresolved risks.

## Integration principles

1. Keep Quenting vendor-neutral until a target process is selected.
2. Keep expensive solvers and EDA dependencies optional and host-installed.
3. Use explicit adapters; never silently select a tool or substitute a simulator.
4. Fail closed on missing PDKs, rule decks, materials, solver settings or required inputs.
5. Separate synthetic test evidence, computed results, measured results and independently reviewed evidence.
6. Never claim foundry readiness from generic geometry, a passing software test or a caller-declared report.
7. Do not require a physical QPU to generate and verify the design package. Physical QPU validation is a later, separate experimental track.
8. Do not merge to `main` without Product Director approval.

## Known external dependencies

- A real process/PDK and process documentation for process-specific verification.
- A compatible executable DRC/LVS deck and independent review.
- A suitable electromagnetic solver and material/process data.
- Host-installed toolchain and reproducible execution environment.
- Foundry or qualified engineering review before any fabrication claim.

## Q13.1 implementation delivered on branch

A first versioned, process-neutral chip specification model is implemented in `src/idiot/quenting/chip_spec.py`. The `build_two_qubit_transmon_reference()` generator creates a synthetic two-qubit reference with transmon island/junction intent, a bus coupler, two readout resonators, a feedline and readout bond pads, plus explicit terminal/net references. It defines physical primitives (polygon, path, circle and rectangle), physical components, explicit terminal/net connectivity, die-bound validation, finite JSON parameter/provenance records, canonical serialization and a SHA-256 design digest. The model is exported from the public Quenting namespace. Focused tests cover reference generation, round-trip determinism, unknown terminals, die-bound violations, duplicate net assignments and non-finite parameters. This is a software design-intent model; it does not yet generate richer component geometry, run solvers or claim PDK/foundry validity.

## Q13.2 implementation delivered on branch

A deterministic physical-layout compiler is implemented in `src/idiot/quenting/layout_engine.py`. It compiles the versioned chip specification into canonical machine-readable layout JSON and a deterministic SVG preview, including component and primitive identities, physical bounds, terminals, nets, die dimensions, process assumptions and the exact source-specification digest. It includes structural checks for zero-area/self-intersecting polygons and zero-length path segments, and refuses to compile structurally invalid geometry.

Focused tests cover deterministic JSON/SVG output, digest binding and invalid polygon cases. The earlier Q13.1 test import syntax defect was corrected.

**Boundary:** this is process-neutral geometry compilation and structural validation. It does not perform polygon boolean operations, width-aware clearance/overlap DRC, routing synthesis, PDK rule evaluation, LVS, EM simulation or mask export. The SVG is a review preview, not a manufacturing artifact. CI has not yet reported a run for the current branch head.

## Q13.3 implementation delivered on branch — native GDSII generation

The built-in writer in `src/idiot/quenting/gdsii_writer.py` now has a Q13 path that consumes the compiled physical-layout artifact and emits a real GDSII stream for all four supported primitive types: polygons, rectangles, circles (polygonized) and paths. It requires explicit geometry-role-to-PDK-layer bindings including exact layer purpose, rejects unknown/mismatched layers and non-micrometre units, verifies the layout artifact digest and binds the output digest to the source layout, source specification and declared PDK identity/revision/digest.

The export is returned as an in-memory byte bundle with a provenance manifest; persistence is left to trusted host code. Focused tests check GDSII record framing, expected boundary/path records, explicit layer mappings, layer-purpose mismatch, unit mismatch and artifact tampering.

**Still outstanding for Q13.3:** independent parsing of the generated file with a separate tool (for example, KLayout), verification of cell/layer/shape counts after read-back, and execution against an actual selected PDK. The current PDK fixture is synthetic test data and is not a foundry process kit. GDSII generation is not DRC/LVS or fabrication sign-off.

## Q13.3 structural read-back implementation

A separate module, `src/idiot/quenting/gdsii_validation.py`, now parses the supported GDSII record subset independently of the writer code. It checks record lengths and framing, library and structure boundaries, layer/datatype records, PATH widths, XY coordinate payloads, closed BOUNDARY polygons, units and element counts. `verify_chip_gdsii_export()` additionally binds the read-back byte digest, cell name and geometry count to the exact export bundle and source layout artifact.

This is an in-process parser, not a separate EDA implementation. Independent KLayout read-back remains a required next gate. The first CI run found and exposed the writer digest newline mismatch and an incorrectly placed test expectation; both were corrected. The latest full CI rerun is pending.

## External KLayout adapter implemented

`src/idiot/quenting/klayout_validation.py` adds an optional host-tool integration that invokes the KLayout executable in batch mode, reads the exact generated GDSII bytes, and checks the top-cell identity, cell count, per-layer shape counts, layer/datatype pairs and database-unit grid against the source layout and the in-process reader. It uses the KLayout CLI and does not import or bundle KLayout's Python package.

The adapter and its orchestration are covered with mocked executable responses in unit tests. **No real KLayout executable has been run in this environment yet.** The next acceptance evidence must come from a host with KLayout installed, followed by a real process kit and rule deck. The synthetic test PDK is not an actual fabrication process.

## Q13.5 circuit-level transmon model implemented

`src/idiot/quenting/transmon_physics.py` adds an ideal single-transmon charge-basis Hamiltonian,
`H/h = 4 EC (n-ng)^2 - EJ cos(phi)`, with EJ and EC in GHz. It computes low-lying energy levels using a symmetric-tridiagonal Sturm sequence and reports transition frequencies, anharmonicity, charge offset and a charge-basis cutoff convergence comparison. The implementation uses the Python standard library and has focused tests for spectrum sign/behavior, charge-offset sensitivity, deterministic results and input validation.

**Model boundary:** this is a circuit-level ideal transmon model. EJ/EC are explicit model inputs; the software does not extract them from layout geometry, simulate electromagnetic fields, infer junction parameters from a process, or predict fabricated-device performance. Those require a validated process stack, EM solver and measured calibration data.

## QPDK integration implemented

Quenting now declares a pinned optional `quantum-layout` extra for QPDK v0.4.4, restricted to Python 3.12–3.13 so the base Python compatibility range is unchanged. The lazy adapter in `src/idiot/quenting/qpdk_adapter.py` exposes the upstream transmon, resonator, interdigital capacitor and composite transmon/readout cells, can build a two-transmon shared-readout test vehicle, and can export a gdsfactory component to GDSII with package and file digests.

The generated QPDK vehicle is explicitly a **readout-layout test vehicle**: it does not contain a dedicated qubit-qubit entangling coupler. It also uses QPDK's generic process stack, not TII QFoundry's aluminum process. This adapter is optional and has not yet been executed on a host with QPDK installed; its current CI test verifies graceful behavior when the extra is absent.

## Local host preflight command

A read-only host probe is available as `python -m idiot.quenting.host_preflight`. It reports Python compatibility, installed QPDK/gdsfactory/Braket/Qiskit packages and PATH-visible KLayout/ngspice/OpenROAD/KiCad/Gmsh executables. It does not read credential values, contact cloud services or submit jobs. The command must be run on the user's Windows host; no local machine inventory is claimed by this repository-only session.

## Process-specific DRC execution adapter implemented

`src/idiot/quenting/klayout_drc.py` now connects a validated Quenting GDSII export to UEIF's existing host-configured KLayout batch adapter. It requires the exact PDK manifest that was bound into the export, a trusted local DRC deck path and a host-installed KLayout executable. It stages the exact GDSII bytes, invokes `layout.drc`, and binds the result to the source layout, GDSII byte digest, PDK ID/revision/digest and DRC deck SHA-256.

A successful process status means the DRC deck executed and produced a report; it does **not** mean there were zero violations. The report must be inspected and its results classified. Tests mock the KLayout process and validate provenance/adapter orchestration only. No real QFoundry DRC deck has yet been run.

## Current verified starting point

The repository already contains device parameter schemas, a two-qubit transmon software reference case, logical netlist and layout bindings, generic layout validation, PDK and rule-deck metadata contracts, DRC/LVS adapter contracts, a multiphysics adapter contract, and physical-design evidence gates. These are useful foundations, but they do not themselves create a complete mask layout, run a physics solver, or perform physical DRC/LVS.

The current geometry model is limited and the multiphysics interfaces do not bundle domain solvers. The Q12 physical handoff explicitly records PDK mapping, rule execution, native export, physical DRC/LVS and foundry sign-off as blocked. Q13 closes these gaps in executable increments rather than changing their status by documentation.

## First implementation order

1. Audit and consolidate the existing Q7/Q12 geometry, GDSII writer work and UEIF artifact bridge; remove contradictory status claims.
2. Deliver Q13.1 specification and component-model foundations.
3. Deliver Q13.2 richer geometry and deterministic layout generation.
4. Deliver Q13.3 verified GDSII round-trip.
5. Bring up at least one real, openly accessible EDA/DRC toolchain; retain process-specific DRC as blocked until a compatible PDK/deck is selected.
6. Integrate the first real solver path and complete the pre-foundry dossier.

Q13 is complete only when the applicable exit criteria are met with real artifacts and reproducible evidence. A documentation-only milestone does not satisfy implementation acceptance.


## Merge and verification status — 2026-12-10

Q13 PR #385 is merged to `main` as `fdf63053df64f9ea5d6f645ebf661dfc2ef8801f`. Post-merge workflow #48534949887 passed all ten jobs across the Python 3.9–3.13 base and MPS optional-extra matrices.

This CI result verifies software build, packaging and automated tests. It does not close the external acceptance gates above. In particular, a real KLayout executable has not been run against the generated reference artifact, no real process-specific PDK/DRC/LVS execution is recorded, no EM solver run is recorded, and no foundry review or fabrication authorization exists.

Q13 remains active until the physical-design completeness, engineering optimization and integrated release-package milestones have their own acceptance evidence. Q15 coordinates this work with the existing Q8–Q12 lifecycle foundations; it does not waive Q13's external gates.
