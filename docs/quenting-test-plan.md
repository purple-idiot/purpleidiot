# Quenting test plan and validation record

## Scope

This document records the repeatable software validation for the Quenting module. It does not claim physical quantum hardware, foundry, laboratory or production qualification.

## Test matrix

| Area | Procedure | Expected result | Test coverage |
| --- | --- | --- | --- |
| Import and isolation | Import `from idiot import quenting`; inspect default runtime module names and Quenting imports | Public namespace works; Quenting remains opt-in and imports no TACTO modules | `test_module_is_opt_in_and_has_no_tacto_import_dependency` |
| State-vector simulation | Run Bell circuit with seeded shots and inspect state/probabilities | Correlated `00/11` outcomes; deterministic replay for fixed seed | `test_public_import_and_bell_state_simulation`, `test_single_qubit_gate_and_seeded_measurement` |
| Density-matrix simulation | Run Bell state and Kraus noise channels | Unit trace, expected purity/coherence and valid sampled counts | `test_density_matrix_bell_state_and_purity`, `test_density_phase_damping_removes_bell_coherence`, `test_density_amplitude_damping_relaxes_excited_state` |
| Device coherence | Convert T1/T2 and gate duration to amplitude/phase damping | Derived probabilities match exponential model; T2 respects 2*T1 bound | `test_device_t1_t2_generate_density_noise` |
| Hamiltonian dynamics | Apply Pauli Z/X Hamiltonians to known states | Energy and evolved amplitudes match analytic one-qubit results within tolerance | `test_pauli_hamiltonian_energy_and_time_evolution` |
| Pulse simulation | Apply a rectangular pi pulse | X-axis pi pulse matches X gate up to global phase; norm preserved | `test_rectangular_pi_pulse_matches_x_gate` |
| State analysis | Calculate Bloch coordinates, fidelity and Bell entanglement entropy | Expected unit Bloch vector, orthogonal-state fidelity and one-ebit Bell entropy | `test_bloch_vector_and_density_coordinates`, `test_state_fidelity_and_bell_entanglement_entropy` |
| Error correction | Encode GHZ/logical state, inject X or Z error, derive syndrome and correct | Bit-/phase-flip syndrome identifies the injected data qubit; correction restores state fidelity | repetition-code tests |
| Circuit optimizer | Optimize adjacent inverse gates and same-axis rotations | Original circuit unchanged; optimized state fidelity equals original | optimizer tests |
| Connectivity compiler | Route non-adjacent CNOT across linear topology | Adjacent SWAP insertion preserves logical state; disconnected graph rejected | compiler tests |
| Circuit interchange | Export supported gates and measurements as OpenQASM 2.0 | Gate names, angles, registers and measurement statements are serialized | `test_openqasm_export_contains_gates_and_measurements` |
| Platform schemas | Validate declared parameter sets for five architecture families | Valid inputs accepted; invalid values rejected | platform parameter tests |
| Layout planning | Place qubits/couplers; test bounds and spacing; export SVG/JSON | Valid geometry passes; violations are reported; SVG is generated | layout tests |
| BOM and engineering bundle | Add material/quantity lines; validate references; create ZIP bundle | Valid BOM passes; missing/empty BOM fails; archive contains manifest/layout/BOM/process/QASM artifacts | BOM and bundle tests |
| Fabrication process | Add ordered process steps and validate traveler | Empty plan fails; valid process steps pass; no equipment is invoked | fabrication tests |
| Virtual and physical lab boundary | Run circuit in virtual lab; call hardware runner without backend; inject fake backend | Simulation runs; physical job fails closed without adapter; fake result validated | lab and hardware adapter tests |
| Multi-provider QPU registry | Register multiple fake providers; list typed devices; select exact provider/device; reject mismatched adapters and malformed metadata | Providers coexist without a default; selection returns a disconnected Q8.1 runner; no implicit connection or fallback | `test_quenting_q8_3_provider_adapters.py` |
| Hardware-in-the-loop contract suite | Execute explicit cases on an already-connected runner in simulator, opt-in provider-sandbox or separately acknowledged live mode | Exact provider/device identity, execution classification, required measurement names/units/bounds and sanitized failures are validated; no implicit connection/retry/fallback | `test_quenting_q8_4_hardware_in_loop.py` |
| Characterization | Fit synthetic exponential decay and store calibration record | T1/T2 recovered within tolerance; non-decaying/insufficient data rejected | characterization tests |
| Q9.1 characterization templates | Build T1, T2 Ramsey, gate fidelity, readout assignment and drift plans from explicit caller context | Existing lab plan/spec contracts are produced; required context, units, sweep ordering/types, readout states and size bounds are validated; no device execution occurs | `test_quenting_q9_1_characterization_templates.py` |
| Q9.2 statistical analysis | Fit weighted/unweighted linear observations and exponential decay with optional known uncertainties | Coefficients, standard errors, Student-t confidence intervals, weighted R-squared, residual RMS, standardized residual and chi-square diagnostics are reproducible; invalid data fails closed | `test_quenting_q9_2_statistical_analysis.py` |\n| Q9.3 calibration lifecycle | Create immutable calibration revisions, compare snapshots, review/activate revisions, roll back to an approved snapshot and evaluate explicit drift thresholds | Revision content hashes and ancestry are stable; latest approval gates activation; rollback creates a new revision; comparisons skip incompatible units; drift alerts use caller-supplied thresholds | `test_quenting_q9_3_calibration_lifecycle.py` |
| Q9.4 benchmarking and reproducibility | Define fixed characterization protocols, capture raw measurement runs with source classification/environment/calibration revision, archive manifests and compare paired runs | Protocol digest and raw-data digest are deterministic; manifests detect tampering; only matching protocol, evidence class and units compare; zero baseline yields no invented relative percentage | `test_quenting_q9_4_benchmarking_reproducibility.py` |
| Q9.5 digital-twin correlation and release gate | Correlate an explicit platform-model result with a classified reference manifest; preserve uncertainty and calibration identity; gate and archive correlation with a matching Q9.4 benchmark manifest | Exact device/model/platform/units and complete mappings are required; only user-measurement or hardware-observation evidence can pass; every comparison needs explicit passing tolerance; benchmark device/calibration/classification must match; bundle digest verifies | `test_quenting_q9_5_digital_twin_correlation.py` |
| Yield and reliability | Analyze die outcomes and exposure/failure records | Wilson confidence interval, observed yield and MTBF are computed | production tests |
| Production readiness | Evaluate incomplete and complete evidence sets | Incomplete evidence fails; complete supplied checklist passes; no certification is implied | production readiness tests |
| Foundry handoff | Submit valid Quenting ZIP with no backend and with fake backend | No-backend submission fails closed; fake backend receives valid manifest bundle; unrelated ZIP rejected | foundry handoff tests |
| Studio UI/API | Serve workbench, simulate Bell circuit, validate layout and SVG preview | HTTP responses and UI assets work; invalid operations return client errors | `test_quenting_workbench_and_simulation_api`, `test_quenting_layout_validation_and_svg_export` |

| Q10.1 manufacturing genealogy | Register lot, wafer, die and package entities with source-linked process events | Parent-first lineage, event input/output consistency, unique append-only IDs, source/evidence retention, digest-verified round trip and root-lot traceability | `test_quenting_q10_1_lot_genealogy.py` |

| Q11.1 project lifecycle | Create, list, read, update, activate, archive and restore projects; restart the registry; inspect immutable revision history | Project metadata persists, revisions are sequential, active selection is explicit, archive clears active selection, invalid/missing projects fail closed and no platform is selected by default | `tests/test_quenting_q11_1_project_lifecycle.py` |

| Q11.2 unified Studio workspaces | Load the project dashboard, create/select/activate a project, inspect eight workspace capabilities, open interactive workspaces with project context, and submit simulation/layout without platform selection | All eight Q11.2 domains remain visible with accurate UI/API status; project context is preserved in navigation; API-only domains are not represented as interactive; missing/unsupported platform fails closed | `tests/test_studio_server.py`, `tests/test_studio_ui_assets.py` |
| Q11.3 results and evidence workspace | Save/list project-scoped result snapshots, inspect digest-verified records, export project evidence, restart the Studio store, and attempt invalid/archived-project writes | Explicit artifact type and evidence classification are required; JSON/provenance are finite and bounded; artifacts are append-only; project and artifact digests verify; archived projects reject new artifacts; export preserves all records and evidence classification | `tests/test_quenting_q11_3_results_evidence.py`, `tests/test_studio_ui_assets.py`, `tests/test_studio_server.py` |

## Test execution

Focused module tests:

```bash
python -m unittest discover -s tests -p 'test_quenting.py' -v
python -m unittest discover -s tests -p 'test_studio_server.py' -v
```

Complete repository suite:

```bash
python -m unittest discover -s tests -v
```

The GitHub Actions build matrix runs Python 3.9–3.13 and checks package contents, compile/import behavior, Studio JavaScript syntax, unit/API tests, wheel/source builds, clean installs and import smoke tests.

## Q8.3 verified acceptance evidence

- PR #255 squash-merged as `9326aa7b0e95c4ff75a70d27d1e94dad34524f7e`.
- Latest-head PR CI [#47833561340](https://github.com/purple-idiot/purpleidiot/actions/runs/47833561340) passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI [#47841270914](https://github.com/purple-idiot/purpleidiot/actions/runs/47841270914) passed all ten jobs; tracker deployment [#47841271014](https://github.com/purple-idiot/purpleidiot/actions/runs/47841271014) succeeded.
- Provider-neutral registry contract is verified; no vendor sandbox or physical QPU execution is claimed.

## Q8.4 hardware-in-the-loop acceptance

- Simulator mode must accept only `execution=software_simulation` provenance.
- Provider-sandbox mode is disabled by default and requires explicit opt-in plus `execution=provider_sandbox`.
- Live hardware mode is disabled by default and requires explicit opt-in, the exact acknowledgement constant and `execution=live_hardware`.
- Every suite requires an already-connected Q8.1 runner and exact provider/device/identified-instrument agreement.
- Required measurements must be present, use exact unit strings and satisfy caller-supplied inclusive bounds. Per-case failures do not prevent later cases from running; cancellation propagates.
- Provider exception text is not copied into suite diagnostics. Adapter-reported classification is not independently authenticated.
- No vendor sandbox, live instrument, physical safety interlock or independent hardware qualification is part of core CI.

## Validation findings

- The software simulator and engineering-record APIs pass the tested mathematical and structural cases.
- Small-system limits are intentional: state-vector simulation defaults to at most 20 qubits; dense density-matrix simulation defaults to at most five.
- The local circuit compiler performs shortest-path SWAP insertion and restores logical placement after routed controlled gates; it is not a globally optimized transpiler.
- T1/T2 conversion assumes constant gate duration and Markovian exponential channels.
- The pulse engine supports sequential rectangular two-level pulses only.
- The QEC helpers are idealized three-qubit repetition-code examples, not fault-tolerant syndrome circuits.
- Layout checks are generic geometry; no foundry PDK, DRC/LVS, mask, GDSII or OASIS sign-off is provided.
- Fabrication, QPU, foundry and physical-lab interfaces require explicit host-supplied backends; tests use fake adapters and do not contact external hardware.
- Yield, reliability, characterization and production-readiness outputs summarize supplied data and are not certification.

## Pros, cons and corrective actions

**Pros**
- Dependency-free core simulator and deterministic testability.
- Clear separation between mathematical simulation and physical execution.
- One Python facade covers circuit design, simulation, compilation, layout, materials, fabrication planning, lab interfaces and production evidence.
- Export formats include JSON, SVG, OpenQASM 2.0 and a reviewable ZIP engineering bundle.

**Cons / remaining gaps**
- No calibrated device physics for the five hardware families.
- No simultaneous shaped pulses, leakage levels, crosstalk or hardware-specific control.
- No PDK-aware EDA, GDSII/OASIS, DRC/LVS or real foundry workflow.
- No vendor QPU, instrument or foundry adapters are shipped.
- No real physical measurements, accelerated-life tests, yield qualification or production certification.

**Corrective action / next stage**
- Add validated platform-specific models only when authoritative device/process parameters are available.
- Implement real adapters against selected QPU, instrument and foundry vendor APIs.
- Integrate PDK-backed physical layout and sign-off before claiming fabrication readiness.
- Validate all physical models against laboratory measurements and external qualification evidence.

## CI checkpoint

The complete five-version matrix passed on code revision `ff158badc6fa8ea357e92de94f745daa48b25832` (run `47556360182`). This includes the QPU/foundry adapter contracts and fake-backend boundary tests. Subsequent changes to the test plan, roadmap and register are documentation-only.


## Q4.12 — Pulse engineering integration release gate

| Area | Integrated test | Acceptance |
|---|---|---|
| Envelope and distortion | Apply explicit causal FIR coefficients to a sampled envelope, then use the result in a schedule | Filtered samples are deterministic, sample count is retained and source envelope is unchanged |
| Schedule and constraints | Combine scheduled drives and validate caller-supplied amplitude, duration, target and concurrency limits | Valid integrated schedule passes; existing negative constraint tests continue to reject violations |
| Interchange | Export and re-import the integrated schedule | Canonical JSON round-trip is identical and opt-in same-qubit combination remains enabled |
| Control evolution | Simulate with explicit crosstalk and idle-frame detuning | State remains normalized; schedule result is stable across interchange round-trip |
| Optimization | Compare original and conservatively optimized rectangular pulse sequences | State fidelity remains one within numerical tolerance |
| Sensitivity | Run explicit calibration and timing scenarios | Scenario outputs are compared with nominal results; no probability or measurement inference |
| Compatibility | Run the existing Quenting test suite and Python 3.9–3.13 CI matrix including MPS extras | All required CI jobs and packaging checks pass |

The gate is software/model integration only. It does not validate physical leakage, multilevel dynamics, measured control response, hardware timing, calibration distributions or instrument execution.


## Q5.1 — Versioned Algorithm Library & QFT

- Verify public import and algorithm-library schema version.
- Verify QFT for one qubit against the Hadamard reference.
- Verify a known two-qubit computational-basis QFT output, including complex phase and bit ordering.
- Verify inverse QFT round-trip for every two-qubit computational basis state.
- Verify optional omission of final bit-reversal swaps.
- Verify structural resource estimates against circuit gate counts, two-qubit operation counts, depth and operation histogram.
- Verify invalid qubit counts, option types, circuit inputs and algorithm labels fail closed.
- Run the focused Q5 test module and full supported CI matrix (Python 3.9–3.13 plus MPS optional-extra jobs and packaging checks).
- Keep runtime, shots, physical error budgets and target-specific estimates explicitly out of scope for Q5.1.


## Q5.2 — Grover Search

- Verify public import and construction of a Grover circuit from caller-supplied marked basis indices.
- Verify a two-qubit single marked state is amplified to unit probability within numerical tolerance.
- Verify a multiple-marked-state example increases marked-subspace probability.
- Verify an explicit zero-iteration circuit remains in the uniform superposition.
- Verify all-states-marked input avoids unnecessary amplification and remains normalized.
- Verify the returned circuit is accepted by the structural algorithm resource estimator.
- Verify invalid qubit counts, unsupported ten-plus-qubit construction, empty/non-iterable marked sets, booleans, duplicate/out-of-range indices and invalid iteration counts fail closed.
- Run the focused Q5 tests and full Python 3.9–3.13 CI matrix, including MPS optional-extra jobs and packaging checks.
- Keep application-specific predicate evaluation, classical data loading, physical oracle execution, runtime prediction and provider selection out of scope.


## Q5.3 — Quantum Phase Estimation

- Verify public import and construction of a QPE circuit with the phase register followed by a target eigenstate qubit.
- Verify the explicitly parameterized `RZ(4π·eigenphase)` unitary has eigenvalue `exp(2πi·eigenphase)` on target state `|1>`.
- Verify an exactly representable three-bit phase is recovered in the expected phase-register basis state after controlled powers and inverse QFT.
- Verify the target eigenstate remains `|1>` and the state remains normalized.
- Verify the QPE circuit is accepted by the structural algorithm resource estimator.
- Verify invalid precision, out-of-range/non-finite phase values and booleans fail closed.
- Run focused Q5 tests and full Python 3.9–3.13 CI matrix, including MPS optional-extra jobs and packaging checks.
- Keep arbitrary controlled-unitary inputs, arbitrary eigenstate preparation, provider selection, physical execution, runtime prediction and hardware error budgets out of scope for this reference builder.


## Q5.4 — Variational Quantum Eigensolver

- Verify public import of VQEResult and variational_quantum_eigensolver.
- Verify a one-qubit RY ansatz minimizes a Z Hamiltonian to the analytic ground-state energy within numerical tolerance.
- Verify X and Y basis rotations with a known +Y state and coefficient-weighted Pauli expectation.
- Verify multi-qubit Pauli parity uses the existing q0-least-significant bitstring convention.
- Verify identity terms are added exactly and do not require measurement samples.
- Verify the caller-supplied optimizer receives the objective and initial parameter tuple and controls the returned parameters.
- Verify backend name and qubit capability are respected; no fallback backend is selected.
- Verify invalid ansatz/optimizer/backend, mismatched circuit size, invalid shots/seed/parameters, malformed counts and invalid optimizer output fail closed.
- Run focused Q5 tests and full Python 3.9–3.13 CI matrix, including MPS optional-extra jobs and wheel/sdist packaging checks.
- Limit the first increment to independent Pauli-term measurement. Commuting-term grouping, readout mitigation, noise extrapolation, adaptive shots, chemistry integrals and provider integrations are out of scope.
- Keep optimizer choice, backend choice, ansatz structure, shots and seed explicit and caller-controlled.
- Verification evidence: PR #222 CI run 47747451234 passed all ten jobs. Python 3.9–3.13 each ran 1,139 tests (23 skipped); all five MPS optional-extra jobs and wheel/sdist packaging checks passed.


## Q5.5 — Quantum Approximate Optimization Algorithm

- Verify public import of `quantum_approximate_optimization`.
- Verify a two-qubit single-edge MaxCut Hamiltonian reaches the exact optimal cut subspace at the documented one-layer reference angles.
- Verify identity terms are omitted as global phases and do not change the generated circuit.
- Verify multi-layer parameter sequences and multi-qubit Z-string parity ladders produce valid circuits and structural resource reports.
- Verify the input Hamiltonian is not mutated.
- Verify empty cost terms, identity-only costs, non-diagonal X/Y costs, empty/mismatched/non-finite parameter sequences and invalid types fail closed.
- Run focused QAOA tests and the full Python 3.9–3.13 CI matrix, including MPS optional-extra jobs and wheel/sdist packaging audits.
- Keep classical parameter optimization, graph/problem encoders, custom mixers, constraints, backend/provider selection, physical execution, runtime prediction and error-budget claims out of scope for this first builder.

- Pre-merge verification evidence: PR #223 CI run `47748727265` passed all ten jobs; Python 3.9–3.13 each ran 1,144 tests (23 skipped), all five MPS optional-extra jobs passed, and wheel/sdist packaging audits passed.


## Q5.6 — MaxCut problem encoding and exact classical baseline

- Verify public imports of `MaxCutResult`, `maxcut_hamiltonian`, `maxcut_value` and `solve_maxcut_bruteforce`.
- Verify each weighted edge contributes `w(I - Z_u Z_v)/2` and Hamiltonian energy equals direct weighted cut value for every computational basis state in a small graph.
- Verify the exact baseline finds the known weighted triangle optimum and reports all enumerated assignments.
- Verify assignment ordering follows qubit 0 as the least-significant bit and equal optima resolve deterministically.
- Verify the graph input is not mutated and each call returns a fresh Hamiltonian.
- Verify invalid vertex counts, empty/malformed edges, invalid endpoints, self-loops, duplicate undirected edges, non-positive/non-finite weights, malformed assignments and more than 20 baseline vertices fail closed.
- Run focused MaxCut tests and full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging checks.
- Keep graph parsing, approximate classical solvers, QAOA parameter optimization, provider execution and performance/quantum-advantage claims out of scope.


## Q5.7 — Quantum chemistry reference examples

- Verify the example builds a fresh two-qubit Pauli Hamiltonian with documented synthetic coefficients and no hidden molecular-integral assumptions.
- Verify the Hartree–Fock reference circuit prepares `|01>` and its exact energy matches the documented fixture value.
- Verify the singlet-style ansatz remains in the one-excitation subspace and the documented reference parameter produces an eigenstate of the fixture Hamiltonian with the expected energy.
- Verify non-finite, boolean and malformed ansatz parameters fail closed.
- Verify the sampled VQE demonstration keeps optimizer, backend, shots, seed and grid resolution explicit; do not assert exact finite-shot energy.
- Run focused Q5.7 tests and the full Python 3.9–3.13 CI matrix, including MPS optional-extra jobs and wheel/sdist packaging checks.
- Explicitly label the fixture as synthetic. Real molecular integrals, basis-set construction, fermion-to-qubit mapping, molecular geometry, chemical accuracy claims and external chemistry-provider integrations remain out of scope.


## Q5.8 — Hybrid QAOA orchestration and benchmarks

- Verify public imports for QAOAResult, HybridBenchmarkCase, HybridBenchmarkReport, HybridClassicalComparison, optimize_qaoa and compare_hybrid_to_classical.
- Verify caller-supplied optimizer receives a scalar objective and flat gamma/beta vector, and its returned parameter count and values are validated.
- Verify a one-edge MaxCut reference reaches the expected sampled cost with explicit maximize sense and backend.
- Verify sampled diagonal I/Z expectation uses the documented q0-least-significant convention, exact requested shot total and valid count keys.
- Verify deterministic repeated execution for the same seed and distinct recorded seed offsets across benchmark repetitions.
- Verify backend identity, capability limits and structural resource estimates are retained.
- Verify explicit classical scalar comparison and fail-closed behavior for invalid references, senses, shots, non-diagonal Hamiltonians and malformed optimizer results.
- Run focused Q5.8 tests and full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging checks.
- Do not infer optimizer choice, provider selection, QPU execution, noise mitigation, confidence intervals, speedup, runtime prediction or quantum advantage.


## Q5.8 — Hybrid QAOA orchestration and benchmarks: verified

- PR #226 merged as `77fcba394e04e857e28df5e07323fcfb53da638a`.
- Post-merge CI run `47759956293`: all ten jobs passed, including Python 3.9–3.13 and five MPS optional-extra jobs.
- Tracker deployment run `47759956284` succeeded.
- Focused Q5.8 tests passed for hybrid MaxCut reference, deterministic seed replay, repeated seed offsets, resource-report serialization, explicit classical comparison, malformed backend counts, capability-limit rejection and invalid optimizer output.
- Wheel/sdist build, audit, clean-install and optional-extra packaging checks passed.
- Resource estimates and durations remain scoped as structural/backend-reported estimates and observed software timings; no physical-QPU performance inference.


## Q6.1 — Target profiles and native-gate compatibility

- Verify public imports for target schema version, profile, issue/report records and validation function.
- Verify compatible native single- and two-qubit circuits pass.
- Verify unsupported gates, insufficient target capacity, missing couplers and unsupported directed CX orientations are reported with stable codes and operation indices.
- Verify target profiles reject malformed gate names, duplicate gates/edges, invalid qubit indices, inconsistent directed connectivity and unsupported schema versions.
- Verify validation is deterministic and does not mutate the circuit or target profile.
- Run focused Q6.1 tests, complete Python 3.9–3.13 CI matrix, MPS optional-extra jobs and wheel/sdist package audit.
- Keep decomposition, routing, scheduling, optimization, vendor selection, calibration inference and physical execution out of Q6.1.


## Q6.2 — Compiler IR and pass pipeline

- Verify Circuit-to-IR-to-Circuit round-trip preserves qubit width, ordered gates, targets and finite rotation angles.
- Verify schema-versioned dictionary interchange is deterministic and rejects unknown/missing fields.
- Verify opcode signatures, arity, parameter counts, finite parameters, unique targets and qubit bounds.
- Verify canonical JSON and SHA-256 content digest are stable across round-trips.
- Verify an empty explicit pipeline is lossless and performs no hidden optimization.
- Verify explicitly supplied passes execute in order and produce deterministic per-pass input/output digests and instruction counts.
- Verify malformed pass declarations, duplicate names, non-IR results and qubit-width changes fail closed.
- Run focused Q6.2 tests, complete Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist package audit.
- Measurement/classical-control IR, basis lowering, routing, scheduling, noise-aware transformations and automatic pass selection remain out of scope.


## Q6.3 — Gate decomposition and connectivity-aware routing

- Verify compilation requires an explicit caller-supplied `TargetProfile`; no vendor or native basis is selected implicitly.
- Verify every emitted operation belongs to the declared native gate set and unsupported decompositions fail with the source operation index and gate name.
- Verify supported identities for single-qubit gates and two-qubit gates preserve unitary behavior up to global phase.
- Verify routing follows only declared couplers, finds deterministic shortest paths, inserts only supported routing operations and rejects disconnected pairs.
- Verify directed CX orientation is respected; unsupported directions are reversed only through a valid, explicitly supported decomposition or rejected.
- Verify logical-to-physical layout is recorded, remains a bijection and is restored when restoration is requested.
- Verify routing and basis translation preserve statevectors up to global phase on small reference circuits, including nontrivial initial states and non-adjacent two-qubit interactions.
- Verify reports distinguish source, decomposed and compiled gate counts, inserted SWAPs and routed operations.
- Verify the input circuit and target profile are not mutated; malformed layouts, duplicate physical assignments and out-of-range indices fail closed.
- Run focused Q6.3 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist package audit.
- Scheduling, duration estimates, noise-aware optimization, vendor adapters and hardware execution remain out of scope.

- Q6.3 latest-head PR CI #47776075231 and post-merge main CI #47779095358 passed all ten matrix jobs; tracker deployment #47779095048 succeeded.


## Q6.4 — Scheduling and resource-aware reports

- Verify scheduling preserves source order for operations sharing a qubit while allowing independent operations to overlap.
- Verify per-operation duration overrides take precedence over gate-name defaults; missing, non-finite, zero, negative and boolean durations fail closed.
- Verify an explicit non-empty time-unit label is required and is retained in the report without conversion or inference.
- Verify named resource capacities serialize operations when saturated and allow declared parallel capacity when available.
- Verify resource assignments reject unknown names, duplicate assignments, invalid indices and non-positive capacities.
- Verify schedule entries report source operation index, gate, targets, start, duration, finish, dependency layer and resource assignments.
- Verify makespan, dependency depth, total gate time, critical-path time, average/peak parallelism and per-resource busy time/peak usage/utilization against hand-calculated fixtures.
- Verify optional TargetProfile validation rejects gate-set, qubit-capacity, coupler and directed-CX incompatibilities.
- Verify empty circuits yield zero-cost reports and scheduling never mutates the source circuit.
- Run focused Q6.4 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist package audit. Latest-head PR #230 CI run #47779920596 passed all ten jobs.
- Durations are caller-provided estimates/inputs, not measured device timings; no hardware scheduler or execution is included.


## Q6.4 — Scheduling and resource-aware reports

- Verify scheduling preserves source order for operations sharing a qubit while allowing independent operations to overlap.
- Verify per-operation duration overrides take precedence over gate-name defaults; missing, non-finite, zero, negative and boolean durations fail closed.
- Verify an explicit non-empty time-unit label is required and is retained in the report without conversion or inference.
- Verify named resource capacities serialize operations when saturated and allow declared parallel capacity when available.
- Verify resource assignments reject unknown names, duplicate assignments, invalid indices and non-positive capacities.
- Verify resource conflicts occurring later within a candidate gate interval are detected, not only conflicts present at its start.
- Verify schedule entries report source operation index, gate, targets, start, duration, finish, dependency layer and resource assignments.
- Verify makespan, dependency depth, total gate time, critical-path time, average/peak parallelism and per-resource busy time/peak usage/utilization against hand-calculated fixtures.
- Verify optional TargetProfile validation rejects gate-set, qubit-capacity, coupler and directed-CX incompatibilities.
- Verify empty circuits yield zero-cost reports and scheduling never mutates the source circuit.
- Run focused Q6.4 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist package audit.
- Durations are caller-provided estimates/inputs, not measured device timings; no hardware scheduler or execution is included.


## Q6.5 — Noise-aware compilation model comparison

- Verify public import of `GateNoiseEstimate`, `NoiseAwareCompilationReport`, `NOISE_COST_SCHEMA_VERSION` and `compare_compilation_noise`.
- Verify source/candidate expected success using the multiplicative independent-gate survival model.
- Verify identical circuits produce zero expected-success/error delta.
- Verify missing gate rates, invalid probabilities, invalid uncertainty and invalid costs fail closed.
- Verify provenance, assumptions, optional cost metadata and schema version serialize deterministically.
- Verify no model defaults, physical improvement claims or hardware execution are introduced.
- Run focused Q6.5 tests and full Python 3.9–3.13 CI matrix, MPS optional-extra jobs and wheel/sdist packaging checks.


## Q6.6 — Logical-qubit and fault-tolerant resource estimation

- Verify public imports and schema version.
- Verify odd-distance search selects the smallest distance meeting the requested block-error target.
- Verify the block logical-error estimate and per-logical/total physical-qubit overhead equations.
- Verify stricter targets and higher physical error do not reduce selected distance or resource overhead under the model.
- Verify max-distance exhaustion reports `target_met=False` rather than success.
- Verify explicit code-family, threshold, prefactor, overhead and provenance requirements; reject invalid model inputs.
- Verify provenance and assumptions serialize; no decoder, hardware or universal-threshold claim is introduced.
- Run focused tests, Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging checks.
- Acceptance evidence: PR #232 merged as `7b6500631c34fc404211d460830741394af1a4d1`; latest-head CI #47797445112 and post-merge main CI #47797719048 passed all ten jobs; tracker deployment #47797718751 succeeded.


## Q6.7 — Syndrome circuits and decoder contracts

- Verify public exports and syndrome schema version.
- Verify one ancilla per check, deterministic data/ancilla index mapping and signed syndrome-bit decoding from terminal simulator bitstrings.
- Verify bit-flip errors trigger the expected Z-check syndrome and phase-flip errors trigger the expected X-check syndrome using the ideal stabilizer simulator.
- Verify pairwise commuting checks are accepted; anti-commuting checks, unsupported Y factors, duplicate names/factors and out-of-range indices fail closed.
- Verify malformed measurement strings and malformed syndrome records are rejected.
- Verify syndrome record serialization preserves check order, outcomes and schema version.
- Verify the decoder protocol requires a callable `decode(record)`, returns a `DecoderResult`, and cannot propose out-of-range or duplicate-qubit corrections.
- Verify decoder metadata is finite JSON-compatible data; no implicit decoder selection or correction application occurs.
- Run focused Q6.7 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging checks.
- Limit claims to ideal X/Z Clifford syndrome-circuit construction and terminal measurements; no noise, mid-circuit feedback, repeated rounds, decoder performance or hardware fault tolerance.
- Acceptance evidence: PR #234 merged as `ea2d5b39177a2788648cedacb734edaab73ff1e1`; PR CI #47799409182 and post-merge main CI #47799646703 passed all ten jobs; tracker deployment #47799646603 succeeded.


## Q6.8 — Integrated compiler/QEC release gate

- Run the synthetic end-to-end source-circuit → versioned compiler IR → explicit pass pipeline → target compilation path.
- Verify IR serialization/digest stability and deterministic pass provenance.
- Verify compiled circuit satisfies caller-declared native gates, connectivity and directed CX constraints.
- Verify source and compiled statevectors have unit fidelity (up to global phase) on the deterministic reference fixture.
- Verify schedule output is deterministic and uses only caller-supplied durations, units and target profile.
- Verify noise comparison consumes explicit caller-supplied rates/provenance and makes no physical-improvement claim.
- Verify ideal syndrome extraction and a caller-supplied fixture decoder integrate with the versioned syndrome record; reject out-of-register corrections.
- Verify logical-resource estimates retain the explicit caller-calibrated code family/model provenance and target-met result.
- Verify assembled canonical JSON evidence is byte-for-byte deterministic across repeated runs.
- Run full Python 3.9–3.13 CI, MPS optional-extra jobs, wheel/sdist package audits, post-merge main CI and tracker deployment.
- Explicitly exclude hardware execution, noisy/repeated-round QEC performance, production decoder performance, universal threshold claims and external qualification. Q6.8 is the final numbered Q6 gate; no Q6.9 is planned.

- Acceptance evidence: PR #236 merged as `1dfe5b585931a19711cbf56cf0fdc5966f28c828`; PR CI #47803174628 and post-merge main CI #47803408705 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47803408656 succeeded.


## Q7.1 — Technology-neutral schematic/netlist foundation

- Verify public API exports and supported schema version.
- Verify components, declared pins, nets and top-level ports validate on a small logical reference design.
- Verify duplicate component references, duplicate pin names, duplicate nets/ports, unknown component/pin/net references, duplicate connections, multiple-net pin assignment and underconnected nets fail closed.
- Verify unconnected pins are surfaced as warnings rather than silently treated as connected.
- Verify properties accept finite JSON-compatible data only.
- Verify strict schema import/export round-trip and deterministic canonical JSON/digest independent of component/net/port insertion order.
- Verify no PDK, electrical, geometric, DRC/LVS or fabrication sign-off is inferred.
- Run focused Q7.1 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging audits.

- Q7.1 acceptance evidence: PR #238 merged as `c77416b0b3cdb8ecb6bc70b64350c1ab7293a6d9`; PR CI #47804649462 and post-merge main CI #47804862841 passed all ten jobs; tracker deployment #47804862649 succeeded.


## Q7.2 — Logical-to-physical placement integration

- Verify public exports and caller-declared component-to-geometry bindings.
- Verify complete logical component coverage; missing or unknown components fail closed.
- Verify only existing qubit/coupler geometry kinds are accepted and unknown geometry identifiers fail closed.
- Verify duplicate component bindings and duplicate geometry assignments fail closed.
- Verify invalid logical netlists and generic layout bounds/spacing violations block placement acceptance.
- Verify extra unbound geometry remains a warning and is not silently assigned.
- Verify resolved geometry and report ordering are deterministic when binding input order changes.
- Verify no component-kind inference, PDK layer assignment, electrical rule evaluation, DRC/LVS or fabrication-readiness claim is introduced.
- Run focused Q7.2 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging audits.

- Q7.2 acceptance evidence: PR #240 merged as `52f4164e77a18715a0240310f65510ca5c2102cd`; PR CI #47805965189 and post-merge main CI #47806190987 passed all ten jobs; tracker deployment #47806191102 succeeded.


## Q7.3 — Versioned PDK import and technology-layer metadata

- Verify public API exports and strict PDK manifest schema version.
- Verify explicit PDK identifier, revision, units, source provenance and technology-layer declarations.
- Verify layer number/datatype values are non-negative integers and purposes are explicit.
- Verify duplicate layer names and duplicate numeric layer/datatype mappings fail validation.
- Verify empty layer maps fail validation and layer insertion order does not change canonical JSON/digest.
- Verify finite JSON-compatible metadata only; reject unknown/missing schema fields and malformed JSON.
- Verify caller-declared provenance is not represented as independently authenticated and no rule-deck/DRC/LVS/foundry sign-off is inferred.
- Run focused Q7.3 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging audits.

- Q7.3 acceptance evidence: PR #242 merged as `082fc0c09f1ab9fdd213b05a182b2f6b1999df60`; PR CI #47807362503 and post-merge main CI #47807599151 passed all ten jobs; tracker deployment #47807599056 succeeded.


## Q7.4 — Design-rule metadata and provenance

- Verify public exports and strict design-rule deck schema version.
- Verify each rule has explicit positive finite value, unit, type, scope, severity and source reference.
- Verify global/layer/layer-pair scope has the correct number of layer references.
- Verify design-rule deck binds to the exact Q7.3 PDK manifest digest and PDK identity/revision.
- Verify duplicate rule IDs, empty decks, unknown layer references and PDK digest mismatches fail validation.
- Verify missing PDK manifest is surfaced as a warning and not silently treated as cross-checked.
- Verify canonical rule ordering, strict schema round-trip and stable SHA-256 digest.
- Verify no geometry evaluation, DRC/LVS execution or foundry sign-off is implied.
- Run focused Q7.4 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging audits.

- Q7.4 acceptance evidence: PR #244 merged as `edad9ee1bcb490207c90ff39ba481acc7a724091`; PR CI #47808848493 and post-merge main CI #47809092296 passed all ten jobs; tracker deployment #47809092174 succeeded.


## Q7.5 — DRC/LVS adapter contracts

- Verify public exports for schema version, adapter protocol/capabilities, request/result/artifact/report and runner.
- Verify DRC requires a valid rule deck bound to the exact supplied PDK manifest and LVS requires explicit layout and netlist SHA-256 digests.
- Verify request digest deterministically covers operation, design identity/revision, PDK digest, layout/netlist/rule-deck digests and canonical options.
- Verify only the explicitly supplied adapter is invoked; unsupported operations do not call the adapter.
- Verify adapter ID/version, underlying tool name/version, operation and request digest must match exactly.
- Verify passed, violations, failed, cancelled and unknown statuses remain distinct; violations and non-passed statuses never become passes.
- Verify report artifacts are required for completed pass/violation outcomes and log artifacts are required for every provider result; malformed digests and inconsistent violation counts fail closed.
- Verify provider exceptions, malformed return types and identity/digest mismatches produce rejected reports without fallback.
- Verify result digest and evidence references are deterministic; document that declared artifact hashes do not authenticate artifact bytes or provider execution.
- Run focused Q7.5 tests, full Python 3.9–3.13 CI, MPS optional-extra jobs and wheel/sdist packaging audits.
- No concrete vendor adapter, DRC/LVS engine, rule-deck parser, subprocess execution, physical geometry verification or foundry sign-off is included.


- Q7.5 acceptance evidence: PR #247 merged as `9f9bbefe7157d4718968e6416fd881d407e11c5e`; PR CI #47812315724 and post-merge main CI #47812531553 passed all ten jobs; tracker deployment #47812531583 succeeded.

## Q7.6 — Validated geometry and GDSII/OASIS export boundary

- Validate explicit mapping for every present geometry kind to an existing PDK layer and exact purpose.
- Reject missing/duplicate geometry mappings, unknown layers, invalid PDK manifests and unit mismatch; do not infer unit conversion.
- Validate existing generic layout bounds/spacing and coupler width bounds.
- Verify optional design-rule metadata binds to the exact PDK digest while confirming its numeric values are not evaluated by this layer.
- Verify deterministic canonical geometry digest across insertion order.
- Reject export requests without a passing geometry report or with unsupported formats.
- Exercise explicit adapter capability selection, exact request/tool identity, adapter exceptions, unknown/failed statuses and malformed artifacts.
- Confirm no implicit writer, artifact-byte validation, DRC/LVS execution or foundry sign-off is claimed.
- PR acceptance evidence: run [#47818409897](https://github.com/purple-idiot/purpleidiot/actions/runs/47818409897) passed all ten jobs across Python 3.9–3.13, MPS optional extras and wheel/sdist packaging audits; post-merge main CI #47819608073 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47819607998 succeeded.


## Q7.7 — Multiphysics and packaging adapter contracts

- Construct explicit electromagnetic, optical, thermal and packaging requests; require package profile only for packaging.
- Reject missing/invalid geometry or PDK digests, empty provenance, non-finite JSON inputs and malformed metadata.
- Verify canonical request digest stability across mapping insertion order.
- Verify adapter capability declarations and per-analysis required input checks fail closed.
- Verify completed results require report/package-report and reproducibility log artifact references.
- Verify selected adapter identity, analysis kind and exact request digest; reject mismatches, unsupported kinds, malformed results and provider exceptions.
- Confirm the contract does not ship a solver, infer domain units/material properties, fetch artifact bytes or imply physical/package qualification.


## Q7.8 — Integrated physical-design/manufacturability release gate

- Verify the default required Q7 evidence categories cover netlist, placement, PDK, rule deck, geometry, DRC, LVS, export, packaging, regression, package audit, independent review and foundry sign-off.
- Reject a request that omits any mandatory Q7 core evidence category or duplicates/introduces unsupported categories.
- Verify complete synthetic evidence passes only as an internally consistent evidence checklist; missing required or failed evidence blocks.
- Reject duplicate evidence IDs and exact design ID/revision and PDK ID/revision/digest mismatches.
- Require source, artifact reference, SHA-256 and non-empty finite JSON provenance for each evidence record.
- Require independent-review and foundry-signoff records to declare independence; document that this declaration is not authenticated.
- Verify optional EM/optical/thermal evidence can be explicitly added to a release request.
- Verify canonical evidence ordering and bundle SHA-256 remain stable across input ordering.
- Confirm the report does not imply tool execution, artifact-byte verification, real PDK fixture, foundry acceptance or manufacturing authorization.
- Run focused Q7.8 tests, Python 3.9–3.13 CI, MPS optional-extra jobs, wheel/sdist package audit, post-merge main CI and tracker deployment.


## Q8.1 — Instrument Adapter SDK

- Verify public imports for the instrument schema version, capability and identity records, request/measurement/result records, adapter protocol, runner, timeout/error types and deterministic simulator.
- Verify capability schema, non-empty unique operations, required safety checks, finite positive timeout limits and cancellation declaration.
- Verify requests require operator and authorization identifiers, finite JSON-compatible parameters/provenance, a positive finite timeout and unique safety-check declarations.
- Verify measurements reject non-finite values and negative uncertainty; execution results require timezone-aware timestamps, supported status values and typed measurement records.
- Verify the runner fails closed without an explicitly supplied adapter and enforces connect/identify/configure/execute/disconnect lifecycle.
- Verify declared instrument identity and model match the identity returned by the connected adapter.
- Verify unsupported operations, adapter timeout excesses and missing required safety checks are rejected before execution.
- Verify timeout invokes adapter cancellation when declared; verify mismatched request/instrument identity, failed/cancelled status and empty completed measurements are rejected.
- Verify deterministic simulator results are explicitly labelled software simulation and are never represented as physical measurements.
- Verify Quenting remains opt-in and has no TACTO import dependency.
- Run focused Q8.1 tests, the full Python 3.9–3.13 CI matrix, all MPS optional-extra jobs, wheel/sdist package audits, post-merge main CI and tracker deployment.
- Do not claim a vendor integration, physical device connection, hardware execution, authenticated operator identity or independently verified safety interlock.


### Q8.1 CI evidence

- Corrected-head PR CI run [#47827097952](https://github.com/purple-idiot/purpleidiot/actions/runs/47827097952) passed all ten jobs: five full build/test matrix jobs for Python 3.9–3.13 and five MPS optional-extra jobs.
- Python 3.11 full repository suite: 1,331 tests, 23 skipped, all passing; the Q8.1 instrument SDK module contributed 22 passing tests.
- Wheel/sdist package-content audits, clean installation checks and optional-extra package checks passed.


### Q8.1 post-merge verification

- PR #252 squash-merged as `6869cb61096a36dc874dd36e518ad47ed87feef5`.
- Post-merge main CI run [#47827729949](https://github.com/purple-idiot/purpleidiot/actions/runs/47827729949) passed all ten Python 3.9–3.13 and MPS optional-extra jobs.
- Tracker publication PR #253 CI [#47828151636](https://github.com/purple-idiot/purpleidiot/actions/runs/47828151636) passed all ten jobs; the PR merged and hosted tracker deployment [#47828510467](https://github.com/purple-idiot/purpleidiot/actions/runs/47828510467) succeeded. Post-publication main CI [#47828510360](https://github.com/purple-idiot/purpleidiot/actions/runs/47828510360) passed all ten jobs.
- Q8.1 acceptance is verified; Q8.2 remains planned and is not started by this checkpoint.


## Q8.2 — Experiment Scheduler

- Verify public exports for scheduler schema version, scheduler, immutable job snapshot and SQLite store.
- Verify lower integer priority values run first and equal-priority jobs preserve FIFO sequence.
- Verify requests may be persisted before start and queued requests recover after scheduler restart.
- Verify operator, authorization ID, safety-check declarations, parameters and provenance survive persistence and are forwarded through the Q8.1 runner.
- Verify execution requires an explicitly supplied Q8.1 runner that is already connected; scheduler must not discover, connect or select hardware.
- Verify one worker serializes jobs for the selected instrument.
- Verify queued cancellation prevents execution and active cancellation reaches the Q8.1 adapter cancellation hook.
- Verify completed typed measurements/results survive store close/reopen and rehydrate with provenance intact.
- Verify failures persist sanitized diagnostics without provider exception text.
- Verify running jobs interrupted by process restart become failed and are never automatically replayed.
- Verify duplicate request IDs, invalid priorities, invalid state transitions and operations on a closed store fail safely.
- Run focused Q8.2 tests, full Python 3.9–3.13 CI, all MPS optional-extra jobs, wheel/sdist audits, latest-head PR checks, merge, post-merge main CI and tracker deployment.
- Explicitly document that the scheduler is single-process/single-instrument and does not provide distributed queue semantics or exactly-once physical execution.


### Q8.2 initial CI evidence

- PR CI run [#47829492248](https://github.com/purple-idiot/purpleidiot/actions/runs/47829492248) passed all ten jobs: Python 3.9–3.13 full build/test and package checks, plus all five MPS optional-extra jobs.
- Python 3.11 full repository suite: 1,344 tests, 23 skipped; all 13 focused Q8.2 scheduler tests passed.
- Wheel/sdist package-content audits, clean installs and optional-extra package checks passed.
- This run validates the initial PR head. Final acceptance still requires latest-head CI, merge, post-merge main CI and hosted tracker deployment.


### Q8.2 latest-head CI evidence

- Final latest-head PR CI run [#47830157305](https://github.com/purple-idiot/purpleidiot/actions/runs/47830157305) passed all ten jobs: five Python 3.9–3.13 full build/test and package-audit jobs, plus all five MPS optional-extra jobs.
- Python 3.11 full repository suite: 1,347 tests, 23 skipped; all 16 focused Q8.2 scheduler tests passed, including single-worker serialization, authorization/safety metadata forwarding and invalid state-transition checks.
- Wheel/sdist package-content audits, clean installs and optional-extra package checks passed.
- Merge, post-merge main CI and hosted tracker deployment remain pending.


### Q8.2 post-merge verification

- PR #254 squash-merged as `304df12767b2058784ad10c2f92a80a04dccdb67`.
- Final latest-head PR CI [#47830502359](https://github.com/purple-idiot/purpleidiot/actions/runs/47830502359) passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI [#47830766914](https://github.com/purple-idiot/purpleidiot/actions/runs/47830766914) passed all ten jobs.
- Python 3.11 full suite: 1,347 tests, 23 skipped; all 16 focused Q8.2 tests passed.
- Hosted tracker deployment [#47830767063](https://github.com/purple-idiot/purpleidiot/actions/runs/47830767063) succeeded.
- Q8.2 acceptance is verified. Q8.3 was the next milestone at this checkpoint and has since been verified; see the Q8.3 evidence section above.


## Q8.4 hardware-in-the-loop acceptance

- Simulator mode must accept only `execution=software_simulation` provenance.
- Provider-sandbox mode is disabled by default and requires explicit opt-in plus `execution=provider_sandbox`.
- Live hardware mode is disabled by default and requires explicit opt-in, the exact acknowledgement constant and `execution=live_hardware`.
- Every suite requires an already-connected Q8.1 runner and exact provider/device/identified-instrument agreement.
- Required measurements must be present, use exact unit strings and satisfy caller-supplied inclusive bounds. Per-case failures do not prevent later cases from running; cancellation propagates.
- Provider exception text is not copied into suite diagnostics. Adapter-reported classification is not independently authenticated.
- No vendor sandbox, live instrument, physical safety interlock or independent hardware qualification is part of core CI.


## Q8.4 verification record

PR #256 is merged. Latest-head PR CI #47845949520 passed all ten jobs. Post-merge main CI #47850705523 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs. Hosted tracker deployment #47850705343 succeeded on attempt 2. Core CI used software tests; no physical hardware, vendor sandbox or independent hardware qualification is claimed.


## Q8.5 security, credentials and audit acceptance

- Credential references contain opaque provider-scoped handles only; secret values must not be serialized into request metadata, logs or audit records.
- Grants must exactly match principal, provider, resource and authorization ID; the requested operation must be explicitly granted; required scopes must be a subset of granted scopes; expired grants fail closed.
- A credential reference provider must exactly match the requested provider. No default provider, wildcard scope, discovery or fallback is permitted.
- The host resolver is called only after authorization succeeds and the allowed decision is durably audited. Audit write failure must prevent resolution; resolver failures must produce sanitized diagnostics and a denial/failure audit event.
- Credential leases must have redacted string/repr output, explicit reveal and close behavior, and reject reveal after closure or expiry. Python immutable-string zeroization is not guaranteed and must remain a documented limitation.
- Audit events must include actor, action, resource, decision, reason code, correlation ID and timestamp; recursively sensitive fields and common inline bearer/token/key forms must be redacted before persistence.
- SQLite audit storage must use WAL/FULL durability, append-only UPDATE/DELETE triggers, deterministic canonical event JSON, a linked SHA-256 digest chain and a verification API. Tests must cover persistence, append-only behavior and tamper detection.
- Local SQLite/hash-chain guarantees do not replace external digest anchoring, host IAM, SSO, HSM, secret rotation, identity proof or production audit retention.
- Acceptance requires focused Q8.5 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.


## Q9.1 characterization template acceptance

- Standard catalog exposes T1 relaxation, T2 Ramsey, gate-sequence fidelity, readout assignment for both basis states and caller-parameterized calibration drift.
- Plan builder returns existing `ExperimentPlan` / `ExperimentSpec` values and preserves caller context and explicit units.
- Required context, finite JSON values, reserved metadata, unique/ordered sweep points, type/range constraints and 10,000-point maximum are validated.
- Custom templates may be registered without selecting a provider or device.
- Template construction must not execute, schedule, connect to or discover an instrument. Physical/sandbox/simulated provenance remains the execution layer's responsibility.
- Acceptance requires focused Q9.1 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge CI and tracker deployment.


## Q9.2 statistical analysis acceptance

- Weighted least squares uses inverse-variance weights for caller-supplied positive standard deviations; without supplied uncertainties, equal weights and residual-variance covariance are used.
- Constant-versus-linear model comparison uses small-sample corrected AIC (AICc), with known-variance and estimated-variance likelihood paths; fewer than five observations are rejected.
- Two-sided confidence intervals use Student-t critical values and residual degrees of freedom; exponential signal uncertainties are propagated to log space.
- Results expose coefficient/time-constant standard errors, confidence intervals, weighted R-squared, residual RMS, maximum absolute standardized residual, chi-square and reduced chi-square.
- A confidence interval for time constant reports a null upper endpoint if the slope interval reaches/crosses zero; this denotes an unbounded upper interval, not a finite estimate.
- The current exponential model is single-exponential, zero-baseline and log-linear. Offset/multi-exponential/correlated-noise models remain limitations, not implied capabilities.
- No instrument execution or data provenance relabeling occurs in the analysis layer.
- Acceptance requires focused Q9.2 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.


## Q10.2 process traveler and operator evidence acceptance

- Process routes are immutable, versioned revisions with unique step IDs and contiguous ordered sequence numbers. New revisions append sequentially; prior revisions remain queryable and executions bind to the exact revision used.
- Each step declares whether an operator, approval reference and specific evidence types are required. Completion/rework is rejected when required references are absent.
- Operator evidence records preserve source reference, capture actor/time, evidence classification, optional SHA-256 content digest and finite JSON metadata. Evidence classification is explicit; no evidence is authenticated or reclassified by this module.
- Execution records preserve route/revision/step/entity identity, operator, timestamps, status, evidence references, approval reference, source, deviation reference and rework linkage.
- Deviation/skipped states require a deviation reference. Rework must point to a prior failed/deviation/skipped execution for the same route revision, step and entity.
- IDs are append-only and unique. Timestamps must include a timezone; completion cannot precede start. Canonical JSON export/restore verifies SHA-256 integrity and revalidates all references.
- Acceptance requires focused Q10.2 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- No equipment dispatch, live operator authentication, approval workflow, MES connection, database persistence or production authorization is implied.


## Q10.3 defect taxonomy and failure-analysis acceptance

- Defect categories use unique IDs and controlled unique codes; optional child categories must reference a previously registered parent.
- Nonconformance records must reference a registered category and retain subject, detection actor/time, source, explicit evidence classification and optional process-traveler execution reference.
- Failure-analysis observations use controlled observation types and preserve finding, analyst/time, source, evidence references and evidence classification.
- Containment records preserve action, owner, affected subject references, source and optional completion time; completion cannot precede opening.
- Corrective/preventive action references use controlled action types and preserve external reference, description, owner, timestamp and source. They do not execute an external CAPA workflow.
- Record IDs are append-only and unique; all observation, containment and action references must resolve to an existing nonconformance. Metadata is finite JSON-compatible data and timestamps include a timezone.
- Canonical JSON export/restore verifies schema version, SHA-256 digest and all category/nonconformance references.
- Acceptance requires focused Q10.3 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- No automated root-cause inference, evidence authentication, QMS workflow, disposition decision, MES integration, database persistence or production authorization is implied.

## Q10.4 statistical process and yield control acceptance

- Process measurements preserve unique IDs, exact metric/unit, finite value, timezone-aware observation time, source reference, explicit evidence classification, optional lot/wafer/die/process-step references and finite JSON metadata.
- Measurement IDs and first-pass yield observation IDs are append-only and unique. Each subject can have only one first-pass outcome; outcomes are pass, fail, rework or scrap.
- Individuals/moving-range control charts sort by observation time, require one exact metric/unit, estimate sigma using average moving range divided by d2=1.128, and report caller-selected rules: point beyond 3 sigma, eight on one side, six trending, two of three beyond 2 sigma, and four of five beyond 1 sigma.
- Capability summaries require explicit lower/upper specification limits and at least two observations; Cp/Cpk use overall sample standard deviation and state this method explicitly. They are descriptive, not a within-subgroup capability study or qualification.
- Yield summaries report pass/total first-pass yield, outcome counts and a Wilson confidence interval at an explicit confidence level, overall or for one exact lot.
- Exact units are never converted; records from different metrics/units cannot be combined. Evidence classification and provenance are retained and never inferred or upgraded.
- Canonical JSON export/restore verifies schema version, SHA-256 digest, record schemas and duplicate/reference constraints.
- Acceptance requires focused Q10.4 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- No automatic process adjustment, root-cause inference, evidence authentication, lot disposition, production release, MES connection or certification is implied.


## Q11.4 background job lifecycle acceptance

- Job records are project-scoped and durable across Studio restarts, preserving an immutable input snapshot, type, idempotency key, status, progress, worker ownership and timestamps.
- Jobs are queued on creation and never dispatched automatically. A worker must explicitly claim a job; only its owning worker may update progress, acknowledge cancellation or finish it.
- Cancellation before claim is terminal immediately. Cancellation during execution is cooperative and remains pending until the owning worker acknowledges it.
- On process restart, running or cancellation-pending jobs become interrupted and require explicit operator review. No in-flight operation is automatically replayed.
- Jobs marked as requiring external operations cannot be requeued after interruption; external side effects must be reconciled manually.
- Validate project isolation, archived-project rejection, finite JSON input, size limits, idempotency behavior, invalid transitions, worker ownership, restart recovery and API/UI routes.
- Acceptance requires focused Q11.4 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- No worker scheduler, automatic dispatch, external adapter execution, distributed queue, lease expiry/reassignment or exactly-once execution guarantee is implied.

## Q10.5 reliability, qualification and integration acceptance

- Reliability test plans preserve product/revision identity, sample roster, exact exposure unit, explicit stress conditions, acceptance criteria, source, actor, timestamp and evidence classification. Plan revisions are append-only and sequential.
- Exposure records are unique and bound to a declared sample and plan unit. Failed samples require a failure mode; non-failure observations are treated as censored exposure. Summaries report sample count, total exposure, failures, censored samples, observed failure rate and descriptive MTBF only; no acceleration factor, lifetime distribution or field-life extrapolation is inferred.
- Qualification plans preserve product/revision, standard references and controlled requirement IDs/evidence kinds. Evidence is append-only, source-linked, explicitly classified and may carry an artifact SHA-256 reference.
- The qualification gate fails closed for missing evidence, failed evidence, product/revision mismatch or missing required independent review. A passing gate means evidence completeness only; it is not certification, foundry sign-off or production release.
- Adapter capabilities declare system type, supported operations and schema versions. Requests carry an explicit authorization reference, idempotency key and payload digest; results preserve external reference, response digest, source and evidence classification. The validator checks identity/capability consistency only and performs no network or external I/O.
- Canonical JSON export/restore verifies schema version, SHA-256 integrity and referential constraints. All timestamps are timezone-aware; numeric values and metadata must be finite/JSON-compatible.
- Acceptance requires focused Q10.5 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- No test execution, accelerated-life model, automatic qualification, evidence authentication, MES/foundry connection, production authorization or certification is implied.


## Q11.5 adapter management and integrated release-gate acceptance

- Adapter inventory is durable, atomic and strict-schema; IDs, adapter kinds, states, capabilities and permission lists are validated. Unknown fields, duplicate IDs/permissions and unsupported operation grants are rejected.
- Adapter selection is persisted and explicit. Only an adapter declared `configured` may be selected; offline, blocked and disabled records cannot be selected. No automatic fallback occurs.
- Credential values are never accepted; only an optional opaque credential reference is stored. Provider packages are not imported, credentials are not resolved and no network/device operation is performed.
- The local release gate fails closed until an explicitly selected configured adapter has at least one allowlisted operation permission. Its successful state is `ready_for_operator_review`, not physical connectivity, authorization, certification or production readiness.
- API tests cover registration, listing, selection, release-gate state, invalid permissions, rejected secret fields and UI route availability. Store tests cover persistence, explicit selection, state changes, permission validation, selection clearing and missing records.
- UI tests verify packaged HTML/JS assets, associated labels, live status regions, keyboard-operable native controls and release-gate interaction hooks.
- Acceptance requires focused Q11.5 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- No dynamic plugin loading, secret-manager integration, provider connection, adapter execution, remote multi-user authorization or production release approval is implied.


## Q12.1 reference platform and design baseline acceptance

- The approved reference case is one provider-neutral two-qubit superconducting (transmon-family) software design. This is an explicit reference-case choice, not a Quenting-wide platform default.
- The versioned baseline binds a supported platform ID, schema-validated parameter values, explicit units for every numeric parameter, stable design ID/revision, qubit count and connectivity.
- The versioned logical netlist must pass existing structural validation. The technology-neutral layout must pass generic geometry validation; layout qubit IDs/count and coupler connectivity must agree with the declared device.
- Toolchain identity must include Quenting version and supported Python range. Vendor, foundry, PDK and instrument dependencies must each have an explicit state; no external provider is inferred or contacted.
- The Q12.1 reference fixture must be classified synthetic. Reject any attempt to label its synthetic parameters as measured evidence.
- Canonical serialization and SHA-256 digest must be deterministic for equivalent connectivity ordering. Validation reports identify errors and state that the check is software/structural only.
- Focused tests cover valid baseline, deterministic digest, unsupported platform, parameter/unit mismatch, missing or invalid dependency declarations, netlist/layout contract failures, layout/connectivity mismatch, synthetic evidence classification and invalid input types.
- Acceptance requires focused Q12.1 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.
- Q12.1 does not execute hardware, submit fabrication, claim DRC/LVS sign-off, perform lab characterization or authorize qualification/production.


## Q12.2 design-to-compile workflow integration acceptance

- The public `run_reference_design_workflow` API requires a validated Q12.1 baseline, an explicit circuit and an explicit `TargetProfile`. Circuit width, target width and target connectivity must match the baseline exactly; no default target or provider is inferred.
- The metadata-only `DeviceModel` binding must retain the baseline platform, connectivity, T1/T2 values, design revision, baseline digest and synthetic evidence classification. It must explicitly report that no physics solver ran.
- Existing `compile_circuit_for_target` must produce a compiled circuit using only the caller-declared native gate set; source and compiled IR digests are recorded.
- Ideal state-vector simulation must use explicit shot count and seed, produce deterministic outputs for identical inputs and retain a statevector digest. No noise model is inferred from T1/T2.
- Stage records must cover baseline validation, model binding, target binding, compilation and simulation with honest statuses, evidence classifications and input/output digests.
- Physical DRC/LVS and lab characterization remain blocked while PDK/DRC-LVS engine and instrument are unselected. No hardware execution, foundry interaction or physical sign-off is implied.
- Focused tests cover successful Bell-circuit workflow, native-gate output, metadata-only model binding, deterministic digest, seed sensitivity, invalid baseline/target/connectivity/width, directed-connectivity rejection and invalid shots/seed.
- Acceptance requires focused Q12.2 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.


## Q12.3 layout and physical-verification handoff acceptance

- The handoff must bind the exact Q12.1 design ID, revision and baseline digest to a Q12.2 workflow whose canonical digest is revalidated before use.
- Require source/compiled IR digests and explicit one-to-one bindings for every logical netlist component to a unique existing qubit/coupler geometry object. Missing, duplicate, unknown or mismatched bindings fail closed.
- Generic layout bounds and circular-footprint spacing checks must pass before a handoff is returned. Their pass status must not be described as PDK DRC.
- Produce deterministic, digest-bound technology-neutral JSON layout and SVG preview artifacts, placement report, ordered stage records and an overall handoff digest.
- PDK manifest/layer mapping, PDK-bound design-rule deck, GDSII/OASIS writer, physical DRC, LVS and foundry sign-off must remain visibly blocked when not selected and executed. No synthetic pass or fabrication-ready claim is permitted.
- Focused tests cover matching/mismatched workflow identity, workflow digest tampering, explicit binding completeness/uniqueness, deterministic artifact and handoff digests, stage ordering, and blocked external dependencies.
- Acceptance requires focused Q12.3 tests, full Python 3.9–3.13 CI, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and tracker deployment.


## Q15.2 — Engineering intake and approved requirements

- Case creation preserves the exact objective and begins with no inferred requirements.
- Discovery answers are explicit, timestamped, actor-labelled and revisioned; repeated answers append history.
- Reference-profile discovery does not select a default. Unsupported or omitted profile IDs fail closed.
- Every proposal begins pending. Design name and explicit decisions are required before an approved requirements document is emitted.
- Rejecting a required reference-profile item blocks approval; optional rejected proposals are excluded from the approved set.
- Decision history is append-only, revision ordered, timezone-aware and preserved by serialization/reconstruction.
- Approved requirements documents have a SHA-256 content digest and remain distinct from chip specifications, physical layouts and solver results.
- Studio persistence writes every case/proposal mutation as a new project-scoped result artifact with parent linkage; cross-project artifact use is rejected.
- Studio API tests cover objective intake, answer capture, profile selection, name save, Yes/No decisions, approval, listing, restart persistence and invalid inputs.
- Studio page and JavaScript asset are served from the packaged local Studio application.
- External hardware, PDK, DRC/LVS, EM, QPU, fabrication and qualification stages remain unclaimed until real external execution evidence exists.


## Q15.3 — Requirements-to-chip-specification generation

- Reject an unapproved, incomplete or tampered requirements document.
- Validate the approved profile ID/name, canonical requirement catalogue, digest and final decision-history state.
- Require an explicit parameter source; no default is permitted.
- Generate only the supported two-qubit transmon reference profile with `synthetic_reference` values.
- Bind approved-requirements digest, proposal ID and case ID into chip-specification provenance.
- Preserve unselected substrate, junction process and PDK assumptions.
- Confirm structural geometry validation passes while retaining warnings that process design rules, minimum clearance, impedance, EM and thermal checks were not run.
- Persist the chip specification as an immutable project artifact parent-linked to the exact approved proposal.
- Repeated generation for the same proposal artifact and parameter source is idempotent.
- Studio requires an unchecked explicit consent control before using synthetic values and displays the values before generation.


## Q15.4 — Structural physical layout integration

- Reconstruct the chip specification from the exact project artifact and reject stale/cross-project source artifacts.
- Run structural geometry validation before compilation; do not persist a layout if validation fails.
- Verify deterministic canonical JSON/SVG output and source specification digest.
- Persist the physical layout as a parent-linked immutable project artifact.
- Verify repeat compilation for the same specification artifact is idempotent.
- Verify saved layout metadata and SVG survive Studio restart.
- Verify the Studio preview is sandboxed and displays the structural validation warnings.
- Preserve the explicit boundary that structural validation is not PDK DRC/LVS, spacing/overlap, impedance, EM, thermal, mask or fabrication validation.


## Q15.5 — PDK manifest and GDSII handoff

- Validate imported PDK manifest schema, units, layer identities and digest; reject invalid manifests.
- Mark the built-in reference map as synthetic and not-for-fabrication.
- Require explicit geometry-role bindings for every used physical layer role.
- Reject missing roles, duplicate bindings, unknown layer names and purpose mismatches.
- Generate deterministic GDSII bytes and verify the in-process record structure, cell identity, layer counts and byte digest.
- Persist the export with exact layout and PDK manifest lineage; repeated identical exports are idempotent.
- Verify GDSII bytes survive project restart and can be downloaded.
- KLayout host read-back must report passed/not_available/failed distinctly; executed reports persist as parent-linked evidence, while not_available means no execution occurred. It must never be confused with DRC/LVS.
- Do not report process-specific DRC/LVS, EM, thermal or fabrication acceptance without trusted external decks and evidence.


## Q15.6 — Ideal transmon spectrum analysis

- Require a synthetic-reference ChipSpecification and reject unsupported parameter provenance.
- Derive EJ/EC from each transmon's target frequency and negative anharmonicity using the documented leading-order approximation.
- Run the exact charge-basis solver with recorded charge offset, cutoff and level count.
- Verify numerical convergence and preserve predicted transition frequencies, anharmonicity and residuals.
- Do not mark target matching or fabrication validation as passed merely because the numerical solver converged.
- Persist per-design physics analysis as an immutable project artifact parent-linked to the exact chip specification.
- Verify repeat analysis with identical inputs/settings is idempotent and survives restart.
- Preserve explicit exclusions for coupled-chip behavior, resonators, losses, drive, EM, thermal and fabrication.


### Q15.6 parameter-fit extension

- Start from the documented leading-order EJ/EC estimate and fit the exact charge-basis transition frequency and anharmonicity with finite-difference Newton/backtracking.
- Enforce positive EJ/EC candidates and deterministic stopping criteria.
- Verify each fitted residual is within the configured tolerance when convergence is reported.
- Report non-convergence honestly if the Jacobian is singular, backtracking cannot improve the fit, or the iteration limit is reached.
- Persist the fit as an immutable, idempotent project artifact parent-linked to the exact chip specification.
- Preserve the boundary that only isolated-transmon circuit parameters are optimized; no coupler, readout, layout, PDK, EM or fabrication variables are optimized.


## Q15.6 — Host-configured process DRC

- Reject execution when required host configuration is absent.
- Block execution when the configured approved PDK digest differs from the selected manifest digest.
- Never accept executable or deck paths from the HTTP request body.
- Verify the DRC runner receives the exact GDSII bytes, layout identity and matching PDK manifest.
- Preserve report bytes and verify their digest; bind evidence to source GDSII, layout, PDK and deck digests.
- Verify failed execution is distinguishable from successful deck execution.
- Ensure successful execution is labelled as requiring report review, not zero violations or sign-off.
- Verify UI can download the report and displays blocked/not-configured outcomes.


## Q15.7 — Reproducible pre-foundry handoff package

- Reject cross-project or broken parent lineage between approved proposal, chip specification, layout, PDK and GDSII export.
- Include the exact approved case/proposal, specification, layout JSON/SVG, PDK manifest, GDSII bytes and all available linked verification/physics reports.
- Verify the manifest records source artifact IDs/content digests and each packaged file's SHA-256 and byte count.
- Verify the ZIP is deterministic for identical source artifacts and idempotent across repeated builds.
- Run the existing physical-design release gate with the full required evidence set; missing DRC interpretation, LVS, independent review and foundry sign-off must remain blocked.
- Verify the Studio can list packages and download the exact ZIP bytes.
- Reject packages exceeding the bounded result-store payload size with a clear error; never truncate or omit files silently.
- Verify the archive is described as a pre-foundry handoff, not foundry release or fabrication authorization.
