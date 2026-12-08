# Quenting Product Roadmap

Last reviewed: 2026-12-07
Status convention: **Planned** = not started; **In progress** = active implementation; **Implemented** = code exists but phase acceptance is pending; **Verified** = tests and acceptance evidence recorded; **Blocked** = external dependency prevents completion.

This roadmap is an engineering plan, not a claim that physical quantum hardware, foundry processes or production qualification are already available. Quenting remains independent of TACTO.

## Product vision

Quenting is intended to become an end-to-end quantum-computing engineering environment: architecture selection, algorithm development, physical modelling, simulation, compilation, chip design, laboratory operation, characterization and manufacturing intelligence.

## Delivery principles

1. Deliver each phase as a small, reviewable increment with its own tests and documentation.
2. Keep mathematical simulation distinct from measured hardware behavior.
3. Never claim physical accuracy without validation against authoritative device data and measurements.
4. Use provider-neutral interfaces; vendor integrations are optional adapters.
5. Keep expensive dependencies optional; preserve a usable dependency-free core.
6. Do not generate foundry-ready or production-ready claims from generic geometry or simulated data.
7. Every phase must update the progress register, test plan, API docs and this roadmap as applicable.
8. Preserve backwards compatibility or document migration when public APIs change.

## Phase plan

| Phase | Scope | Priority | Initial status |
|---|---|---:|---|
| Q0 | Baseline audit, architecture boundaries, acceptance framework | P0 | Verified |
| Q1 | Simulation correctness, performance baselines and extensible backend contracts | P0 | Verified |
| Q2 | Advanced simulation: sparse states, tensor networks, stabilizer and optional GPU backend | P0 | Verified — Q2.1–Q2.3 and Q2.5 accepted; Q2.4 GPU provider remains optional |
| Q3 | Platform physics and device digital-twin foundations | P0 | Verified — original Q3.1–Q3.12 accepted; Q3.12 compatibility enforcement follow-up merged and CI passed |
| Q4 | Pulse/control engineering and calibration-aware simulation | P1 | Verified |
| Q5 | Quantum algorithms, hybrid workflows and resource estimation | P1 | Verified |
| Q6 | Hardware-native compilation and error-correction resource modelling | P1 | Verified — Q6.1–Q6.8 accepted; final numbered Q6 checkpoint |
| Q7 | Physical design and EDA/PDK integration | P1 | Verified — Q7.1–Q7.8 merged and accepted; final numbered Q7 checkpoint |
| Q8 | Laboratory automation and real QPU/instrument adapters | P1 | In progress — Q8.1–Q8.4 verified; Q8.5 active (final numbered Q8 milestone) |
| Q9 | Characterization, calibration intelligence and benchmarking | P1 | Planned |
| Q10 | Manufacturing, wafer/die traceability, yield and quality analytics | P2 | Verified — Q10.1–Q10.5 complete; final Q10 checkpoint |
| Q11 | Unified Quenting Studio and project lifecycle | P1 | In progress — Q11.1–Q11.4 verified; Q11.5 active (final milestone) |
| Q12 | Integrated reference workflow and external qualification evidence | P0 | Planned |

### Q0 — Baseline audit and acceptance framework

- Inventory the merged Quenting API, tests, Studio endpoints and known limitations.
- Establish phase-level design notes, acceptance criteria, regression tests and a durable progress log.
- Verify Quenting remains opt-in and has no TACTO dependency.
- Record the current simulator limits and unsupported physical/foundry capabilities.

Exit criteria: baseline test suite passes; API boundaries and limitations are documented; progress register identifies the next actionable task.

### Q1 — Simulation correctness and backend contracts

- Add analytic reference tests for gates, channels, measurement, Hamiltonian evolution and pulse operations.
- Add numerical convergence, normalization, trace-preservation, positivity and probability-conservation checks.
- Establish simulator backend protocol, capability discovery, resource estimates and deterministic seeds. (Q1.6 implementation active; current built-in adapters declare their actual supported operations/noise models.)
- Add benchmark fixtures for representative circuit families and memory/runtime reporting (Q1.7 harness implemented; acceptance awaits the five-version CI matrix).
- Define stable interchange for circuits, states, noise models and result metadata.

Exit criteria: correctness suite and benchmark baseline pass; backend contract documented; no unsupported speed or scale claims. **Verified:** Q1.1–Q1.7 merged; PR #170 CI run `47614123016` passed Python 3.9–3.13 (merge commit `8517893895b15f98507b6dd0fef5ccc917989f7a`).

### Q2 — Advanced simulation

- **Q2.1 verified:** exact sparse state-vector simulator merged in PR #171; see [sparse simulator design and API](quenting-sparse.md). Sparse backend-registry integration and resource estimation remain deferred.
- Sparse state-vector execution and memory-aware circuit simulation.
- **Q2.2 verified:** Q2.2a–Q2.2e are merged and verified in PRs #173–#177; the final benchmark/documentation increment passed the Python 3.9–3.13 core and MPS optional-extra matrix. See [MPS design and acceptance criteria](quenting-mps.md).
- Tensor-network/MPS simulation for suitable low-entanglement circuits.
- **Q2.3 verified:** dependency-free stabilizer/Clifford tableau simulator merged in PR #178; see [stabilizer simulator design and API](quenting-stabilizer.md).
- **Q2.4 optional GPU:** the provider-neutral GPU extension contract is documented in [GPU simulator design](quenting-gpu.md). A concrete GPU provider is an optional acceleration adapter; target hardware/runtime selection is needed only to package and validate that provider, never to use or develop Quenting's core software. **Q2.5 verified:** PR #180 merged as `805943de3830ad141b362f4c4fe1c5bd17bdf09d`; CI run `47639966953` passed. The default registry exposes dense, sparse and stabilizer backends; MPS is explicitly opt-in; exact cross-backend checks and fail-closed capability/memory-limit behavior are covered.
- Simulator selection based on declared capabilities and explicit user choice.
- Cross-backend equivalence tests on circuits small enough for exact comparison.

Exit criteria: each backend declares supported operations, limits and approximation behavior; cross-check tests pass; benchmark reports include hardware/software environment.

### Q3 — Platform physics and digital-twin foundations

- **Q3.1 verified:** provider-neutral, versioned device digital-twin schema records parameter values, explicit units, uncertainty, provenance, qubit scope, connectivity and JSON-compatible metadata. See [device model data contract](quenting-device-model.md). PR #182 merged as `14231b9384de83b514f50a952fddd9d29802bb80`; GitHub Actions run `47656378592` passed all ten jobs, including the Python 3.9–3.13 build/test matrix and MPS optional-extra checks.
- **Q3.2 verified:** versioned reference datasets, source/version/platform metadata, strict parameter mapping, exact unit checks and explicit uncertainty semantics. Synthetic acceptance tests and packaging audit passed in PR #183; CI run `47657327988` passed all ten jobs across Python 3.9–3.13. Merge commit `2ae8a7af28e452ff2704ee1573a04f9af39a328b`.
- **Q3.3 verified:** provider-neutral platform-model plugin protocol, capability declarations, required/optional device and per-qubit inputs, signed finite outputs, declared output contracts and validation reports. PR #184 merged as `5054c39fc9e86315356e1537e32ad22054b09a76`; CI run `47657945054` passed all ten jobs across Python 3.9–3.13, including packaging and MPS optional-extra checks.
- **Q3.4 verified:** provider-neutral `PlatformModelRegistry` supports explicit registration, discovery of registered plugins, exact model-ID lookup, user selection, compatibility validation, explicit replacement and unregistration. PR #186 merged as `5f5d51ed22252306580f261a3e3cbf110ade442e`; CI run `47659608006` passed all ten jobs, including Python 3.9–3.13 build/test and packaging audits plus all five MPS optional-extra jobs. No default platform or automatic fallback is selected.
- **Q3.5 verified:** plugin-authoring scaffold, synthetic runnable lifecycle example, developer guide and contract tests merged in PR #187 as `3c6eae33d7eded7777340b2ba4b89f0cddd7de81`. CI run `47660263125` passed all ten jobs across Python 3.9–3.13, including wheel/sdist audits and MPS optional-extra tests. The example requires explicit platform selection and makes no physical-model claim.
- **Q3.6 verified:** optional installed-plugin metadata discovery and explicit trust/load lifecycle merged in PR #188 as `6a9a53cf6702051cb6aa2788a7330fca083f96fc`. CI run `47661364638` passed all ten jobs across Python 3.9–3.13, including wheel/sdist audits and MPS optional-extra tests. Entry-point discovery reads metadata without calling `EntryPoint.load()`; loading requires explicit host approval and executes third-party code in-process. No sandbox or default platform is provided. See [plugin discovery and trust lifecycle](quenting-plugin-discovery.md).
- **Q3.7 verified:** platform-neutral reference-validation harness merged in PR #189 as `89d4cd0a57e0bdfea3da756ac87f3f1dec529601`. CI run `47663186041` passed all ten jobs across Python 3.9–3.13, including unit tests, wheel/sdist audits and MPS optional-extra tests. It requires explicit one-to-one output/reference mappings, exact units and optional caller-supplied absolute tolerances; uncertainty semantics and provenance are retained without propagation or inference. See [reference validation harness](quenting-reference-validation.md).
- **Q3.8 verified:** versioned `ReferenceDatasetManifest` wraps the existing dataset schema with deterministic canonical JSON, SHA-256 integrity digest, optional source/citation/publisher/license/retrieval metadata, explicit evidence classification, and verified import/export. PR #190 merged as `b18875d9fd083b95aa713713697958d4bb33fe24`; CI run `47664010495` passed all ten jobs across Python 3.9–3.13, including wheel/sdist packaging audits and all MPS optional-extra tests. Digest detects content changes but does not authenticate sources, prove accuracy or grant usage rights. See [reference dataset manifest](quenting-reference-manifest.md).
- **Q3.9 verified:** repeatable platform-model validation benchmark cases and ordered suites merged in PR #191 as `707cbff999827ce3104e685e067f4cd1fc005f42`. CI run `47665707649` passed all ten jobs across Python 3.9–3.13, including unit tests, wheel/sdist audits and all MPS optional-extra tests. Cases require an explicit plugin, device, reference manifest, mappings, tolerances and repetition count; reports preserve per-run comparisons, provenance, manifest digest and observational timing. No performance or physical-accuracy claims. See [validation benchmark suite](quenting-validation-benchmarks.md).
- **Q3.10 — Device Calibration Data:** PR #197 merged as `bc100e02b0094af0a03a3610a9823f777781b804`; CI run `47720541838` passed all ten jobs across Python 3.9–3.13. Adds versioned calibration records/sets, timezone-aware timestamps, append-only history and latest-record selection. The current decay fitter is a simple zero-offset single-exponential log-linear fit; confidence intervals, uncertainty estimates and automatic twin mutation are not implemented. See [calibration data](quenting-calibration-data.md).
- **Q3.11 — Hardware Adapter Contract:** PR #198 merged as `2cdd4de8d537d5ba619263c640278ece943b36d7`; CI run `47721905059` passed all ten jobs across Python 3.9–3.13. Adds provider-neutral capability declarations and a synchronous adapter runner with format and shot-limit checks. The platform compatibility check was missing from the original runner and is being closed in the Q3.12 integration gate. No real provider or QPU connection is included. See [hardware adapter contract](quenting-hardware-adapter-contract.md).
- **Q3.12 — Q3 Integration & Release Gate:** PR #199 merged as `4bb9404c56ce3adf2364217bd7ed28647a5b7e48`; CI run `47723291345` passed all ten jobs across Python 3.9–3.13. The original integration path uses synthetic plugin/reference/hardware fixtures and verifies fail-closed behavior, but the first implementation only inspected `supported_platforms` in the test and did not enforce it in `HardwareRunner`. The follow-up fix adds explicit `target_platform` enforcement and negative/positive integration tests. Q3.12 remains in progress until that follow-up passes CI. See [integration and release gate](quenting-integration-release-gate.md).

#### Separate engineering extensions (not original Q3.1–Q3.12 milestones)

- PR #192 — benchmark regression comparison; merged as `fc0ccd24f1cca1472834b15622b97c125bff22f3`, CI run `47666454722` passed.
- PR #193 — benchmark suite regression orchestration; merged as `1ea74fc040413990be3e083b04c11b802ee64a8e`, CI run `47667257291` passed.
- PR #194 — versioned benchmark evidence bundle; merged as `62b0b458bec246254adb73cbc0e575ce8f173fb6`, CI run `47668368689` passed.
- PR #195 — reference dataset to device digital-twin import; merged as `f912107fea98bc1b7633b30b7d8c06b1d3cc401a`, CI run `47685313599` passed.
- These additions are preserved independently and are not used to substitute for or renumber original Q3 acceptance criteria.

- Implement platform-specific Hamiltonian/model plugins as independently installable extensions, driven by user-selected platform and authoritative reference data.
- Model connectivity, coupling, decoherence and device parameter variation.
- Support importing measured parameter sets and retaining calibration provenance.
- Compare predictions with published or user-supplied experimental datasets.

Exit criteria: users can discover registered platform plugins, select one explicitly by model ID, register/unregister plugin instances, and receive clear compatibility/capability validation. Each physics plugin must independently provide reference validation and uncertainty reporting before its outputs are presented as physically validated.

### Q4 — Pulse and control engineering

- **Q4.1 verified:** sampled piecewise-constant amplitude envelopes merged in PR #202 as `7bb165fe12b72afabeac9a1af872eed4589c4688`; CI run `47727091650` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests. The rectangular pulse API remains backward compatible; each sample is propagated with an exact constant-Hamiltonian segment update. Acceptance and limits are documented in [sampled pulse envelopes](quenting-q4-pulse-envelopes.md).
- **Q4.2 verified:** absolute-time pulse schedules now allow overlapping drives on distinct qubits and reject overlapping controls on the same qubit. PR #204 merged as `82fb8fb6ac7834372bb9e1646669feda3a166011`; CI run `47727440038` passed all ten jobs across Python 3.9–3.13. See [simultaneous independent drives](quenting-q4-simultaneous-drives.md).
- **Q4.3 verified:** versioned vendor-neutral JSON pulse schedule interchange merged in PR #205 as `1045c6604b86c57ecfbbb2b3450b2c5216c300fe`; CI run `47727731617` passed all ten jobs. Schema version 1 round-trips pulse timing, parameters and sampled envelopes; strict import validation rejects unsupported versions and unknown fields. See [pulse schedule interchange](quenting-q4-pulse-schedule-interchange.md).
- **Q4.4 verified:** caller-defined pulse schedule constraints now validate peak amplitude (including envelope multipliers), pulse duration, total duration, allowed targets and concurrent-drive limits. Implementation and tests merged in PR #206 as `cd9eb0a7a6118fed00128073a8e6c91dde4de9ed`; CI run `47728044490` passed all ten jobs. See [pulse schedule constraints](quenting-q4-pulse-constraints.md).
- **Q4.5 verified:** conservative sequential pulse optimization merges only adjacent rectangular pulses with identical target, amplitude, phase and detuning. Sampled-envelope pulses and differing controls are preserved. merged in PR #207 as `1b83c638924c2d6a6dfe6ff89562e1ce10553424`; CI run `47728357654` passed all ten jobs. See [pulse optimization](quenting-q4-pulse-optimization.md).
- **Q4.6 verified:** deterministic pulse calibration-sensitivity scenarios accept explicit per-pulse amplitude scales and detuning offsets, then compare each simulated output with the nominal result. This does not infer probability distributions or confidence intervals. merged in PR #209 as `44d827de349579e387a9e7eacb0a43f6e45d9cd6`; CI run `47728699852` passed all ten jobs. See [pulse calibration scenarios](quenting-q4-calibration-scenarios.md).
- **Q4.7 verified:** caller-defined causal FIR filtering for sampled pulse envelopes is implemented. The filter uses explicit coefficients, zero initial history and preserves sample count; it does not infer a physical control-line response. merged in PR #210 as `ebfb2b65dbc0aa5ad221b75b8cc5ac575561faf8`; CI run `47728975147` passed all ten jobs. See [FIR control distortion](quenting-q4-fir-control-distortion.md).
- **Q4.8 verified:** opt-in additive control-Hamiltonian composition for overlapping same-qubit drives merged in PR #211 as `21735b8f53b122bccca405bd5f46291611d84fc2`; CI run `47729279854` passed all ten jobs. The default remains fail-closed; schedule schema v2 records the opt-in flag and imports schema v1 with combination disabled. See [combined same-qubit drives](quenting-q4-combined-drives.md).
- **Q4.9 verified:** deterministic timing sensitivity scenarios for absolute-time schedules merged in PR #212 as `c1bea665b01c60494ca9ca2144fe3b4d12d2e01f`; CI run `47729656760` passed all ten jobs across Python 3.9–3.13. Each scenario supplies explicit per-event start offsets and duration scales; no probability distribution or hardware jitter is inferred. See [timing sensitivity scenarios](quenting-q4-timing-scenarios.md).
- **Q4.10 verified:** optional caller-supplied linear drive-crosstalk matrix merged in PR #214 as `5c411563c702b79edcf975523120ea7a121c1ad1`; CI run `47729955662` passed all ten jobs across Python 3.9–3.13. Matrix entries explicitly transfer a source drive to spectator qubits; no coefficient inference or physical characterization is claimed. See [explicit drive crosstalk model](quenting-q4-crosstalk-model.md).
- **Q4.11 verified:** explicit per-qubit idle-frame detuning is applied during schedule intervals when a qubit has no directly active pulse. Zero remains the backward-compatible default; caller-supplied detuning is not inferred. PR #216 merged as `db400702dbfd1f75bfde144c2396181a5d1e873f`; CI run `47730267172` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests. See [idle-frame evolution](quenting-q4-idle-frame-evolution.md).
- **Q4.12 verified — Pulse Engineering Integration & Release Gate:** final numbered Q4 checkpoint. PR #217 merged as `90cbaa4b508b2f22795dabfd63c52a0ccfdf6b40`; its pre-merge CI run `47732445967` and post-merge main CI run `47732711046` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests. The tracker deployment initially exposed a duplicate-artifact retry issue; PR #218 fixed it and merged as `f985443c5921f6db5fa2eada36fff29fd80eb240`. Pages deployment run `47733941087` succeeded. The integrated acceptance scope and limits are recorded in [Q4.12 integration gate](quenting-q4-integration-release-gate.md). No Q4.13 is planned.
- Arbitrary and shaped pulse envelopes, simultaneous drives and rotating-frame models.
- Add leakage and multilevel models where supported by validated physics.
- Add crosstalk, control distortion, timing and calibration uncertainty.
- Pulse compilation, constraint validation and optimization.
- Import/export vendor-neutral pulse schedules.

Exit criteria: Q4.1–Q4.12 acceptance is recorded; integration and backward-compatibility tests pass; pulse results reproduce analytic/reference cases; limitations are explicit; full supported CI passes; no instrument execution without a hardware adapter. Q4.12 is the final numbered Q4 checkpoint. Leakage/multilevel physics remains deferred until a concrete model and authoritative reference cases are available. Q4 is verified on repository evidence; this is not physical-device validation.

### Q5 — Algorithms and hybrid workflows

- **Q5.1 verified — Versioned Algorithm Library & QFT:** PR #219 merged as `4cbace281f6f3be3dff9b96e5aa8f2036fa27be3`; pre-merge CI run `47734867362` and post-merge main CI run `47735277282` passed all ten jobs. Tracker deployment run `47735277304` succeeded. See [Q5.1 algorithm library and QFT](quenting-q5-1-algorithm-library-qft.md).
- **Q5.2 verified — Grover Search:** PR #220 merged as `daec0c7641fed239307a9033fe3f795213d1c73f`; pre-merge CI run `47735851528` and post-merge main CI run `47738305869` passed all ten jobs. Tracker deployment retry `47738305844` succeeded. Caller-supplied marked basis indices, Walsh-parity phase oracle, diffusion operator and automatic/explicit iteration count are covered by focused tests. The reference builder remains limited to ten qubits because oracle synthesis is exponential.
- **Q5.3 verified — Quantum Phase Estimation:** PR #221 merged as `1824a146022b517a9189f17eb4b898c44fb7edb0`; post-merge main CI run `47746679016` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra checks. Tracker deployment run `47746678951` completed successfully. See [Q5.3 Quantum Phase Estimation](quenting-q5-3-quantum-phase-estimation.md).
- **Q5.4 verified — Variational Quantum Eigensolver:** PR #222 squash-merged as `b20f8d1daa6f3747494740b21fa3e167e95d16c5`. Post-merge main CI run `47748010553` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra checks; tracker deployment run `47748010614` succeeded. The caller supplies ansatz, optimizer and backend; sampled Pauli-term measurements remain explicit. See [Q5.4 VQE](quenting-q5-4-variational-quantum-eigensolver.md).
- **Q5.5 verified — Quantum Approximate Optimization Algorithm (QAOA):** PR #223 squash-merged as `4083524d43134eec991589f1402d5ae3f5bd4262`. Pre-merge CI run `47748944578` and post-merge main CI run `47749594928` passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Tracker deployment run `47749594963` completed successfully. The provider-neutral builder accepts caller-supplied diagonal Pauli-Z costs and explicit gamma/beta schedules. See [Q5.5 QAOA](quenting-q5-5-qaoa.md).
- **Q5.6 verified — MaxCut encoding and classical reference:** PR #224 merged as `274db219181c7311b2feedaf6aa4a7364c942191`; post-merge CI run `47750547053` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra checks, unit tests and wheel/sdist packaging. The tracker deployment is included with the Q5.7 tracker update. The weighted graph encoder, direct cut evaluator and bounded exhaustive baseline compose with Q5.5 QAOA. See [Q5.6 MaxCut reference](quenting-q5-6-maxcut-reference.md).
- **Q5.7 verified — Quantum chemistry reference examples:** PR #225 merged as `9fecac6cfd9e7d9a8e107e70eb61ed77ec391795`; post-merge main CI run `47756203343` passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Tracker deployment run `47756203233` succeeded. The synthetic two-orbital fixture is pedagogical, not an ab initio molecular Hamiltonian. See [Q5.7 chemistry reference](quenting-q5-7-chemistry-reference.md).
- **Q5.8 verified — Hybrid QAOA orchestration and benchmarks:** PR #226 merged as `77fcba39`; post-merge main CI run `47759956293` passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Tracker deployment run `47759956284` succeeded. Caller-controlled optimizer/backend execution, sampled diagonal-cost objective, reproducible repeated benchmark cases, structural resource reporting and explicit classical-reference comparison are verified. See [Q5.8 hybrid orchestration](quenting-q5-8-hybrid-benchmarks.md).
- Resource estimates remain structural unless separately supported by measured execution evidence.

Exit criteria: reference algorithms have correctness tests, reproducible examples and resource reports.

### Q6 — Compiler and error-correction engineering

- **Q6.1 verified and merged — Target profiles and native-gate compatibility:** PR #227 merged as `052893d9`; post-merge CI #47774172803 passed all ten jobs and tracker deployment #47774172863 succeeded. Immutable, provider-neutral target profiles declare qubit capacity, native gates, couplers and optional directed CX orientation. Compatibility reports are diagnostic-only.
- **Q6.2 verified and merged — Compiler IR and pass pipeline:** PR #228 merged as `96429b76`; post-merge CI #47774631713 passed all ten jobs and tracker deployment #47774631731 succeeded. Immutable, versioned gate IR; strict interchange; deterministic explicit pass pipeline with per-pass digest/count provenance. The first IR is limited to the current unitary Circuit gate subset; no default transformations.
- **Q6.3 verified — Gate decomposition and connectivity routing:** PR #229 merged as `7acea3c7`; latest-head CI #47776075231 and post-merge main CI #47779095358 passed all ten Python 3.9–3.13/MPS jobs; tracker deployment #47779095048 succeeded. Adds explicit native-basis translation, topology-aware routing, directed-coupler checks, placement tracking and statevector equivalence tests.
- **Q6.4 verified — Scheduling and resource-aware reports:** PR #230 merged as `b2eace99d8b3f96057e759361443463956971b8a`; pre-merge CI #47780202462 and post-merge main CI #47796565140 passed all ten jobs; tracker deployment #47796564790 succeeded. Adds deterministic dependency-aware scheduling, caller-declared gate durations and time units, named resource capacities, makespan/critical-path/depth/parallelism metrics and resource utilization; no inferred hardware timing.
- **Q6.5 verified — Noise-aware compilation model comparison:** PR #231 merged as `654f2e5a`; PR CI #47796864447 passed all ten Python 3.9–3.13/MPS jobs; post-merge main CI #47797077239 and tracker deployment #47797077250 succeeded. Adds explicit caller-supplied per-gate error rates, uncertainty and cost metadata, with provenance and bounded assumptions. No inferred vendor data, circuit rewriting or physical-improvement claim.
- **Q6.6 verified — Logical-qubit and fault-tolerant resource estimation:** PR #232 squash-merged as `7b6500631c34fc404211d460830741394af1a4d1`. Latest-head PR CI #47797445112 and post-merge main CI #47797719048 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47797718751 succeeded. Adds an explicit caller-calibrated rotated-surface-code scaling model, odd-distance target search, block logical-error aggregation and per-logical/total physical-qubit overhead. Estimates remain model-dependent and are not decoder, universal-threshold or hardware guarantees.
- **Q6.7 verified — Syndrome circuits and decoder contracts:** PR #234 squash-merged as `ea2d5b39177a2788648cedacb734edaab73ff1e1`; PR CI #47799409182 and post-merge main CI #47799646703 passed all ten jobs; tracker deployment #47799646603 succeeded. Adds ideal ancilla-assisted X/Z stabilizer circuits, signed syndrome records and a caller-supplied decoder protocol with validated correction proposals. No noisy/mid-circuit measurement, built-in decoder or fault-tolerance claim. See [Q6.7 design and API](quenting-q6-7-syndrome-decoder.md).
- **Q6.8 verified — Integrated compiler/QEC release gate:** PR #236 squash-merged as `1dfe5b585931a19711cbf56cf0fdc5966f28c828`; PR CI #47803174628 and post-merge main CI #47803408705 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47803408656 succeeded. End-to-end synthetic acceptance covers IR/pass provenance, target compilation and semantic fidelity, explicit scheduling/noise inputs, ideal syndrome/decoder contracts, logical-resource estimates and deterministic canonical evidence. No physical QPU or external qualification is claimed. Final numbered Q6 checkpoint; no Q6.9 is planned. See [Q6.8 integrated release gate](quenting-q6-8-integrated-release-gate.md).

Exit criteria met: compiler preserves semantics on deterministic reference circuits; target constraints and directed connectivity are tested; compiler/QEC outputs and evidence reproduce; full Python/MPS CI and wheel/sdist audits pass; documentation and tracker deploy; QEC claims remain bounded by tested models. No physical-device or external qualification claim. Q6.1–Q6.8 are verified; Q6 is complete.

### Q7 — Physical design and EDA integration

Q7 is decomposed into eight bounded increments. Q7.8 is the final numbered checkpoint; no Q7.9 is planned.

- **Q7.1 verified — Technology-neutral schematic/netlist foundation:** logical components, pin interfaces, nets, top-level ports, strict versioned serialization, structural validation and deterministic digest. See [Q7.1 netlist foundation](quenting-q7-1-netlist.md).
- **Q7.2 verified — Logical-to-physical placement integration:** PR #240 merged as `52f4164e77a18715a0240310f65510ca5c2102cd`; PR CI #47805965189 and post-merge main CI #47806190987 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47806191102 succeeded. Adds explicit caller-declared mapping from logical netlist references to existing qubit/coupler geometry, complete coverage, unique assignment, propagated logical/layout validation and deterministic placement evidence. No inferred mapping or PDK rules. See [Q7.2 placement binding](quenting-q7-2-placement-binding.md).
- **Q7.3 verified — PDK import contract:** PR #242 merged as `082fc0c09f1ab9fdd213b05a182b2f6b1999df60`; PR CI #47807362503 and post-merge main CI #47807599151 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47807599056 succeeded. Adds strict versioned manifest import with explicit PDK/revision/units/source provenance, technology-layer numbers/datatype/purpose metadata, duplicate-map validation and deterministic digest. Source provenance remains caller-declared; no rule-deck execution. See [Q7.3 PDK import contract](quenting-q7-3-pdk-import.md).
- **Q7.4 verified — Design-rule metadata:** PR #244 merged as `edad9ee1bcb490207c90ff39ba481acc7a724091`; PR CI #47808848493 and post-merge main CI #47809092296 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47809092174 succeeded. Adds versioned rule declarations with explicit values, units, scopes, severities and source references, bound to an exact Q7.3 PDK manifest digest. Validates duplicate IDs, PDK identity/digest and layer references. No geometry evaluation or DRC/LVS execution. See [Q7.4 design-rule metadata](quenting-q7-4-design-rule-metadata.md).
- **Q7.5 verified — DRC/LVS adapter contracts:** PR #247 merged as `9f9bbefe7157d4718968e6416fd881d407e11c5e`; PR CI #47812315724 and post-merge main CI #47812531553 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47812531583 succeeded. Adds explicit provider-neutral DRC/LVS requests, selected-adapter capabilities, exact PDK/deck/input digests, report/log evidence references, request/result digests and fail-closed identity/status validation. No engine or foundry sign-off is included. See [Q7.5 DRC/LVS adapter contracts](quenting-q7-5-eda-adapters.md).
- **Q7.6 verified — Validated geometry and GDSII/OASIS export boundary:** PR #248 squash-merged as `71ea975979513658d2a28c3437af92b4bf9f0b19`; PR CI #47818409897 and post-merge main CI #47819608073 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47819607998 succeeded. Explicit mapping from existing qubit/coupler geometry to caller-supplied PDK layers, exact unit/purpose checks, deterministic geometry evidence, generic bounds checks and an explicit optional export-adapter contract. No built-in writer, rule-deck evaluation or foundry sign-off. See [Q7.6 geometry export boundary](quenting-q7-6-geometry-export.md).
- **Q7.7 verified — Multiphysics and packaging adapter contracts:** PR #249 merged as `753b7e7b8c1b1808f7d805821e5a0a5fe32a79be`; PR CI #47820344678 and post-merge main CI #47822657556 passed all ten jobs; tracker deployment #47822657856 succeeded. Adds provider-neutral electromagnetic, optical, thermal and packaging requests/results, explicit required inputs, geometry/PDK/package-profile digests, provenance, artifact references and fail-closed adapter identity validation. No solver or physical qualification is included. See [Q7.7 contract](quenting-q7-7-multiphysics-packaging.md).
- **Q7.8 verified — Integrated physical-design/manufacturability release gate (PR #250):** PR #250 squash-merged as `933dc11d938c5fe926bc3676470a6229f4610f5d`; latest-head PR CI #47823594283 passed all ten jobs, post-merge main CI #47824590255 passed 10/10 and tracker deployment #47824590251 succeeded. The deterministic evidence gate checks revision/PDK identity and evidence completeness; it does not authenticate sources or authorize fabrication. Final numbered Q7 checkpoint; no Q7.9. See [Q7.8 release gate](quenting-q7-8-physical-design-release.md).

Exit criteria: one selected technology flow passes a real PDK-backed test fixture and independent sign-off. Generic layout checks must never be presented as foundry DRC/LVS.

### Q8 — Laboratory and hardware integration

Q8 is decomposed into five bounded milestones. Q8.5 is the final numbered Q8 checkpoint; no Q8.6 is planned.

- **Q8.1 verified — Instrument Adapter SDK (PR #252):** squash-merged as `6869cb61096a36dc874dd36e518ad47ed87feef5`. Corrected-head PR CI #47827447734 and post-merge main CI #47827729949 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47827730457 succeeded after the Q8.1 code merge; tracker publication PR #253 subsequently merged and deployment #47828510467 succeeded. Adds provider-neutral asynchronous instrument lifecycle, capability/identity/request/result contracts, explicit operator/authorization/safety-check declarations, bounded timeouts/cancellation and a deterministic software-only simulator. No vendor adapter or physical hardware execution is claimed.
- **Q8.2 verified — Experiment Scheduler (PR #254):** squash-merged as `304df12767b2058784ad10c2f92a80a04dccdb67`. Latest-head PR CI #47830502359 and post-merge main CI #47830766914 passed all ten jobs across Python 3.9–3.13 and MPS optional extras; tracker deployment #47830767063 succeeded. SQLite WAL/FULL durable request/result capture, deterministic priority/FIFO order, serialized single-instrument execution, cancellation, queued recovery and fail-closed no-replay handling. No distributed queue or exactly-once physical execution claim.
- **Q8.3 verified — Multi-provider QPU Adapter Registry (PR #255):** squash-merged as `9326aa7b0e95c4ff75a70d27d1e94dad34524f7e`. Latest-head PR CI #47833561340 passed all ten Python 3.9–3.13/MPS jobs; post-merge main CI #47841270914 passed all ten jobs; tracker deployment #47841271014 succeeded. Multiple optional provider adapters can coexist; exact provider/device selection is required, with no default, implicit discovery, automatic fallback or connection. IBM Quantum, Quantinuum, IonQ, AWS Braket, Azure Quantum, IQM, Rigetti, QuEra and OQC remain compatibility targets, not bundled/operational integrations. Vendor SDKs and sandbox evidence remain independent optional work.
- **Q8.4 verified — Hardware-in-the-Loop Testing (PR #256):** adds an explicit test suite over one already-connected Q8.1 runner. Simulator, provider-sandbox and live-hardware execution classifications are distinct; sandbox and live modes require explicit opt-in, and live mode additionally requires an exact acknowledgement. Cases validate required measurement names, exact units and caller-declared inclusive bounds. No implicit discovery, connection, retry or provider selection; classification is adapter-reported and is not independently authenticated. PR #256 squash-merged as `2867005eecfc66c660fb9ada88c6eecb8db2b419`; latest-head PR CI #47845949520 passed all ten jobs; post-merge main CI #47850705523 passed all ten jobs (Python 3.9–3.13 and five MPS optional-extra jobs); tracker deployment #47850705343 succeeded on retry (attempt 2). No vendor sandbox or physical hardware qualification is claimed.
- **Q8.5 verified — Security, Credentials and Audit (PR #257):** squash-merged as `bd3852213c1a70ac45ae223c776d9e4bb9254627`. Latest-head PR CI #47854158253 passed all ten jobs; post-merge main CI #47857717345 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs; tracker deployment #47857717382 succeeded. Adds opaque host-managed credential references, exact least-privilege grants, fail-closed resolution after durable authorization audit, redacted leases and a SQLite append-only SHA-256 audit chain. Host identity proof, secret storage, IAM/HSM and external digest anchoring remain host responsibilities. Final numbered Q8 checkpoint; no Q8.6.

Q8 exit criteria: adapters have contract tests and separately recorded sandbox evidence; live execution requires explicit configuration and user authorization. Simulator success is not physical validation; provider-reported sandbox/live labels are not independent proof of device execution.

### Q9 — Characterization and calibration intelligence

Q9 is decomposed into five bounded milestones. Q9.5 is the final numbered checkpoint; no Q9.6 is planned.

- **Q9.1 — Characterization experiment templates:** reusable, provider-neutral T1 relaxation, T2 Ramsey, gate-sequence fidelity, readout assignment and calibration-drift templates. Templates compile into the existing `lab.ExperimentPlan` / `ExperimentSpec` contracts; they do not create a parallel execution engine or select hardware.
- **Q9.2 — Statistical analysis engine:** pure-Python weighted least squares, AICc constant-versus-linear model selection and uncertainty-aware exponential fits; Student-t confidence intervals, coefficient standard errors, weighted goodness-of-fit and residual diagnostics. Existing simple T1/T2 helpers remain backward-compatible; current decay model assumptions (single exponential, zero baseline, log-linear fit) are explicit.
- **Q9.3 — Calibration lifecycle:** immutable/versioned calibration revisions, comparisons, approval records, rollback references and configurable drift alerts. Implementation adds content-addressed snapshots, explicit approval-gated activation, rollback-as-new-revision, unit-safe comparisons and threshold-based drift alerts; see [Q9.3 calibration lifecycle](quenting-q9-3-calibration-lifecycle.md).
- **Q9.4 — Benchmarking and reproducibility:** protocol definitions, fair comparison rules, raw-data provenance, environment/tool versions and reproducibility manifests. Implementation adds content-addressed characterization protocols, raw-measurement digests, explicit evidence classification, required environment metadata, calibration-revision references, paired-run comparisons and a portable SHA-256 manifest; see [Q9.4 benchmarking and reproducibility](quenting-q9-4-benchmarking-reproducibility.md).
- **Q9.5 — Digital-twin correlation and release gate:** compare predictions with explicitly classified measured data, quantify error/uncertainty and assemble an integrated characterization evidence bundle. Implementation composes exact device/model/reference contracts with measured-evidence classification, uncertainty-preserving error metrics, explicit tolerance gating, Q9.4 benchmark/device/calibration provenance checks and a canonical evidence archive; see [Q9.5 digital-twin correlation](quenting-q9-5-digital-twin-correlation.md).

Q9 status: **Verified and complete** (2026-12-07). Q9.1–Q9.5 are merged and post-merge CI passed all ten jobs at each final milestone. Synthetic, sandbox and measured datasets remain distinctly classified; fit quality and uncertainty are surfaced; calibration changes are auditable/reversible; benchmark comparisons retain source and environment provenance; the final correlation/release gate enforces measured evidence, explicit tolerances and provenance consistency. No physical qualification is implied. Q9.5 is the final checkpoint; no Q9.6 is planned.

### Q10 — Manufacturing and quality intelligence

Q10 is decomposed into five bounded milestones. Q10.5 is the final checkpoint for this phase; no Q10.6 is planned.

- **Q10.1 — Lot, wafer, die and package genealogy:** append-only entity/event records, parent-child traceability, source references, evidence classification and integrity-checked genealogy exports.
- **Q10.2 — Process traveler revisions and operator evidence:** versioned process routes, step execution records, operator/approval references, deviations and rework history.
- **Q10.3 — Defect taxonomy and failure analysis:** controlled defect categories, nonconformance records, failure-analysis observations, containment and corrective-action references.
- **Q10.4 — Statistical process and yield control:** source-linked process measurements, control-chart rules, capability summaries, yield trends and uncertainty/confidence intervals.
- **Q10.5 — Reliability, qualification evidence and integration adapters:** reliability/accelerated-life evidence, qualification checklists and optional isolated MES/foundry adapters with explicit blocked states when external systems are unavailable.

Q10.1 is **Verified**: PR #266 squash-merged as `c0d14865bd1101d7a7b5dee83f4ffb2c44baed58`; post-merge CI #47870623367 passed all ten jobs and tracker deployment #47870623551 succeeded.

Q10.2 is **Verified**: PR #267 squash-merged as `ff4c100defa33185c096ea48647313eb46ccca6b`; latest-head PR CI #47871597860 passed all ten jobs, post-merge main CI #47873189761 passed all ten jobs, and tracker deployment #47873189794 succeeded.\n\nQ10.3 is **Verified**: PR #268 squash-merged as `e4c43f3d18708629d09643af090e1fca2ed74de2`; latest-head PR CI #47874228455 passed all ten jobs, post-merge main CI #47876738076 passed all ten jobs, and tracker deployment #47876737887 succeeded. Adds controlled defect taxonomy, nonconformance records, failure-analysis observations, containment records, corrective/preventive action references, and integrity-checked portable ledger exports.

Q10.4 — Statistical process and yield control is **Verified**. PR #269 squash-merged to `main` as `962d128746bc101ab8da4d935dad7bacbf9221f2`; latest-head PR CI #47877901850 passed all ten jobs, post-merge main CI #47878425371 passed all ten jobs, and tracker deployment #47878425389 succeeded. Adds source-linked process measurements, explicit control-chart rules, capability summaries, first-pass yield summaries and Wilson confidence intervals. SPC rules and assumptions are explicit; capability uses overall sample standard deviation. No automatic process adjustment or production-release authority.

Q10.5 — Reliability, qualification evidence and integration adapters is **Verified** and is the final Q10 checkpoint. PR #270 squash-merged to `main` as `2aa5e847740b73b7c08664137011ad5e17af7d47`; latest-head PR CI #47879780094 and post-merge main CI #47880052525 both passed all ten jobs, including the five Python 3.9–3.13 build/test jobs and five MPS optional-extra jobs. Adds append-only reliability test plans and censored exposure records, descriptive exposure/failure summaries, product-revision-bound qualification evidence and fail-closed completeness checks, integrity-checked ledger export/restore, and provider-neutral MES/foundry adapter request/result contracts. Adapter validation is local only; no external I/O is performed. No accelerated-life extrapolation, physical qualification, certification, foundry sign-off or production authorization is implied. See [Q10.5 reliability, qualification and integration contracts](quenting-q10-5-reliability-qualification.md). Q10.5 is final; no Q10.6 is planned.

Q10 exit criteria: traceability is end-to-end for a sample lot; process and quality records retain source, revision and actor references; metrics retain raw inputs and uncertainty; external integrations fail closed when unavailable; no certification or production authorization is implied.

### Q11 — Unified Studio

Q11 is bounded to exactly five milestones:

- **Q11.1 verified — Project registry and lifecycle:** local project creation, listing, explicit activation, metadata revisions, archive/restore and persistent history. PR #271 merged as `94269bc481f80f0cf9fe04797e2afba3406dd316`; latest-head PR CI #47882439012 and post-merge main CI #47882689507 passed all ten jobs.
- **Q11.2 verified — Unified engineering workspaces:** PR #272 merged as `2dee0ddf84713adb793824b84cc0387b53e59494`; latest-head PR CI #47884102867 and post-merge main CI #47884362027 passed all ten jobs. The project-aware dashboard exposes eight domains, distinguishes interactive circuit/layout surfaces from Python API-only capabilities, carries project context and requires explicit supported-platform selection.
- **Q11.3 verified — Results and evidence workspace:** PR #275 merged as `2e2a192803f2aed76794a31451d9ff0dbecbbbad`; PR CI #47887701159 and post-merge main CI #47887951436 passed all ten jobs. Project-scoped result/evidence archive with provenance and digest-checked exports.
- **Q11.4 verified — Background job lifecycle:** PR #277 squash-merged as `1b88610b6ae2d9846e0eff7db0688187a839cd62`; latest-head PR CI #47957885494 and post-merge main CI #47958193696 passed all ten jobs; tracker deployment #47958193723 succeeded. Durable jobs, explicit worker claims, progress, cooperative cancellation and operator-directed restart recovery; no automatic dispatch or replay.
- **Q11.5 — Adapter management and integrated release gate (in progress; final milestone):** persistent adapter metadata inventory, explicit selection, offline/configured/blocked/disabled state, allowlisted operation permissions, opaque credential references, accessible management UI, security/API integration tests and fail-closed local completeness checks. See [Q11.5 adapter management and release gate](quenting-q11-5-adapter-management-release-gate.md).

Exit criteria: supported project workflows are accessible through UI and API; project history and jobs are durable; recovery avoids unsafe replay; adapters are explicitly selected and permission-scoped; accessibility, security and API tests pass. Q11 contains no Q11.6.

### Q12 — Integrated reference workflow and qualification

- Select one concrete platform and a documented reference chip design.
- Run design → model → simulate → compile → layout → DRC/LVS → lab characterization → analysis.
- Preserve immutable inputs, outputs, tool versions, calibration and provenance.
- Record every unavailable external step as blocked rather than simulated success.
- Conduct independent engineering review and define production qualification requirements.

Exit criteria: end-to-end evidence bundle is reproducible; physical/foundry claims are supported by external evidence; open limitations are published.

## Recommended implementation order

Q1 is verified. Proceed with Q2 advanced simulation, then Q3 platform physics and digital-twin foundations. Keep Quenting core platform-agnostic. Do not hardcode a preferred platform or require a framework-wide target choice. Build provider-neutral discovery, registration and explicit user selection first; implement physics models as independently validated plugins when users or maintainers choose to add them. Avoid fake integrations that imply physical capability.

## Out of scope until explicitly selected

- No assumption that a particular QPU vendor, foundry, PDK, instrument or GPU platform is selected. Quenting core development and CPU-only use must never wait for physical hardware.
- No automatic purchasing, fabrication submission or instrument operation.
- No claim of quantum advantage, fault tolerance, foundry sign-off or production certification without independent evidence.
