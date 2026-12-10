# Quenting — End-to-End Quantum-Chip Lifecycle Closure Plan

Last reviewed: 2026-12-10  
Status: **Planning baseline; implementation not yet accepted**  
Reference case: provider-neutral two-qubit superconducting transmon software design  
Scope: Quenting quantum engineering only. A separate conventional-semiconductor/SoC toolchain may be added later; it is not part of this plan.

## Objective

Turn Quenting's existing simulation, device-model, chip-design, physical-design, lab, characterization, manufacturing and evidence capabilities into one traceable engineering lifecycle.

The acceptance target is not a sequence of disconnected APIs. A user must be able to start with an engineering objective, approve requirements and design choices, generate a versioned quantum-chip design, run the supported engineering checks, preserve every revision and result, produce a reproducible release/handoff package, and continue into explicitly authorized lab, characterization and manufacturing workflows when real external resources are available.

A software workflow may be complete while a physical stage remains blocked. Quenting must never convert a missing tool, unselected PDK, synthetic fixture, ideal simulation or caller-entered result into a physical pass.

## Baseline verified from repository state

- Q13, PR #385, is merged. Its merge commit is `fdf63053df64f9ea5d6f645ebf661dfc2ef8801f`. The post-merge workflow run #48534949887 completed successfully with all ten Python 3.9–3.13 and MPS optional-extra jobs passing.
- Q14, PR #386, is merged. Its merge commit is `320b2b38a1088ebd71a20a41849bb26a13420868`. The post-merge workflow run #48536726739 completed successfully with all ten jobs passing.
- Q14 provides `quenting.case(objective)` and generic discovery prompts. It does not yet capture answers, create typed requirements, provide approval decisions, or generate a chip design.
- Q13 provides a versioned chip specification and two-qubit transmon reference generator, deterministic process-neutral layout JSON/SVG, GDSII generation and an in-process reader, optional KLayout read-back/DRC adapters, an ideal transmon spectrum model, optional QPDK integration and host preflight.
- Q8 provides instrument/provider adapter, scheduling, hardware-in-loop and security/audit contracts.
- Q9 provides characterization, statistical analysis, calibration lifecycle, benchmarking and digital-twin correlation contracts.
- Q10 provides manufacturing genealogy, process travelers, quality/failure analysis, yield/SPC, reliability and qualification-evidence records.
- Q11 provides project/Studio lifecycle, workspaces, evidence storage, background jobs and adapter management.
- Q12 provides a reference design-to-compile workflow, physical handoff, characterization dataset workflow, immutable evidence bundle and independent review gate.

The Q13/Q14 CI results verify the software build/test matrix. They do not establish execution of a real KLayout binary, foundry PDK/DRC/LVS deck, electromagnetic solver, QPU, fabrication process or physical qualification.

## End-to-end lifecycle

| Stage | User outcome | Existing foundation | Closure required |
|---|---|---|---|
| 1. Objective intake | Describe the chip and intended use in ordinary language or direct engineering terms | Q14 `Case` and discovery prompts | Capture answers; distinguish user facts, suggestions and assumptions; retain unresolved questions |
| 2. Requirements approval | Review concise proposals, accept/reject each, name the design and approve measurable requirements | Q14 draft case; Q12 evidence conventions | Typed requirement schema, stable IDs, units, source/rationale, status, approval history and validation |
| 3. Architecture | Select platform/device family, topology, qubit count, connectivity and component intent | Platform schemas, target profiles, Q13 reference generator | Requirement-to-architecture mapping, explicit selection and traceability; no hidden defaults |
| 4. Logical/circuit design | Create netlist, circuit, target compilation and resource estimates | Circuit, compiler, algorithms, netlist, target and resource APIs | Bind the approved architecture and circuit/netlist into one revisioned design |
| 5. Physical design | Produce a complete physical component model and deterministic layout | Q13 chip specification, layout compiler, Q12 handoff | Complete component geometry, connectivity, constraints, keep-outs, routing and design-rule-aware layout |
| 6. Process mapping and export | Bind a selected process/PDK and create native layout data | PDK manifest, layer bindings, GDSII writer/read-back | Real selected PDK, verified external parser, compatible process rules; OASIS only if independently verified |
| 7. Verification and physics | Run geometry checks, DRC/LVS, circuit physics and EM analysis | Geometry checks, KLayout/DRC adapters, ideal transmon solver, multiphysics contract | Real host tool execution, process-compatible DRC/LVS, solver adapter, convergence and provenance evidence |
| 8. Optimization | Compare candidate revisions against approved targets and constraints | Simulation, analysis, calibration and benchmark foundations | Constraint-driven sweeps, sensitivity/trade-off analysis, immutable candidate revisions and explicit selection |
| 9. Release and review | Produce a reproducible pre-foundry dossier and machine-readable package | Q12 evidence bundle/review; Q13 physical release gate; manufacturing handoff | Bind Q13 chip/layout/GDS/PDK/solver/DRC/LVS outputs into one release; independent review; unresolved risks visible |
| 10. Lab and QPU experiments | Submit explicitly authorized experiments and retain results | Q8 instrument, provider, scheduler, HIL and security contracts | Real provider adapter, account/region/device selection, operator authorization and actual run evidence |
| 11. Characterization and calibration | Fit measured device data, compare to models and approve calibration revisions | Q9 analysis, calibration, benchmarking and correlation | Actual measured datasets and traceable linkage to the released design/device identity |
| 12. Manufacturing and quality | Track lots, process steps, defects, yield, reliability and qualification | Q10 genealogy, traveler, quality, SPC, reliability and adapter contracts | Real supplier/foundry/MES evidence and authorized external process integration |
| 13. Feedback and redesign | Feed measured evidence into the digital twin and next design revision | Device model, calibration lifecycle, project history and evidence bundles | Explicit measured-data import, model validation, revision comparison and controlled change workflow |

## Gap register

### G1 — Requirements are not yet an engineering object

The current `Case` stores objective, requirements, constraints and acceptance criteria as plain lists. Discovery prompts are static and do not capture answers. There is no structured approval workflow.

**Required:** a versioned requirement model with stable IDs, category, description, units/value where applicable, source, rationale, verification method, priority, status (proposed/accepted/rejected/needs-information), and immutable decision history. A design name must be captured as a user-owned field. Suggestions must remain pending until explicitly accepted.

### G2 — No approved-case-to-chip-specification bridge

The Q13 two-qubit reference generator is a useful engineering fixture, not a requirements-driven design generator.

**Required:** map accepted requirements to an explicitly selected architecture and generate a versioned chip specification only when required decisions are resolved. Unmapped requirements and unsupported requests must be reported, not guessed.

### G3 — Physical geometry is not yet a complete process-aware chip layout

The Q13 geometry model supports polygon, path, circle and rectangle primitives and basic structural checks. It does not by itself establish complete capacitor/junction/resonator geometry, routing synthesis, width-aware clearance, boolean operations or process-specific correctness.

**Required:** complete the reference design's physical component library and connectivity/constraint model before claiming layout completeness.

### G4 — Native export is not equivalent to process verification

Q13 can write GDSII and verify a supported record subset in-process. The optional KLayout adapter is covered by mocked tests; the repository records no real KLayout host run. A synthetic PDK fixture is not a process kit.

**Required:** run independent KLayout read-back on a real host; select a compatible real/research PDK and retain its source, revision and digest; execute the actual process rule deck. Add LVS only with a process-appropriate connectivity representation and executable checker. Keep all unavailable checks blocked.

### G5 — Circuit-level physics is not layout-derived EM analysis

The ideal transmon solver uses explicit EJ/EC inputs and a charge-basis convergence check. It does not extract parameters from geometry, derive junction/process values or solve electromagnetic fields.

**Required:** introduce explicit geometry/process-to-solver adapters, material and boundary-condition inputs, mesh/convergence records, solver/version provenance and extracted parameter outputs. Do not label ideal circuit calculations as EM results.

### G6 — Optimization and design closure are not yet integrated

The existing simulators, analysis and benchmark tools are useful foundations, but Q13's planned constraint-driven iteration and candidate-selection workflow is not delivered.

**Required:** parameter sweeps, sensitivity analysis, multi-objective trade-offs, explicit acceptance thresholds, retained failed runs and revision-aware candidate comparison.

### G7 — Release evidence is fragmented across existing workflows

Q12's immutable evidence/review workflow, Q13's physical-design contracts and Q10's manufacturing records exist as separate foundations.

**Required:** one release manifest binding exact requirement, architecture, chip-specification, netlist, layout, GDSII, PDK, solver, DRC/LVS, verification and review identities. Missing physical evidence must remain visibly blocked. A passing software completeness gate is not foundry approval.

### G8 — Downstream lifecycle is contract-rich but not physically connected

Q8–Q10 provide explicit contracts for instruments, QPUs, characterization, manufacturing and quality. No real provider, instrument, foundry/MES or fabrication execution is established by those contracts alone.

**Required:** add real integrations only when a supported provider/process and user authorization are available. Preserve simulator, sandbox, measured and production evidence as separate classifications.

### G9 — Studio does not yet expose the entire lifecycle as one guided workflow

Q11 provides project-aware workspaces and jobs; the user guide identifies some specialist workflows as Python API-only.

**Required:** expose the same approved case and lifecycle state in Studio, with clear pending/running/passed/failed/blocked states, evidence links, and no UI implication that a human-entered or mocked result is independently verified.

### G10 — Documentation/progress state needs reconciliation

The Q13 roadmap/progress narrative still contains earlier implementation checkpoints and must be reconciled against the merged Q13 and Q14 commits and current CI evidence.

**Required:** update the roadmap, progress register, test plan and API guide together as each lifecycle milestone is accepted. Preserve historical decisions and do not silently rewrite prior milestone scope.

## Implementation sequence

The sequence below is dependency-driven. Each milestone must include code, focused tests, public API documentation, lifecycle/progress updates and CI verification. External execution gates are recorded separately from software acceptance.

1. **Q15.1 — Lifecycle contract and gap baseline:** reconcile current Q13/Q14 status; define shared stage/evidence/status contracts and the approved two-qubit reference-case traceability map.
2. **Q15.2 — Approved engineering requirements:** complete objective/discovery answer capture, design naming, structured requirement proposals, independent Yes/No decisions and immutable approval history.
3. **Q15.3 — Requirements-to-architecture and chip specification:** map accepted requirements to an explicitly selected quantum platform/topology and generate a revisioned chip specification; retain unknowns and unsupported mappings.
4. **Q15.4 — Complete reference physical design:** enrich component geometry, connectivity, constraints and layout validation for the selected reference case.
5. **Q15.5 — Executable physical verification:** independent GDSII read-back on a real host, real PDK binding, DRC/LVS adapters and explicit external blocked states.
6. **Q15.6 — Physics/EM and engineering optimization:** integrate real solver adapters where available, convergence/provenance, parameter sweeps and candidate comparison.
7. **Q15.7 — Integrated pre-foundry release:** bind all design and verification artifacts into one reproducible package and independent review.
8. **Q15.8 — Lab, characterization and manufacturing lifecycle integration:** connect Q8/Q9/Q10 to the exact released design identity; require real external execution evidence for physical claims.
9. **Q15.9 — Studio end-to-end workflow and acceptance:** expose the lifecycle in Studio, run end-to-end acceptance from objective to release/handoff, and publish remaining external blockers.

## Reference acceptance scenario

Use the existing provider-neutral two-qubit superconducting transmon reference case as the first complete software workflow. It is a project reference case, not a framework-wide default.

The scenario must:
1. Start from a plain-language objective and preserve the original text.
2. Ask only for missing information needed to form an engineering proposal.
3. Present candidate requirements and architecture decisions with plain-language rationale; each remains pending until accepted/rejected by the user.
4. Capture a design name and immutable approved requirement revision.
5. Generate the chip specification, logical connectivity and physical design from the approved revision.
6. Run every locally available check and record tool/version/input/output digests.
7. Mark real PDK, DRC/LVS, EM, QPU, fabrication and measured characterization stages blocked until their actual dependencies are configured and executed.
8. Produce a reproducible package with a human-readable dossier, machine-readable manifest, evidence, limitations and independent review record.
9. Permit later lab/characterization/manufacturing records to reference the exact released design revision without rewriting earlier evidence.

## Non-negotiable acceptance rules

- No silent platform, PDK, vendor, solver, instrument or QPU selection.
- No default acceptance of proposed requirements.
- No inferred units, physical parameters, tolerances or measured results.
- No synthetic fixture presented as physical evidence.
- No mocked process test presented as a real host-tool run.
- No automatic live hardware, paid provider, foundry or fabrication action.
- Every artifact and result must bind to exact design/revision and relevant tool/process identity.
- Failed and superseded design revisions remain inspectable.
- External physical qualification, foundry sign-off and production authorization remain human/external decisions.
- Quenting remains the quantum engineering toolchain. Conventional semiconductor/SoC design is a future separate toolchain and must not be mixed into this lifecycle.

## Q15.1 acceptance criteria

Q15.1 is complete only when:
- the lifecycle stages and boundaries above are reflected in the public roadmap;
- Q13/Q14 merge and CI facts are reconciled in the progress register;
- each existing module is mapped to its lifecycle stage without duplicating an existing contract;
- each gap has a testable exit criterion and named external dependency, if any;
- the reference case and no-fabrication/no-physical-qualification boundary are explicit;
- the plan is available for Product Director review; implementation remains isolated on the Q15 branch and no merge occurs without explicit Product Director approval.


## Implementation progress — 2026-12-10

The plan above remains the acceptance target. The following software workflow increments are now present on draft PR #387; they are not yet accepted into `main`.

- **Q15.2:** local Studio/API intake captures discovery answers, explicit reference-profile choice, design name, independent pending/accepted/rejected requirement decisions and immutable project revisions.
- **Q15.3:** an approved requirements artifact can create the Q13 two-qubit transmon reference `ChipSpecification` only after explicit opt-in to synthetic targets. Approval digest and proposal/case identity are bound into provenance.
- **Q15.4:** the saved specification can compile to canonical JSON/SVG and a parent-linked physical-layout artifact after structural geometry validation. This is not process-aware geometry closure.
- **Q15.5:** Studio can import caller-supplied PDK manifests, create a clearly labelled synthetic reference map, require explicit layer-role bindings, export GDSII, run in-process structural read-back and request optional KLayout read-back. PDK provenance remains caller-declared and is not authenticated.
- **Q15.5 DRC bridge:** a host-configured KLayout DRC deck can be invoked only when the configured approved PDK digest exactly matches the saved PDK manifest. The browser cannot provide executable or deck paths. Reports and input/deck/PDK digests are retained as project evidence. Non-zero process exit is failed; zero exit means only that execution completed, not that the report contains zero violations. No LVS adapter is integrated in this step.
- **Q15.6 foundation:** ideal single-transmon spectrum analysis and EJ/EC target fitting already have project-backed Studio/API records. They are not coupled-chip, layout-derived, EM or fabrication simulations.

### Latest CI evidence

- Q15.2 workflow #48540913351: 10/10 jobs passed.
- Q15.3 workflow #48542116016: 10/10 jobs passed.
- Q15.4/Q15.5 workflow #48545574703: 10/10 jobs passed.
- Q15.5/Q15.6 DRC integration workflow #48548408024: queued at the time of this update; acceptance pending.

### Remaining hard blockers

- Real/research PDK source verification and compatibility review.
- Real KLayout host execution and trusted process-specific DRC deck execution against an approved PDK.
- DRC report interpretation and zero-violation acceptance criteria defined by the process owner.
- LVS/connectivity extraction and a trusted LVS tool/deck.
- Coupled-system physics, geometry/process-derived parameters, EM solver, mesh and convergence evidence.
- Constraint-driven sweeps and candidate selection tied to approved acceptance thresholds.
- Integrated reproducible pre-foundry release dossier and independent review.
- Real instrument/QPU, measured characterization and manufacturing/MES integrations, each separately authorized.

Software acceptance must remain separate from each external physical execution gate. No synthetic or mocked run is to be represented as real process evidence.
