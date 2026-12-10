# Quenting Development Progress Register

Last updated: 2026-12-10
Repository: purple-idiot/purpleidiot
Roadmap: [Quenting Product Roadmap](quenting-roadmap.md)
Current baseline: merged Quenting foundation, PR #164, merge commit `f7b8ae47868f7c64a6207ff767fddca20b4d2c4d`.
## Current checkpoint

- **Overall roadmap:** Q0–Q12 are verified within their documented software scopes; Q2.4 GPU remains optional. Q11 is complete at Q11.5. Q12 is complete at Q12.6; no Q12.7.
- **Active phase:** Q15 — Integrated end-to-end quantum-chip lifecycle closure. Q13 is merged as a software implementation increment (Q13.1–Q13.5 components); Q13.6–Q13.7 and real host/PDK/solver execution remain open. Q14 is merged and CI-verified; its discovery prompts are not yet an approved requirements workflow.
- **Current task:** Complete the current CI gate, run KLayout read-back on a host-installed executable, and select a compatible PDK/rule deck before physical DRC/LVS. Q12.6 is complete as a software evidence review only. The reference case remains a provider-neutral two-qubit transmon design with synthetic parameters; no vendor, foundry, PDK or instrument is selected. Q11 is complete (exactly Q11.1–Q11.5; no Q11.6). Q12 has exactly six milestones; Q12.6 is final and no Q12.7 is planned.
- **Status:** Q6.1–Q6.8 are merged and fully verified; the final numbered Q6 checkpoint is complete. Q6.7 evidence: PR #234 squash-merged as `ea2d5b39177a2788648cedacb734edaab73ff1e1`; PR CI #47799409182 and post-merge main CI #47799646703 passed all ten jobs; tracker deployment #47799646603 succeeded. It adds ideal X/Z stabilizer ancilla circuits, signed syndrome records and a caller-supplied decoder contract. Q6.1 PR #227 merged as `052893d97edbaccf7de532d7721711c9f6c71968`; post-merge CI #47774172803 passed all ten jobs and tracker deployment #47774172863 succeeded. Q6.2 PR #228 merged as `96429b76cfcbdba7f64764862b2ab95a3192bbf9`; post-merge CI #47774631713 passed all ten jobs and tracker deployment #47774631731 succeeded. Q6.3 PR #229 merged as `7acea3c77906fc447878362af64584d789d89e82`; post-merge CI #47779095358 passed all ten jobs and tracker deployment #47779095048 succeeded. Q6.4 PR #230 merged as `b2eace99d8b3f96057e759361443463956971b8a`; pre-merge CI #47780202462 and post-merge main CI #47796565140 passed all ten jobs; tracker deployment #47796564790 succeeded. Q6.5 PR #231 merged as `654f2e5ad59e8e0b51c55f82e45695977c9debe2`; PR CI #47796864447 passed all ten Python 3.9–3.13/MPS jobs; post-merge main CI #47797077239 and tracker deployment #47797077250 succeeded. Q6.6 PR #232 squash-merged as `7b6500631c34fc404211d460830741394af1a4d1`; latest-head PR CI #47797445112 and post-merge main CI #47797719048 passed all ten jobs; tracker deployment #47797718751 succeeded. Q6.6 is verified.
- **Latest repository checkpoint:** tracker PR #200 merged as `5be84330f3250b2727fb2e9d0adc8a05fbddf9e0`; GitHub Pages deployment run [#47725657771](https://github.com/purple-idiot/purpleidiot/actions/runs/47725657771) succeeded and the [live tracker](https://purple-idiot.github.io/purpleidiot/quenting-tracker/) is available.
- **Q2 acceptance evidence:** PR #180 merged as `805943de3830ad141b362f4c4fe1c5bd17bdf09d`; CI run `47639966953` passed. Q2.2a–e are verified in PRs #173–#177; Q2.5 registry integration is verified in #180. Q2.4 is optional and does not block core development.
- **Original Q3 numbering:** `PROJECT_GOAL_LOCK.md` is authoritative. Q3.10 is Device Calibration Data (PR #197), Q3.11 is Hardware Adapter Contract (PR #198), and Q3.12 is Q3 Integration & Release Gate (PR #199 plus the current compatibility fix).
- **Separate engineering extensions:** PRs #192–#195 (benchmark regression, suite regression, evidence bundle and reference-to-device import) remain preserved outside original Q3 numbering.
- **Q3.12 closure:** PR #201 merged as `932138fa37d22cdcccabac993d3b0feeed30f77a`; CI run `47726592182` passed all ten jobs. `HardwareRunner.run` enforces explicit exact platform identifiers when adapters declare supported platforms.
- **Original Q3.10–Q3.12 acceptance audit (2026-12-09):** Q3.10 Device Calibration Data is verified against its approved software scope: versioned strict `CalibrationRecord`/`CalibrationSet` serialization, append-only history, latest-record lookup, provenance/timezone validation and focused tests; PR #197 CI run `47720541838` passed 10/10. Uncertainty is caller-supplied and preserved; the documented zero-offset single-exponential fitter has no confidence intervals, unit conversion or physical-calibration claim, none of which is represented as delivered. Q3.11 Hardware Adapter Contract is verified: versioned capability declarations, explicit adapter use, OpenQASM/shot checks, legacy-adapter compatibility and pre-submission platform enforcement; PR #198 CI run `47721905059` and PR #201 CI run `47726592182` each passed 10/10. Q3.12 integration/release gate is verified by PR #199 CI run `47723291345` and PR #201 follow-up CI run `47726592182`, each 10/10. All three are software-contract acceptance only; no real QPU/provider qualification is claimed. PRs #192–#195 remain separate extensions.
- **Q4.1 verified:** PR #202 merged as `7bb165fe12b72afabeac9a1af872eed4589c4688`; CI run `47727091650` passed all ten jobs. `PulseEnvelope` represents finite amplitude multipliers across equal-duration segments; each segment uses an exact constant-Hamiltonian two-level update. Rectangular pulses remain backward compatible. **Q4.2 verified:** PR #204 merged as `82fb8fb6ac7834372bb9e1646669feda3a166011`; CI run `47727440038` passed all ten jobs. Explicit-time schedules allow overlapping pulses on distinct qubits and reject same-qubit overlap. **Q4.3 verified:** PR #205 merged as `1045c6604b86c57ecfbbb2b3450b2c5216c300fe`; CI run `47727731617` passed all ten jobs. Versioned JSON schedule interchange uses strict schema validation. **Q4.4 verified:** PR #206 merged as `cd9eb0a7a6118fed00128073a8e6c91dde4de9ed`; CI run `47728044490` passed all ten jobs. Caller-defined amplitude, duration, concurrency and target constraints are validated without inferred platform defaults. **Q4.5 verified:** PR #207 merged as `1b83c638924c2d6a6dfe6ff89562e1ce10553424`; CI run `47728357654` passed all ten jobs. The optimizer merges only adjacent rectangular pulses with exactly identical target, amplitude, phase and detuning; sampled envelopes and differing controls are preserved. Q4.6 explicit calibration-sensitivity scenarios are verified in PR #209; CI run `47728699852` passed all ten jobs. Q4.7 caller-defined FIR envelope filtering is verified in PR #210; CI run `47728975147` passed all ten jobs. Q4.8 opt-in additive same-qubit drives are verified in PR #211; CI run `47729279854` passed all ten jobs. Q4.9 adds deterministic per-event start-time offsets and duration scales to absolute-time schedule sensitivity analysis; PR #212 merged as `c1bea665b01c60494ca9ca2144fe3b4d12d2e01f`, with all ten CI jobs passing in run `47729656760`. Q4.9 deterministic timing sensitivity scenarios are verified in PR #212; CI run `47729656760` passed all ten jobs. Q4.10 explicit drive crosstalk is verified in PR #214; CI run `47729955662` passed all ten jobs. Q4.11 idle-frame evolution is merged and verified by PR #216 (merge `db400702dbfd1f75bfde144c2396181a5d1e873f`); CI run `47730267172` passed all ten jobs.
- **Do not assume:** synthetic hardware adapter tests are not real QPU execution; declared platform compatibility is not independent physical validation. No real provider, lab, foundry or qualification evidence is implied.


## Q5.8 — Hybrid QAOA orchestration and benchmarks (verified)

- PR #226 merged as `77fcba394e04e857e28df5e07323fcfb53da638a`.
- Post-merge main CI run [#47759956293](https://github.com/purple-idiot/purpleidiot/actions/runs/47759956293) passed all ten jobs: Python 3.9–3.13 core/build/test and packaging checks, plus MPS optional-extra jobs for Python 3.9–3.13.
- Tracker deployment run [#47759956284](https://github.com/purple-idiot/purpleidiot/actions/runs/47759956284) succeeded.
- Focused tests cover sampled MaxCut optimization, seed reproducibility, repeated benchmark seed offsets, classical-reference comparison, JSON resource serialization, malformed backend counts, capability limits and invalid optimizer results.
- The API keeps optimizer, backend, initial angles, shots, seed and optimization sense explicit. Resource estimates are structural/backend-reported; timings are observed backend-call durations only.
- No provider, physical QPU, noise mitigation, speedup or quantum-advantage claim is inferred.

## Q7.6 — Validated geometry and GDSII/OASIS export boundary

- PR #248 squash-merged to `main` as `71ea975979513658d2a28c3437af92b4bf9f0b19` on 2026-12-07. Implementation branch: `quenting/q7-6-validated-geometry-export-boundary`.
- Added `GeometryLayerBinding`, `validate_layout_geometry`, structured validation reports, deterministic layout digest, and explicit GDSII/OASIS export request/capability/result/runner contracts.
- Geometry maps existing circular qubit footprints and straight coupler centerlines to caller-supplied PDK layers. Exact PDK units, layer names and purposes are required; no conversion or layer inference.
- Generic bounds/spacing checks and coupler width bounds are enforced. Optional Q7.4 rule-deck metadata must bind to the exact PDK digest, but numeric rules are not evaluated.
- Export requires a passing validation report and one explicitly supplied adapter. No built-in writer, automatic adapter discovery, artifact-byte verification or foundry sign-off.
- Focused tests: `tests/test_quenting_q7_6_geometry_export.py`. PR CI run [#47818409897](https://github.com/purple-idiot/purpleidiot/actions/runs/47818409897) passed all ten jobs across Python 3.9–3.13, MPS optional extras and wheel/sdist packaging audits. PR #248 is merged. Post-merge main CI #47819608073 passed all ten jobs; tracker deployment #47819607998 succeeded.

- **Q12.4 verified:** PR #286 squash-merged as `bbd467516cd20cbf345c358079b75617e8d1cad8`. Latest-head PR CI #47972306786 passed all ten jobs across Python 3.9–3.13 and MPS optional extras. It adds immutable caller-supplied characterization datasets bound to exact Q12.1/Q12.2 digests, Q9.1 template and units, an explicitly named Q9.3 approved calibration revision/parameter/unit, timezone-aware acquisition timestamp, provenance and distinct synthetic/measured/published/software-simulation classifications. It reuses Q9.2 statistical analysis for weighted-linear and explicitly limited zero-offset T1 exponential fitting. No instrument acquisition, unit conversion, calibration execution or physical qualification is implied. Post-merge main CI is running as #47972604281; tracker update follows.

- **Q12.5 verified:** PR #288 squash-merged as `b06ca585dae054b2db0a4e25313521bb630639ae`. Latest-head PR CI #47973540800 passed all ten jobs across Python 3.9–3.13 and MPS optional extras. It adds a deterministic, immutable evidence bundle binding Q12.1 baseline, Q12.2 workflow, Q12.3 JSON/SVG handoff and Q12.4 dataset/analysis plus the exact Q9.3 calibration revision and approval decisions. Artifact hashes, ordered stage links, explicit caller-declared tool/environment versions, provenance, timestamps, classifications, limitations and blocked dependencies are retained; the verifier checks upstream digests, nested artifacts, stage references and bundle integrity. SHA-256 proves local content integrity only, not source authenticity or physical qualification. Post-merge main CI #47973737261 passed all ten jobs.

## Phase status

| Phase | Status | Evidence / exit condition |
|---|---|---|
| Q0 Baseline audit and acceptance framework | Verified | Quenting foundation merged; test plan and limitations documented |
| Q1 Simulation correctness and backend contracts | Verified | Q1.1–Q1.7 merged; CI run `47614123016` passed Python 3.9–3.13 |
| Q2 Advanced simulation | Verified | Q2.1–Q2.3 and Q2.5 merged and tested; Q2.4 GPU provider is optional |
| Q3 Platform physics and digital twin | Verified | Original Q3.1–Q3.12 accepted; PR #201 CI run `47726592182` passed all ten jobs |
| Q4 Pulse and control engineering | Verified | Q4.1–Q4.12 accepted and integrated; release gate evidence recorded |
| Q5 Algorithms and hybrid workflows | Verified | Q5.1–Q5.8 merged and verified; Q5.8 hybrid orchestration CI and tracker deployment passed |
| Q6 Compiler and error-correction engineering | Verified | Q6.1–Q6.8 merged and accepted; final numbered Q6 checkpoint complete |
| Q7 Physical design and EDA integration | Verified | Q7.1–Q7.8 merged; PR #250, post-merge CI #47824590255 (10/10), tracker deployment #47824590251 succeeded |
| Q8 Laboratory and hardware integration | Verified | Q8.1–Q8.5 merged and verified; final numbered Q8 checkpoint |
| Q9 Characterization and calibration intelligence | Verified | Q9.1–Q9.5 merged and verified; final numbered Q9 checkpoint |
| Q10 Manufacturing and quality analytics | In progress | Q10.1 verified; Q10.2 active; exactly five milestones, final Q10.5 |
| Q11 Unified Studio | Verified | Q11.1–Q11.5 verified; complete five-milestone phase; no Q11.6 |
| Q12 Integrated reference workflow and qualification | In progress | Q12.1–Q12.5 verified; Q12.6 Independent Review and Qualification Gate active as the final checkpoint; exactly six milestones; no Q12.7 |

## Q3.5 — Platform plugin authoring kit

- Status: **Verified and merged** in PR [#187](https://github.com/purple-idiot/purpleidiot/pull/187).
- Merge commit: `3c6eae33d7eded7777340b2ba4b89f0cddd7de81`.
- CI: run `47660263125` passed all ten jobs: build/test and wheel/sdist packaging audits on Python 3.9–3.13, plus MPS optional-extra tests on all five versions.
- Added a configurable starter scaffold in `examples/quenting/platform_plugin/plugin_template.py`; platform, inputs and outputs are supplied explicitly by the application.
- Added `SyntheticParameterPassthroughPlugin`, a deliberately non-physical example that demonstrates registration, discovery, explicit selection, evaluation and output validation.
- Added a CLI example requiring an explicit `--platform` argument; there is no default platform.
- Added `docs/quenting-plugin-authoring.md`, example README and tests covering the full lifecycle, all five supported platform identifiers as synthetic fixtures, incompatible devices and uncertainty non-inference.
- No physical model, solver, hardware integration or accuracy claim is included.
- Next: Q3.6 opt-in installed-plugin metadata discovery and explicit trust/load lifecycle; listing must not import or execute plugin code.

## Q3.7 — Reference validation harness (verified)

- Status: **Verified and merged** in PR [#189](https://github.com/purple-idiot/purpleidiot/pull/189).
- Merge commit: `89d4cd0a57e0bdfea3da756ac87f3f1dec529601`.
- CI run `47663186041` passed all ten jobs: build/test and wheel/sdist packaging audits on Python 3.9–3.13, plus MPS optional-extra tests on all five versions. The initial run exposed a floating-point assertion issue in the test; the assertion was corrected to use numerical tolerance and the complete rerun passed.
- Implemented `ReferenceOutputMapping`, `ReferenceValueComparison`, `ReferenceValidationReport` and `validate_platform_model_against_reference`.
- Requires explicit one-to-one mappings for every dataset parameter and model output, including qubit scope and exact unit strings.
- Records signed and absolute differences; caller-supplied absolute tolerances are evaluated only in the declared unit. No tolerance means `None`, not an inferred pass.
- Retains dataset/source/version, model/device identity, reference/model uncertainty semantics and coverage factors, plus both uncertainty values per comparison.
- No uncertainty propagation, conversion, confidence inference or physical-validation claim. Synthetic fixtures remain clearly synthetic.
- Developer guide: [reference validation harness](quenting-reference-validation.md).

## Q3.8 — Reference dataset manifest and integrity workflow (next)

- Define a versioned manifest for reference datasets with deterministic canonical serialization and a content digest.
- Retain source URL/citation, publisher, license/usage terms, retrieval timestamp and evidence classification without inventing missing metadata.
- Add import/export round-trip checks and reject digest mismatches or unsupported manifest versions.
- Make clear that a digest detects content changes but does not prove source authenticity, accuracy or permission to use the data.
- No automatic downloads or platform selection; the application/user supplies the dataset.

## Q3.6 — Installed plugin discovery and trust lifecycle (verified)

- Status: **Verified and merged** in PR [#188](https://github.com/purple-idiot/purpleidiot/pull/188).
- Merge commit: `6a9a53cf6702051cb6aa2788a7330fca083f96fc`.
- CI run `47661364638` passed all ten jobs: build/test and wheel/sdist packaging audits on Python 3.9–3.13, plus MPS optional-extra tests on all five versions.
- Added `PlatformPluginCatalog`, `InstalledPlatformPlugin` and `PLATFORM_MODEL_ENTRY_POINT_GROUP` using the `idiot.quenting.platform_models` Python entry-point group.
- `discover()` lists entry-point and distribution metadata without calling `EntryPoint.load()` or inspecting plugin capabilities; six focused tests cover discovery, approval gating and invalid plugin objects.
- `load(candidate, approved=True)` is an explicit host approval gate; loading imports and executes code in-process. This is not a sandbox or cryptographic trust mechanism.
- Host applications retain responsibility for package review, dependencies, isolation and trust policy. No platform is selected or prioritized by discovery.
- Developer guide: [plugin discovery and trust lifecycle](quenting-plugin-discovery.md).

## Q3.7 — Reference-validation harness (next)

- Define a platform-neutral validation report for comparing declared plugin outputs with versioned reference datasets.
- Require explicit parameter/output mappings and exact unit compatibility; do not infer conversions.
- Preserve source, dataset version, uncertainty semantics, coverage factor and comparison conditions.
- Keep synthetic fixtures, published reference values, user-supplied measurements and hardware observations clearly distinguished.
- Do not claim physical validation solely because a software comparison passes; no platform is selected by default.

## Q3.4 — User-selectable platform-model registry

- Status: **Verified and merged** in PR [#186](https://github.com/purple-idiot/purpleidiot/pull/186).
- Added `PlatformModelRegistry` with explicit registration, stable capability listing, exact model-ID lookup, explicit selection, optional explicit replacement and unregistration.
- Multiple models may target the same platform. No default platform or automatic fallback is selected.
- Selection validates Q3.3 input requirements and exact units, then requires the plugin's own validation report to pass. Selection does not execute `evaluate`.
- Added synthetic tests for registration, same-platform coexistence, duplicate protection, explicit replacement, selection, compatibility failures, plugin rejection, unregistration and malformed plugins.
- Added public export, API documentation and wheel/sdist required-file audit.
- Merge commit: `5f5d51ed22252306580f261a3e3cbf110ade442e`.
- CI: run `47659608006` passed all ten jobs: build/test and packaging audits on Python 3.9–3.13 and MPS optional-extra tests on all five versions.
- Next: Q3.5 plugin-authoring scaffold and synthetic example package; no default platform.

## Q3.3 — Provider-neutral platform-model plugin contract

- Status: **Verified and merged** in PR [#184](https://github.com/purple-idiot/purpleidiot/pull/184).
- Branch: feature/quenting-q3-platform-model-contract.
- Merge commit: `5054c39fc9e86315356e1537e32ad22054b09a76`.
- CI: run `47657945054` completed successfully with all ten jobs passing. Build/test and wheel/sdist audits passed on Python 3.9–3.13; MPS optional-extra tests passed on all five versions.
- API: `ParameterRequirement`, `ModelOutputSpec`, `PlatformModelCapabilities`, structural `PlatformModelPlugin`, `PlatformModelValidationReport`, `PlatformModelOutput`, `PlatformModelResult`, `validate_platform_model_inputs` and `validate_platform_model_result`.
- Inputs: required/optional device-scoped and per-qubit parameters; exact unit matching; platform compatibility; missing fields reported without invented defaults.
- Outputs: declared device/per-qubit result fields, required/optional outputs, model/device identity and version checks, signed finite values, non-negative uncertainty and explicit uncertainty semantics.
- Tests: required and optional input coverage; per-qubit requirements; platform/unit mismatch; output declaration, scope and unit checks; signed output values; structural plugin protocol; expanded uncertainty coverage factor.
- Scope boundary: protocol and validation only. No platform solver, Hamiltonian generation, unit conversion, uncertainty propagation, hardware adapter or physical-accuracy claim.
- Next: Q3.4 platform plugin discovery, registration and explicit user selection; no framework-wide target platform is assumed.

## Q3.2 — Reference dataset validation and uncertainty semantics

- Status: **Verified and merged** in PR [#183](https://github.com/purple-idiot/purpleidiot/pull/183).
- Branch: feature/quenting-q3-reference-data-validation.
- Merge commit: `2ae8a7af28e452ff2704ee1573a04f9af39a328b`.
- CI: run `47657327988` completed successfully with all ten jobs passing. Build/test and wheel/sdist package audits passed on Python 3.9–3.13; MPS optional-extra tests passed across all five versions.
- API: `ReferenceDataset`, `ReferenceParameterMapping`, `REFERENCE_DATASET_SCHEMA_VERSION`, and `UNCERTAINTY_SEMANTICS`.
- Dataset contract: versioned identity, source, platform, parameter records, JSON-safe metadata and round-trip serialization.
- Mapping: every distinct source parameter must map exactly once; unit strings must match exactly; values, uncertainty and provenance are preserved. No conversion or dimensional inference.
- Uncertainty labels: unspecified, standard uncertainty, expanded uncertainty (requires positive coverage factor), and interval half-width. Missing uncertainty remains unknown. No uncertainty propagation or confidence inference is performed.
- Tests: serialization; metadata/schema/platform validation; duplicate parameter scope; complete mapping coverage; duplicate source/target mappings; unit mismatch rejection; coverage-factor semantics.
- Scope boundary: synthetic fixtures only; no external downloads, physical solver, calibration fit, hardware dependency or experimental-accuracy claim.
- Next: Q3.3 provider-neutral platform-model plugin protocol.

## Q3.1 — Provider-neutral device digital-twin schema

- Status: **Verified and merged** in PR [#182](https://github.com/purple-idiot/purpleidiot/pull/182).
- Branch: feature/quenting-q3-device-model-schema-clean.
- Merge commit: `14231b9384de83b514f50a952fddd9d29802bb80`.
- CI: run `47656378592` completed successfully with all ten jobs passing. Build/test and package audits passed on Python 3.9, 3.10, 3.11, 3.12 and 3.13; MPS optional-extra tests also passed across all five versions.
- Files: src/idiot/quenting/device_model.py; public exports in src/idiot/quenting/__init__.py; tests/test_quenting_device_model.py; docs/quenting-device-model.md; packaging audit and roadmap/progress updates.
- API: DeviceParameter and DeviceDigitalTwin, schema version 1.0, explicit units, optional uncertainty, source/method/time provenance, optional confidence, optional qubit scope, normalized connectivity and JSON-safe metadata; as_dict/from_dict round-trip.
- Scope boundary: data contract only. No physical solver, unit conversion, inferred values, hardware connection, or claim of predictive digital-twin accuracy.
- Tests added: serialization/provenance round-trip; finite-value and uncertainty validation; timezone-aware timestamp validation; duplicate parameter scope and invalid qubit rejection; schema-version and connectivity rejection.
- Next: Q3.3 provider-neutral platform-model plugin protocol.

### 2026-12-06 — Q3.1 verified and merged

- PR: [#182](https://github.com/purple-idiot/purpleidiot/pull/182), merged successfully.
- Merge commit: `14231b9384de83b514f50a952fddd9d29802bb80`.
- CI run: `47656378592` passed all ten jobs; Python 3.9–3.13 build/test matrix and MPS optional-extra jobs passed.
- Packaging audit now explicitly includes `idiot/quenting/device_model.py` in wheel and source-distribution required-file checks.
- Q3.1 schema is verified as a data contract only; no physical solver or predictive accuracy claim.
- Next single task: implement Q3.2 reference-dataset validation and uncertainty semantics with synthetic fixtures.

### 2026-12-06 — Q3.2 verified and merged

- PR: [#183](https://github.com/purple-idiot/purpleidiot/pull/183), merged successfully.
- Merge commit: `2ae8a7af28e452ff2704ee1573a04f9af39a328b`.
- CI run: `47657327988` passed all ten jobs; Python 3.9–3.13 build/test and packaging audit matrix plus MPS optional-extra matrix passed.
- Added versioned reference data, strict canonical parameter mapping, exact unit matching and declared uncertainty semantics.
- Next single task: define Q3.3 provider-neutral platform-model plugin protocol; no target platform selected yet.

### 2026-12-06 — Q3.3 verified and merged

- PR: [#184](https://github.com/purple-idiot/purpleidiot/pull/184), merged successfully.
- Merge commit: `5054c39fc9e86315356e1537e32ad22054b09a76`.
- CI run: `47657945054` passed all ten jobs across Python 3.9–3.13, including package audits and MPS optional-extra tests.
- First CI exposed two issues, both corrected before merge: signed model output values are valid (e.g. anharmonicity), and the finite-value helper now imports its math dependency. Final matrix passed.
- Next single task: select the first platform for Q3.4; no platform assumption is recorded.

## Q3.12 — Versioned benchmark evidence bundle (verified)

- Status: **Verified and merged** in PR [#194](https://github.com/purple-idiot/purpleidiot/pull/194).
- Merge commit: `62b0b458bec246254adb73cbc0e575ce8f173fb6`.
- CI run `47668368689` passed all ten jobs: Python 3.9–3.13 build/test and wheel/sdist packaging audits, plus all five MPS optional-extra jobs.
- Added `BenchmarkEvidenceBundle` and `BENCHMARK_EVIDENCE_SCHEMA_VERSION`; typed creation archives Q3.9 baseline/candidate suite reports and Q3.11 suite regression output, including explicit pairings, Q3.10 thresholds, provenance and per-run comparisons.
- Added deterministic canonical JSON, SHA-256 integrity digest, schema/structure validation, duplicate-key and non-finite JSON rejection, tamper detection and snapshot accessors. Restore is data-only and never loads plugins.
- Added synthetic tests, public exports, `docs/quenting-benchmark-evidence.md`, roadmap/progress updates and wheel/sdist packaging audit.
- Trust boundary: digest detects content changes; it does not authenticate source, prove accuracy, establish chain of custody or grant usage rights.
- Next: Q3.13 explicit reference-dataset-to-device-digital-twin import mapping.

## Q3.13 — Reference dataset to device digital-twin import (verified)

- Status: **Verified and merged** in PR [#195](https://github.com/purple-idiot/purpleidiot/pull/195).
- Merge commit: `f912107fea98bc1b7633b30b7d8c06b1d3cc401a`.
- CI run `47685313599` passed all ten jobs: Python 3.9–3.13 build/test and wheel/sdist packaging audits, plus all five MPS optional-extra jobs.
- Added `REFERENCE_DEVICE_IMPORT_SCHEMA_VERSION`, `ReferenceDatasetDeviceImportResult` and `import_reference_dataset_to_device`.
- Requires explicit complete parameter mappings, exact units and platform match, valid qubit scope, and collision-free additive import. No unit conversion, overwrite or inferred values.
- Preserves per-parameter values/units/uncertainty/provenance; dataset identity/version/source/metadata/uncertainty semantics/coverage factor; and manifest provenance/digest when supplied. Appends import history to the digital twin metadata. Bare dataset manifest-only fields remain explicitly absent.
- Added synthetic acceptance tests, public exports, developer guide `quenting-reference-device-import.md`, and wheel/sdist packaging audit entry.
- Trust boundary: import does not prove that the reference dataset describes the target device, authenticate the source, establish accuracy or grant data-use rights.
- Next: Q3.14 versioned digital-twin revision snapshots and parameter-change reports.

## Session handoff protocol

Update this file at the end of every meaningful work session and after every completed phase or blocker. Always record:

1. Date and branch.
2. Current phase and task identifier.
3. Status: Planned, In progress, Implemented, Verified or Blocked.
4. Files changed and commit/PR links.
5. Exact tests run and their results (including environment).
6. Findings, limitations, regressions and corrective actions.
7. Next single actionable task.
8. Any external dependency or user decision needed.

When resuming after a chat interruption, read this file first, then inspect the branch and latest CI/PR state. Treat GitHub state and test output as authoritative; do not infer completion from this register alone.

## Q1 initial code audit — 2026-12-06

- Status: In progress — baseline implementation/test audit.
- Files inspected: `simulator.py`, `density.py`, `physics.py`, `pulse.py`, and `tests/test_quenting.py`.
- Existing strengths: single-qubit gate matrices and state-vector normalization check; deterministic seeded sampling; density trace check; Hamiltonian normalized-input validation; pulse normalization check; Bell-state and selected noise-channel tests.
- Coverage gaps to close before advanced backends:
  - State-vector: exhaustive one- and two-qubit gate reference matrices, inverse/identity properties, probability-sum and sampling edge cases, gate-order/bit-order conventions.
  - Density matrix: Hermiticity, positive-semidefinite behavior, trace preservation after each channel, pure-state equivalence to state-vector output, and channel edge cases.
  - Hamiltonian: Hermiticity/energy conservation under step refinement, RK4 convergence, negative/zero duration behavior and validation of non-finite amplitudes.
  - Pulse: analytic unitary reference cases, zero-drive/detuning cases, sequential composition, duration and norm edge cases.
  - Cross-engine: seeded reproducibility and exact comparison for small circuits; explicitly document where stochastic noise semantics differ.
- Numerical concern to investigate: RK4 evolution currently renormalizes the final state before returning. Tests should quantify norm and energy drift before deciding whether to expose pre-normalization diagnostics or tighten step-size guidance; normalization must not hide an inaccurate integration result.
- No code changes or new tests have been made in Q1 yet; this is an audit checkpoint, not a completed phase.
- Next task Q1.1: add analytic gate/channel invariants and property-style deterministic tests for small circuits, then run focused tests and full CI.

## Work log

### 2026-12-06 — Q1.5 cross-engine validation increment

- Branch: `feature/quenting-q1-cross-engine-validation` (based on merged `main` commit `5860288aaebe709a848856d41c0348b83552812d`).
- Changed: `tests/test_quenting.py` (four new cross-engine validation methods).
- Coverage: pure-state density outer-product equivalence; Hamiltonian/RX gate equivalence; rectangular pulse/Hamiltonian equivalence; Bell-state probability agreement between state-vector amplitudes and density diagonal.
- Tolerances: absolute amplitude/density tolerances of `1e-9` for direct gate/density checks and `2e-8` for RK4 comparisons. These are provisional software-test tolerances, not hardware accuracy claims.
- Tests: pending GitHub Actions; no pass claim yet.
- Next: inspect CI and resolve any model inconsistencies before Q1.6 backend contract.

### 2026-12-06 — Q1.4 rectangular pulse validation increment

- Branch: `feature/quenting-q1-pulse-validation` (based on merged `main` commit `4bb80942446c236fb1e77cb2739e1eb30398c856`).
- Changed: `tests/test_quenting.py` (five new pulse validation methods).
- Coverage: analytic X/Y drive axes, detuning-only Z phase, zero-drive identity, sequential composition order and duration metadata, unitarity/norm and target-qubit isolation.
- Tests: pending GitHub Actions; no pass claim yet.
- Next: inspect CI, correct failures and then start Q1.5 cross-engine checks.

### 2026-12-06 — Q1.3 Hamiltonian validation increment

- Branch: `feature/quenting-q1-hamiltonian-validation` (based on merged `main` commit `fe2e9ef905b51d807d7464fdae8eae6bb2cfd475`).
- Changed: `tests/test_quenting.py` (five new Hamiltonian validation methods).
- Coverage: analytic one-qubit X evolution; RK4 convergence versus analytic amplitudes; energy-drift reduction under step refinement; zero-duration identity and negative-duration reversibility; rejection of NaN/infinite durations.
- Tests: pending GitHub Actions; no pass claim yet.
- CI run `47602255182` failed on all five Python versions due to an invalid test assumption: normalized RK4 output showed exactly zero coarse energy drift, so asserting a strictly smaller fine drift was incorrect. Corrected the test to assert energy conservation within tolerance at both resolutions; analytic state-vector convergence remains separately tested. Re-run pending.

- Next: inspect CI and fix issues; then move to pulse evolution.

### 2026-12-06 — Q1.2 density-matrix validation increment

- Branch: `docs/quenting-roadmap-and-progress`.
- Changed: `tests/test_quenting.py` (four new density-matrix test methods).
- Coverage: pure-state outer-product equivalence; Hermiticity and unit trace; positive-semidefinite quadratic-form probes; amplitude/phase damping and depolarizing endpoint/intermediate values; measurement probability normalization; seeded sampling reproducibility.
- Tests: GitHub Actions pending for latest branch head. No passing claim yet.
- Next: inspect matrix checks on CI and investigate any physical/channel invariant failure.

### 2026-12-06 — Q1.1 first implementation increment

- Branch: `docs/quenting-roadmap-and-progress`.
- Changed: `tests/test_quenting.py` (five new state-vector invariant/reference tests).
- Coverage added: unitary norm preservation for all supported single-qubit gates; inverse and period identities for one- and two-qubit gates; analytic Bell/GHZ probability support; probability normalization and seeded measurement reproducibility; little-endian qubit-index/bitstring convention.
- Tests: first GitHub Actions matrix ran 909 tests on each Python version but failed on one test assertion using a nonexistent `SimulationResult.observed` attribute. The implementation exposes `probabilities`; corrected the test to compare that documented result field. Re-run pending.
- Findings: existing simulator already checks state norm after circuit execution; this increment adds independent behavior-level regression tests.
- Next: verify CI for the combined state-vector/density-matrix test batch; then begin Q1.3 Hamiltonian integration validation.

### 2026-12-06 — Roadmap baseline

- Branch: `docs/quenting-roadmap-and-progress`
- Status: In progress — documentation setup.
- Added a phased roadmap from simulation validation through integrated physical qualification.
- Established Q1 as the next implementation phase.
- Tests: documentation-only change; repository CI to be run by PR.
- Findings: the existing foundation is a software engineering workbench, not a validated physical chip-to-production system.
- Next: complete documentation integration, open PR, then begin Q1 simulator audit and invariant tests.


### 2026-12-06 — Q1.7 reproducible benchmark baseline

- Branch: `feature/quenting-q1-benchmark-baseline`, based on main `befee09e346eb58f60748393d3b90a1c36141195`.
- Added: `scripts/quenting_benchmark.py`, `docs/quenting-benchmarking.md`, and three CLI/schema/limit tests in `tests/test_quenting.py`.
- Harness: dependency-free deterministic `layered` and `bell_chain` circuit families; configurable qubits, warm-ups, repetitions, shots and seed; JSON report with Python/platform metadata, gate count/depth, minimum/median wall time, `tracemalloc` peak and backend analytical payload estimates.
- Safety/interpretation: no timing threshold in CI; backend qubit-limit combinations are recorded as skips; `tracemalloc` is not RSS and theoretical payload excludes Python containers/native allocations/workspaces.
- Baseline before work: main commit `befee09e346eb58f60748393d3b90a1c36141195`; main CI run `47611213632` completed success on Python 3.9–3.13.
- Tests: PR matrix pending; no Q1.7 pass claim until all jobs are inspected.
- Next: open PR, inspect five Python jobs and merge only after successful validation.

## Q2.1 — Sparse state-vector implementation

- Status: In progress; branch feature/quenting-q2-sparse-statevector, based on main 22158ee3132d67f71324713f75a0f8d41e3fc427.
- Design: dictionary-backed basis-index to complex-amplitude state; exact zero removal only; no thresholding, truncation or implicit approximation. Qubit 0 remains the least-significant bit.
- Scope: single-qubit gates, CX/CZ/SWAP, existing stochastic Pauli trajectory noise, seeded terminal measurement and readout error. Dense conversion is not implicit; backend registry integration is deferred.
- Acceptance tests cover dense-equivalence, support cleanup, 26-qubit low-support execution, deterministic noisy sampling, result accessors, readout behavior and validation.
- Files: src/idiot/quenting/sparse.py, public exports, tests/test_quenting.py, docs/quenting-sparse.md, roadmap and this register.
- Tests/CI: pending GitHub Actions; no pass claim until matrix results are checked.
- Limitations: sparse support can still grow exponentially; Python dictionary overhead may exceed dense storage at high support. This is not a performance claim or physical-device validation.
- Next action: inspect CI, fix failures, then merge only after Python 3.9–3.13 pass.


- First CI run `47626283646` failed on Python 3.9–3.13 in the support-cleanup test: two Hadamard gates returned amplitude `0.9999999999999998` rather than bit-exact `1.0`. The implementation correctly removed the exact-zero companion amplitude; the test incorrectly required bit-exact floating-point unity. Corrected the test to assert the exact support set and compare amplitude within 1e-12. Re-run pending.



### 2026-12-06 — Q2.1 sparse state-vector verified and merged

- Branch: `feature/quenting-q2-sparse-statevector`.
- PR: [#171](https://github.com/purple-idiot/purpleidiot/pull/171), merged successfully.
- Merge commit: `372c0b9ea732182d232525fdb14d59ee88564058`.
- CI run: `47632618895` completed successfully; Python 3.9, 3.10, 3.11, 3.12 and 3.13 all passed.
- Added `SparseStateVectorSimulator` and `SparseSimulationResult`, public exports, design/API documentation and acceptance tests.
- Coverage: dense equivalence for supported gates; exact support cleanup; 26-qubit low-support execution without dense allocation; deterministic Pauli-noise trajectories and sampling; readout error; invalid-input and register-limit validation.
- Semantics: exact-zero removal only; no thresholding, truncation, implicit approximation, or dense conversion. Sparse support may still grow exponentially; dictionary overhead may exceed dense storage at high support.
- Deferred: sparse backend-registry integration and sparse resource estimation. These need explicit resource semantics and separate validation.
- Status: Q2.1 Verified. Q2 remains In progress.
- Next: Q2.2 tensor-network/MPS simulator design and acceptance criteria.



## Q2.2 — Tensor-network/MPS simulator design and implementation

- Status: **Verified — Q2.2a–Q2.2e complete.**
- Design/API: [MPS simulator design and API](quenting-mps.md).
- Q2.2a contract merged in PR #173 (merge commit `61c9d12d56ef0d2d58e961224d306e9eaf6ab856`): q0 is LSB, tensor/site ordering, gate index conventions and analytic product/Bell/GHZ references.
- Q2.2b exact evolution merged in PR #174 (merge commit `0a95df4099808ec2e6f7b7da30a77ccf4f765aaf`); CI run `47637393397` passed core and MPS optional-extra jobs on Python 3.9–3.13.
- Q2.2c controlled truncation merged in PR #175 (merge commit `30b22b9b7a77532ea70c60d07eb3f0ed5b72b38a`); CI run `47637723027` passed all ten jobs on Python 3.9–3.13. Zero tolerance is exact; positive tolerance opts into per-split relative discarded squared Schmidt-weight limits. External environments are canonicalized before truncation. The cumulative discarded-weight sum is a diagnostic indicator, not a rigorous global error bound.
- Q2.2d routing and terminal sampling merged in PR #176 (merge commit `09522fc2f755327425728926c54521776234231b`); CI run `47638232889` passed all ten jobs on Python 3.9–3.13. Non-adjacent CX/CZ/SWAP use temporary adjacent SWAP routing and restore logical order; seeded sequential terminal sampling contracts MPS suffix norms without dense statevector expansion.
- Q2.2e benchmark and documentation merged in PR #177 (merge commit `32934367d505eeb490c21911e5f10ac109a1ffab`); CI run `47638625664` passed all ten jobs on Python 3.9–3.13. Benchmark JSON schema v2 includes opt-in MPS rows with tensor payload, bond dimension, truncation and approximation diagnostics.
- No performance or speedup claim is made. Tensor payload excludes Python overhead, NumPy workspaces and process RSS; tracemalloc excludes NumPy native allocations.

## Q2.3 — Stabilizer and Clifford simulator

- Status: **Verified** — merged in PR #178 (merge commit `29be70b485d4a8860bfc95da8e2c4ab1e69b7a2e`).
- CI run `47639141593` passed all five core matrix jobs and all five MPS optional-extra jobs on Python 3.9–3.13.
- Implementation: dependency-free stabilizer generators encoded as `i^phase X^x Z^z` bitmasks; Clifford conjugation for X/Y/Z/H/S/CX/CZ/SWAP; terminal outcomes sampled uniformly from the exact affine GF(2) solution space defined by Z-only stabilizers.
- Public API: `StabilizerSimulator`, `StabilizerState`, `StabilizerRunResult`.
- Tests: dense probability-distribution cross-checks, Bell/GHZ and phase-sign cases, CZ/SWAP/reversed-control cases, seeded sampling, q0-LSB bitstrings, 80-qubit GHZ sampling, distribution expansion guard and non-Clifford rejection.
- Limitations: non-Clifford T/rotations, noise channels and mid-circuit measurement are unsupported. No dense statevector is constructed during terminal sampling.

## Q2.4 — Optional GPU acceleration

- Status: **Design contract merged** in PR #179 (merge commit `c4b11c75769a072667d1807d52c65500b6e2e9b1`); implementation awaits selection of a supported NVIDIA GPU/CUDA runtime.
- Design note: `docs/quenting-gpu.md`.
- Candidate: CuPy-backed NVIDIA CUDA dense statevector simulator; lazy optional dependency, explicit device selection and no silent CPU fallback.
- No CUDA dependency or GPU implementation has been added. Actual GPU execution, numerical equivalence, memory-transfer behavior and performance claims require a real supported GPU runner.
- No hardware decision is needed for Quenting core or the next software phases. A GPU model/runtime is needed only if and when a specific CUDA provider is packaged and validated.

## Q2.5 — Backend registry integration and cross-backend equivalence

- Status: In progress — implementation/acceptance stage.
- Goal: expose sparse, MPS and stabilizer simulators through the explicit capability registry without making optional dependencies mandatory.
- Requirements: backend-specific operation/noise capabilities; explicit backend selection; no automatic fallback; safe memory-limit behavior when a backend has no reliable static memory estimate.
- Acceptance: equivalent ideal-circuit measurement distributions across dense, sparse, MPS and stabilizer where their supported gate sets overlap; explicit rejection of unsupported operations/noise; registry tests for limits and optional dependencies.
- Implementation on branch `feature/quenting-q2-backend-integration`: default registry now includes dense statevector, density matrix, sparse statevector and stabilizer adapters; MPS is opt-in via `include_mps=True` because it requires NumPy.
- Resource estimates: dense backends retain complex128 payload estimates; sparse/MPS/stabilizer advertise `unknown_state_dependent`, and registry memory-capped selection excludes them rather than treating an unknown estimate as zero memory.
- Tests: capability discovery, sparse/stabilizer and MPS exact-distribution cross-checks against dense, noise/non-Clifford rejection, fail-closed memory caps, explicit MPS registration and benchmark integration; all passed in CI.

## Blockers and decisions

- First physical target platform not selected.
- No real PDK/foundry, QPU provider or laboratory instrument integration selected.
- Hardware-backed qualification requires access to the relevant equipment, process data and measurements.


### 2026-12-06 — Software-first roadmap correction

- Decision: Quenting is a software framework. Physical hardware is an optional execution/validation target, never a prerequisite for core development, CPU-only use, simulator work, or provider-neutral APIs.
- Q2.4 remains an optional GPU acceleration extension. Provider-specific packaging and real-device validation can be scheduled independently; lack of a GPU must not block Q3 or other software work.
- Corrected stale checkpoint text that incorrectly pointed back to Q2.3 and treated GPU target selection as the next global action.
- Next: Q3.1 provider-neutral device-model schema and validation, using synthetic fixtures and documented reference data.

### 2026-12-06 — Q1.7 verified and merged

- PR: [#170](https://github.com/purple-idiot/purpleidiot/pull/170), merged successfully.
- Merge commit: `8517893895b15f98507b6dd0fef5ccc917989f7a`; verified as current `main` HEAD.
- CI run: `47614123016` completed success; Python 3.9, 3.10, 3.11, 3.12 and 3.13 all passed.
- Q1 acceptance: Q1.1–Q1.7 complete; Q1 phase marked Verified. Benchmark timings remain observational and environment-specific; no speed threshold or hardware performance claim is made.
- Next phase: Q2 advanced simulation, beginning with sparse state-vector design and acceptance tests.

### 2026-12-06 — Q3.4 platform registry implementation staged

- Branch: `feature/quenting-q3-platform-plugin-registry`.
- Added `PlatformModelRegistry`, public exports, synthetic acceptance tests and registry documentation.
- Registry selection is explicit by model ID, validates device/plugin compatibility, and never evaluates a model during lookup.
- Updated wheel/sdist package audit and platform-model contract docs.
- CI and merge status: pending; do not mark Q3.4 verified until all required jobs pass.

### 2026-12-06 — Q3.5 plugin authoring kit staged

- Branch: `feature/quenting-q3-plugin-authoring-kit`.
- Added configurable plugin template, synthetic lifecycle example, required-platform CLI, authoring guide, README and acceptance tests.
- Platform remains an explicit user/application input; synthetic example outputs are not physical predictions.
- CI and merge status: pending; do not mark Q3.5 verified until all required jobs pass.


### 2026-12-06 — Q3.6 installed plugin discovery implementation

- Branch: `feature/quenting-q3-plugin-discovery`.
- Added `plugin_discovery.py`, public exports, entry-point metadata discovery, explicit approval-gated loading, developer documentation and six focused tests.
- Discovery does not call `EntryPoint.load()`; tests assert no load occurs until approved.
- Added the new module to wheel/sdist packaging audit.
- Security limitation: approval is an explicit host decision, not sandboxing; loaded Python code executes in-process.
- CI and merge status: pending. Next: inspect focused test and all ten CI jobs; fix failures before merge.


### 2026-12-06 — Q3.6 verified and merged

- PR: [#188](https://github.com/purple-idiot/purpleidiot/pull/188), squash-merged successfully.
- Merge commit: `6a9a53cf6702051cb6aa2788a7330fca083f96fc`.
- CI run `47661364638` passed all ten jobs across Python 3.9–3.13, including packaging audits and MPS optional-extra tests.
- Entry-point metadata discovery is import-free; selected plugin loading is explicit and executes code in-process. Host trust/sandbox policy remains outside Quenting.
- Next: Q3.7 platform-neutral reference-validation harness.


### 2026-12-06 — Q3.7 reference validation implementation

- Branch: `feature/quenting-q3-reference-validation`.
- Added the comparison API, public exports, ten focused acceptance tests, developer guide and wheel/sdist package audit entry.
- Comparison semantics are explicit: exact units, complete mapping, caller-supplied absolute tolerances only; uncertainty metadata is retained but never combined or used to infer tolerance.
- CI and merge status: pending. Next: inspect focused tests and all ten CI jobs before merge.


### 2026-12-06 — Q3.7 verified and merged

- PR: [#189](https://github.com/purple-idiot/purpleidiot/pull/189), squash-merged successfully.
- Merge commit: `89d4cd0a57e0bdfea3da756ac87f3f1dec529601`.
- CI run `47663186041` passed all ten jobs across Python 3.9–3.13, including packaging audits and MPS optional-extra tests.
- The initial CI run found a brittle exact float assertion; corrected to `assertAlmostEqual` and reran the full matrix successfully.
- Next: Q3.8 reference dataset manifest and integrity workflow.


### 2026-12-06 — Q3.8 reference dataset manifest verified and merged

- PR: [#190](https://github.com/purple-idiot/purpleidiot/pull/190), squash-merged successfully.
- Merge commit: `b18875d9fd083b95aa713713697958d4bb33fe24`.
- CI run `47664010495` passed all ten jobs: build/test and wheel/sdist packaging audits on Python 3.9–3.13, plus MPS optional-extra tests on all five versions.
- Added `ReferenceDatasetManifest`, separately versioned from the underlying `ReferenceDataset`; deterministic canonical JSON and SHA-256 digest; optional source URI, citation, publisher, license terms and timezone-aware retrieval timestamp; explicit evidence classification; strict import validation and round-trip tests.
- Missing provenance remains unknown. Digest detects content changes but does not authenticate sources, prove accuracy, establish chain of custody or grant usage rights. No downloads or physical-validation claims.
- Next: Q3.9 repeatable platform-model validation benchmark suite.


### 2026-12-06 — Q3.9 validation benchmark suite verified and merged

- PR: [#191](https://github.com/purple-idiot/purpleidiot/pull/191), squash-merged successfully.
- Merge commit: `707cbff999827ce3104e685e067f4cd1fc005f42`.
- CI run `47665707649` passed all ten jobs: build/test and wheel/sdist packaging audits on Python 3.9–3.13, plus MPS optional-extra tests on all five versions.
- Added explicit benchmark case/suite APIs, repeated plugin evaluation, Q3.7 reference comparison, JSON-compatible reports, Q3.8 manifest digest and evidence retention, and observational per-run timing.
- No automatic plugin selection, dataset download, timing thresholds, uncertainty propagation or physical-accuracy claims.
- Next: Q3.10 explicit regression comparison between archived benchmark reports.


### 2026-12-06 — Q3.10 benchmark regression comparison implementation

- Branch: `feature/quenting-q3-benchmark-regression`, based on current `main`.
- Added `BenchmarkRegressionThreshold`, `BenchmarkRegressionValue`,
  `BenchmarkRegressionReport` and `compare_validation_benchmarks`.
- Comparisons require explicit baseline/candidate reports and exact agreement
  on case, dataset/version/source, manifest digest, evidence classification,
  model/device/platform identity, repetition count, mapping/tolerance
  definitions and uncertainty semantics.
- Caller thresholds are exact metric/unit scoped maximum absolute changes.
  Missing thresholds remain unknown; repetitions are compared individually
  in recorded order. No averaging, unit conversion, uncertainty propagation,
  statistical significance or physical-accuracy claims.
- Added synthetic acceptance tests, public exports, developer guide and
  wheel/sdist packaging audit entry.
- CI: run `47666454722` passed all ten jobs across Python 3.9–3.13. PR #192
  squash-merged as `fc0ccd24f1cca1472834b15622b97c125bff22f3`.
- Q3.10 status: Verified. Next: Q3.11 suite-level regression orchestration.


### 2026-12-06 — Q3.11 benchmark suite regression implementation

- Branch: `feature/quenting-q3-suite-regression`, based on current `main`.
- Added `BenchmarkSuiteRegressionPairing`,
  `BenchmarkSuiteRegressionPairResult`, `BenchmarkSuiteRegressionReport`
  and `compare_validation_benchmark_suites`.
- Suite comparisons require caller-supplied one-to-one baseline/candidate
  case pairings and per-pair Q3.10 thresholds. Pairing order is retained;
  unknown, reused, duplicate and unpaired case IDs are reported.
- Each valid pair delegates to the Q3.10 comparator, retaining its strict
  dataset, manifest, evidence, model/device, mapping and uncertainty checks.
- Missing thresholds remain unknown. No automatic matching, positional
  matching, averaging, ranking, aggregate statistics or physical-accuracy
  claims.
- Added synthetic tests, public exports, developer guide and wheel/sdist
  packaging audit entry.
- CI/merge status: pending. Next: run the full ten-job CI matrix and merge only
  if every required job passes.


### 2026-12-06 — Q3.11 benchmark suite regression verified

- PR #193 merged to `main` as
  `1ea74fc040413990be3e083b04c11b802ee64a8e`.
- GitHub Actions run `47667257291` passed all ten jobs: Python 3.9–3.13
  build/test and wheel/sdist packaging audits, plus MPS optional-extra tests
  on all five Python versions.
- Added explicit suite pairing and suite regression report APIs; every valid
  pair delegates to Q3.10. Pairing order is preserved, and missing, unknown,
  reused and duplicate IDs are surfaced without automatic matching.
- Synthetic tests, public exports, developer documentation and packaging
  audit are included.
- Q3.11 status: Verified. Next: Q3.12 versioned benchmark evidence bundle.


## Q4.11 — Explicit Idle-Frame Evolution (verified)

- PR #216 merged to `main` as `db400702dbfd1f75bfde144c2396181a5d1e873f`.
- GitHub Actions run `47730267172` passed all ten jobs: Python 3.9–3.13 build/test and MPS optional-extra checks.
- `PulseSimulator.run_schedule` accepts explicit per-qubit idle detunings; `None` preserves zero-idle evolution.
- Tests cover phase accumulation on an inactive coherent qubit, zero-default equivalence, invalid vector length and non-finite values.
- Limits: no inferred frequency/drift, idle decoherence, clock jitter or physical calibration.
- Status: **Verified**.

## Q4.12 — Pulse Engineering Integration & Release Gate (in progress)

- Q4.12 is the final numbered checkpoint in the approved Q4 phase. No Q4.13 is planned.
- Added focused end-to-end tests in `tests/test_quenting_q4_integration.py` covering FIR-filtered sampled envelopes, schedule constraints, schema-v2 JSON round-trip, simultaneous/combined drives, crosstalk plus idle-frame simulation, normalization, optimizer equivalence, and explicit calibration/timing sensitivity scenarios.
- Added [Q4.12 integration and release-gate criteria](quenting-q4-integration-release-gate.md).
- Remaining acceptance: focused Q4 tests and the complete Python 3.9–3.13/MPS optional-extra CI matrix must pass; record the resulting PR/merge/CI evidence and deploy the updated tracker.
- Leakage/multilevel physics is not claimed; it remains deferred until a concrete model and authoritative reference cases are available.
- Status: **In progress**; Q5 remains planned until Q4.12 is verified.


## Q4.12 — Pulse Engineering Integration & Release Gate (verified)

- PR #217 merged to `main` as `90cbaa4b508b2f22795dabfd63c52a0ccfdf6b40`.
- Pre-merge CI run `47732445967` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests.
- Post-merge main CI run `47732711046` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests.
- The live tracker deployment retry exposed duplicate `github-pages` artifacts. PR #218 corrected this with per-run/per-attempt artifact names and merged as `f985443c5921f6db5fa2eada36fff29fd80eb240`.
- Pages deployment run `47733941087` completed successfully. The deployment workflow is now using a unique artifact name for each attempt.
- Q4.12 remains the final numbered Q4 checkpoint; no Q4.13 is planned. Leakage/multilevel physics and physical instrument validation remain out of scope.
- Status: **Verified**. Q4 is closed on repository CI and tracker-deployment evidence.

## Q5.1 — Versioned Algorithm Library & Quantum Fourier Transform (verified)

- PR #219 merged to `main` as `4cbace281f6f3be3dff9b96e5aa8f2036fa27be3`.
- Pre-merge CI run `47734867362` and post-merge main CI run `47735277282` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests.
- Tracker deployment run `47735277304` completed successfully.
- Added schema version 1, immutable structural resource reports and backend-neutral forward/inverse QFT builders with optional bit-reversal swaps.
- Tests cover Hadamard reference behavior, a two-qubit Fourier basis vector, inverse round-trip, swap omission, resource counts and invalid inputs.
- Resource reports remain structural only; no runtime, shots, physical error budget or hardware estimate is inferred.
- Status: **Verified**.

## Q5.2 — Grover Search (in progress)

- Branch: `quenting/q5-2-grover-search`, based on Q5.1-verified `main`.
- Added `grover_search(qubits, marked_states, iterations=None)` to the versioned algorithm library.
- The caller supplies unique computational-basis indices; a Walsh-parity expansion builds the phase oracle using CX/RZ operations, and H/X/phase-oracle operations build the diffusion reflection.
- Automatic iteration count is derived from the marked-state count; callers may override it explicitly.
- The reference oracle builder is limited to ten qubits because its synthesis is exponential. No application predicate, backend, provider or hardware target is selected.
- Added tests for single/multiple marked states, zero iterations, all-states-marked behavior, resource reports and invalid inputs.
- Added [Q5.2 Grover search documentation](quenting-q5-2-grover-search.md).
- Remaining acceptance: focused tests, full Python 3.9–3.13/MPS CI, packaging checks, merge and tracker deployment.
- Status: **In progress**.


## Q5.2 — Grover Search (verified)

- PR #220 squash-merged to `main` as `daec0c7641fed239307a9033fe3f795213d1c73f`.
- Pre-merge CI run `47735851528` and post-merge main CI run `47738305869` passed all ten jobs across Python 3.9–3.13, including MPS optional-extra tests.
- The post-merge Quenting tracker deployment retry `47738305844` completed successfully.
- The caller-supplied marked-state phase oracle, diffusion operator, automatic/explicit iteration count and structural resource report are included in the merged algorithm library.
- Q5.2 status: **Verified**. Q5.3 is the next active checkpoint.

## Q5.3 — Quantum Phase Estimation (in progress)

- Branch: `quenting/q5-3-quantum-phase-estimation`, based on Q5.2-verified `main`.
- Added `quantum_phase_estimation(precision_qubits, eigenphase)` for the explicitly parameterized eigenunitary `RZ(4π·eigenphase)` acting on target eigenstate `|1>`.
- Controlled powers are decomposed into RZ/CX operations; the inverse QFT is applied to the phase register. Qubit 0 is least-significant.
- The builder returns a backend-neutral `Circuit`, exposes a structural resource report, and makes no backend/provider/hardware selection.
- Added focused tests for exact binary phase recovery, target-state preservation, resource reporting and invalid inputs.
- Added [Q5.3 Quantum Phase Estimation documentation](quenting-q5-3-quantum-phase-estimation.md).
- Remaining acceptance: focused tests, full Python 3.9–3.13/MPS CI and packaging matrix, PR review/merge, post-merge CI and tracker deployment.
- Status: **In progress**.


## 2026-12-07 — Q5.3 verified; Q5.4 VQE implementation started

### Q5.3 post-merge evidence

- PR #221 squash-merged to main as 1824a146022b517a9189f17eb4b898c44fb7edb0.
- Post-merge main CI run 47746679016 completed successfully with all ten jobs: build/test and packaging checks on Python 3.9–3.13, plus MPS optional-extra tests on Python 3.9–3.13.
- Quenting tracker deployment run 47746678951 completed successfully on the same commit. Configure Pages, upload static site and Deploy steps all succeeded.
- Q5.3 status: Verified.

### Q5.4 — Variational Quantum Eigensolver

- Branch: quenting/q5-4-variational-quantum-eigensolver, based on verified Q5.3 main commit 1824a146022b517a9189f17eb4b898c44fb7edb0.
- Architecture audit: reuse Hamiltonian/PauliTerm for real Pauli sums, Circuit for caller-built ansätze, and the explicit SimulationBackend.run() measurement contract. Do not rely on a statevector being available from a backend.
- Design: each non-identity Pauli term is measured independently after basis rotations (H for X, RX(+π/2) for Y, unchanged for Z); identity terms are added exactly. Sampled parity estimates are coefficient-weighted and summed.
- Public API: variational_quantum_eigensolver(ansatz, hamiltonian, initial_parameters, optimizer, backend, shots=1024, seed=None), returning immutable VQEResult.
- Optimizer is a caller-supplied callable optimizer(objective, initial_parameters); backend is a caller-supplied SimulationBackend-compatible object. No automatic optimizer/backend choice and no mandatory SciPy dependency.
- Added implementation module, public exports, focused tests and developer guide; updated roadmap and test plan. Tracker content records Q5.3 verification and Q5.4 in-progress status in the same reviewed change.
- Measurement limitation: one circuit per non-identity term; no commuting-term grouping, readout mitigation, adaptive shots or chemistry integral pipeline.
- Initial PR CI run 47747205421 exercised the ten-job matrix. MPS optional-extra jobs passed; the five-version build/test jobs exposed two test-only issues: a comparison treated equivalent -π and +π ansatz rotations as distinct, and a mixed X/Y/Z sample test asserted an exact zero despite finite-shot variance. The assertions were corrected: angles are compared modulo sign at π, and X/Y basis tests now use separate deterministic Pauli eigenstates. No production implementation defect was identified in those logs.
- Corrected implementation head: `1ac32b772049eb12454781e591775ddb99811cf5`. The branch tree was verified to retain the VQE implementation, tests and tracker while adding the VQE module to the wheel/sdist required-file audit.
- Full supported CI run `47747451234` completed successfully: all ten jobs passed. Each Python 3.9–3.13 build/test job ran 1,139 tests with 23 skips and reported OK; all five MPS optional-extra jobs passed. Wheel and source-distribution packaging audits, clean installs, import smoke tests and optional-extra checks passed.
- Earlier CI failures are retained as corrective evidence: run `47747205421` found the two brittle test assertions; run `47747353439` exposed the missing package-audit entry after an intermediate branch tree update. Both were corrected before the successful head run.
- PR #222 squash-merged as `b20f8d1daa6f3747494740b21fa3e167e95d16c5` after explicit user authorization.
- Post-merge main CI run `47748010553` passed all ten jobs; tracker deployment run `47748010614` passed Configure Pages, Upload static site and Deploy.
- Q5.4 status: **Verified**.


### Q5.4 final verification snapshot

- PR: [#222](https://github.com/purple-idiot/purpleidiot/pull/222), merged.
- Current branch head: 1ac32b772049eb12454781e591775ddb99811cf5.
- CI: run 47747451234 — all 10/10 jobs successful.
- Core build/test: Python 3.9–3.13 each ran 1,139 tests; all reported OK with 23 skips.
- Optional MPS: Python 3.9–3.13 all passed.
- Packaging: wheel and sdist audit includes idiot/quenting/vqe.py; clean wheel/sdist install and optional-extra validations passed.
- Tracker: Q5.4 tracker changes were deployed successfully by run `47748010614`.


## 2026-12-07 — Q5.5 QAOA implementation started

- Branch: `quenting/q5-5-qaoa`, based on verified Q5.4 main commit `b20f8d1daa6f3747494740b21fa3e167e95d16c5`.
- Added `quantum_approximate_optimization(cost_hamiltonian, gammas, betas)` in `idiot.quenting.qaoa`, publicly exported from `idiot.quenting`.
- The first increment accepts real diagonal Pauli-Z cost Hamiltonians only, requires explicit equal-length non-empty finite gamma/beta sequences, initializes `|+>**n`, applies cost terms with a CNOT parity ladder and `RZ(2·gamma·coefficient)`, then applies the standard X mixer with `RX(2·beta)`.
- Identity terms are omitted as global phases. No optimizer, backend, provider, graph encoder, shot policy or hardware target is selected.
- Added focused tests including exact one-edge MaxCut optimum at one-layer reference angles, identity-term equivalence, multi-layer structure, input immutability and invalid-input rejection.
- Added [Q5.5 QAOA documentation](quenting-q5-5-qaoa.md) and the QAOA package-content audit.
- Focused QAOA tests passed in CI. Full pre-merge workflow run `47748727265` passed all ten jobs: Python 3.9–3.13 each ran 1,144 tests with 23 skips; all five MPS optional-extra jobs passed; wheel/sdist package audit and clean installation checks passed.
- PR #223 squash-merged to main as `4083524d43134eec991589f1402d5ae3f5bd4262` after explicit user authorization.
- Post-merge main CI run `47749594928` passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Each Python version ran 1,144 tests with 23 skips; all passed.
- Tracker deployment run `47749594963` completed successfully; Configure Pages, Upload static site and Deploy all passed.
- Q5.5 status: **Verified**.


### Q5.5 pre-merge verification snapshot

- PR: [#223](https://github.com/purple-idiot/purpleidiot/pull/223), merged.
- Branch: `quenting/q5-5-qaoa`.
- CI: [run #47748727265](https://github.com/purple-idiot/purpleidiot/actions/runs/47748727265) — all ten jobs passed.
- Core suite: Python 3.9–3.13 each ran 1,144 tests; all reported OK with 23 skips.
- Optional MPS: Python 3.9–3.13 all passed.
- Packaging: wheel and sdist include `idiot/quenting/qaoa.py`; package audit, clean installs and import checks passed.
- Tracker: Q5.5 changes deployed successfully by run `47749594963`.


## 2026-12-07 — Q5.5 verified; Q5.6 MaxCut reference implementation started

### Q5.5 post-merge evidence

- PR #223 squash-merged to main as `4083524d43134eec991589f1402d5ae3f5bd4262` after explicit user authorization.
- Pre-merge CI run `47748944578` and post-merge main CI run `47749594928` passed all ten jobs. Python 3.9–3.13 each ran 1,144 tests with 23 skips; all five MPS optional-extra jobs passed. Wheel/sdist packaging audits and clean install checks passed.
- Tracker deployment run `47749594963` succeeded: Configure Pages, Upload static site and Deploy completed successfully.
- Q5.5 status: **Verified**.

### Q5.6 — MaxCut encoding and exact classical reference

- Branch: `quenting/q5-6-maxcut-reference`, based on Q5.5 merge commit `4083524d43134eec991589f1402d5ae3f5bd4262`.
- Added `maxcut_hamiltonian(vertices, edges)`, encoding each weighted edge as `w(I - Z_u Z_v)/2`; computational-basis energy equals the weighted cut value.
- Added `maxcut_value(vertices, edges, assignment)` and `solve_maxcut_bruteforce(vertices, edges)`. The exhaustive baseline is intentionally capped at 20 vertices, reports evaluated assignments and deterministically resolves ties by smallest basis index.
- Assignment bit `q` maps to qubit `q`, preserving Quenting's least-significant-qubit convention and direct compatibility with Q5.5 QAOA.
- Added tests comparing Hamiltonian energies with direct cut values for all basis states of a weighted graph, exact classical baseline results, deterministic tie-breaking, graph immutability and fail-closed validation.
- Added [Q5.6 MaxCut reference documentation](quenting-q5-6-maxcut-reference.md), public exports and wheel/sdist package audit entry.
- PR #224 is open on `quenting/q5-6-maxcut-reference`; it is mergeable and unmerged.
- Pre-merge CI run `47749844664` passed all ten jobs. Python 3.9–3.13 each ran 1,149 tests with 23 skips; all passed. All five MPS optional-extra jobs and wheel/sdist packaging checks passed.
- Remaining acceptance: review, explicit merge authorization, post-merge main CI and tracker deployment.
- Status: **Implemented / CI verified; merge and deployment pending**.


### Q5.6 pre-merge verification snapshot

- PR: [#224](https://github.com/purple-idiot/purpleidiot/pull/224), open and unmerged.
- Branch: `quenting/q5-6-maxcut-reference`.
- CI: [run #47749844664](https://github.com/purple-idiot/purpleidiot/actions/runs/47749844664) — all ten jobs passed.
- Core suite: Python 3.9–3.13 each ran 1,149 tests; all reported OK with 23 skips.
- Optional MPS: Python 3.9–3.13 all passed.
- Packaging: wheel/sdist audits, clean installs and optional-extra checks passed.
- Tracker: Q5.6 is marked in progress on the deployed milestone tracker; post-merge deployment will be rechecked after approval.
- No merge performed.


## 2026-12-07 — Q5.6 verified; Q5.7 chemistry reference implementation started

### Q5.6 post-merge evidence

- PR #224 squash-merged to `main` as `274db219181c7311b2feedaf6aa4a7364c942191`.
- Post-merge main CI run `47750547053` completed successfully: all ten jobs passed, including build/test and packaging on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.
- Q5.6 status: **Verified**. The tracker is being updated with the Q5.7 milestone change in this branch; its deployment will be verified after merge.

### Q5.7 — Quantum chemistry reference examples

- Branch: `quenting/q5-7-chemistry-reference`, based on verified Q5.6 main commit `274db219181c7311b2feedaf6aa4a7364c942191`.
- Scope: provide a reproducible, dependency-free, two-qubit electronic-structure teaching fixture using the existing `Hamiltonian`, `Circuit`, `StateVectorSimulator` and VQE APIs.
- The fixture defines its Pauli coefficients explicitly. It is synthetic and is not represented as a real molecule, a measured dataset, an ab initio integral result or a chemically accurate energy prediction.
- The Hartree–Fock reference is `|01>`; the two-qubit singlet-style ansatz spans `cos(theta/2)|01> + sin(theta/2)|10>` and preserves the one-excitation subspace.
- The analytic reference point `theta=-pi/2` is checked against the Hamiltonian eigen-equation and energy `-1.2` in the fixture's arbitrary model units. The Hartree–Fock reference energy is `-1.0`.
- A runnable sampled VQE helper uses an explicitly supplied grid-search optimizer, `StateVectorBackend`, shot count and seed. It does not select a provider, external optimizer or physical backend.
- Added focused tests for model construction, reference state, ansatz subspace, exact eigenstate/energy and invalid parameters, plus a developer guide and tracker update.
- Remaining acceptance: focused tests, full Python 3.9–3.13/MPS CI, packaging checks, review, explicit merge authorization, post-merge CI and tracker deployment.
- Status: **In progress**.


## 2026-12-07 — Q6 started: Q6.1 target profiles

- Q6 roadmap decomposed into eight deliverable increments, Q6.1–Q6.8, covering target constraints, compiler IR, routing/decomposition, scheduling, noise-aware compilation, fault-tolerant resource models, syndrome/decoder interfaces and integrated acceptance.
- Branch: `quenting/q6-1-target-profiles`, based on verified Q5 main commit `2bfcb14593fec55729dda34075144b9e898d3130`.
- Q6.1 adds immutable `TargetProfile`, `TargetCompatibilityIssue`, `TargetCompatibilityReport` and `validate_circuit_for_target`.
- Validation checks declared qubit capacity, supported native gates, two-qubit couplers and optional directed CX orientation. It does not transform, route, schedule or execute circuits.
- Added focused target-profile tests, public exports, API guide and wheel/sdist package audit entry.
- Acceptance pending: focused tests, full Python 3.9–3.13 CI and MPS optional-extra matrix, packaging audit, PR review and explicit merge authorization.
- Status: **In progress; implementation submitted for CI verification only after PR creation**.


## 2026-12-07 — Q6.1 and Q6.2 merged and verified; Q6.3 active

### Q6.1 — Target profiles and native-gate compatibility
- PR [#227](https://github.com/purple-idiot/purpleidiot/pull/227) merged as `052893d97edbaccf7de532d7721711c9f6c71968`.
- Pull-request CI #47761305146 and post-merge main CI [#47774172803](https://github.com/purple-idiot/purpleidiot/actions/runs/47774172803) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Tracker deployment [#47774172863](https://github.com/purple-idiot/purpleidiot/actions/runs/47774172863) succeeded.
- Provides immutable, provider-neutral target profiles and diagnostic-only compatibility reports for qubit capacity, native gates, couplers and directed CX orientation.

### Q6.2 — Compiler IR and explicit pass pipeline
- PR [#228](https://github.com/purple-idiot/purpleidiot/pull/228) merged as `96429b76cfcbdba7f64764862b2ab95a3192bbf9`.
- Rebased onto merged Q6.1 before merge; fresh PR CI [#47774428978](https://github.com/purple-idiot/purpleidiot/actions/runs/47774428978) passed all ten jobs.
- Post-merge main CI [#47774631713](https://github.com/purple-idiot/purpleidiot/actions/runs/47774631713) passed all ten jobs; tracker deployment [#47774631731](https://github.com/purple-idiot/purpleidiot/actions/runs/47774631731) succeeded.
- Provides immutable `CircuitIR` and `IRInstruction`, strict versioned interchange, canonical JSON/SHA-256 content identity, explicit ordered `CompilerPipeline` and deterministic per-pass provenance.
- IR round-trip remains limited to the current unitary Circuit gate subset. No implicit optimizer, measurement/classical-control IR, target, routing, schedule or hardware execution is selected.

### Q6.3 — Gate decomposition and connectivity-aware routing (verified)
- PR [#229](https://github.com/purple-idiot/purpleidiot/pull/229) merged as `7acea3c77906fc447878362af64584d789d89e82`.
- Latest-head pull-request CI [#47776075231](https://github.com/purple-idiot/purpleidiot/actions/runs/47776075231) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Tracker deployment [#47779095048](https://github.com/purple-idiot/purpleidiot/actions/runs/47779095048) succeeded. Post-merge main CI [#47779095358](https://github.com/purple-idiot/purpleidiot/actions/runs/47779095358) passed all ten jobs.
- Adds explicit native-basis translation, topology-aware routing, directed-CX constraints, logical-to-physical placement and statevector equivalence tests. No vendor or physical-execution claim is implied.

### Q6.4 — Scheduling and resource-aware reports (verified)
- Add a deterministic list scheduler that preserves source order on each qubit and overlaps independent operations.
- Require caller-supplied positive finite gate durations and an explicit time-unit label; allow per-operation duration overrides over gate-name defaults.
- Support named resource capacities and per-operation resource assignments; schedule each operation at the earliest feasible time after its qubit dependencies and resource availability.
- Report dependency depth, makespan, total gate time, critical-path time, average and peak parallelism, and per-resource busy time, peak usage and utilization.
- Optional target-profile validation rejects circuits that violate declared gate, capacity, coupler or directed-CX constraints.
- Keep duration and resource data explicit. No vendor timing, calibration, pulse duration, cost or hardware performance is inferred.
- Q6.4 PR [#230](https://github.com/purple-idiot/purpleidiot/pull/230) merged as `b2eace99d8b3f96057e759361443463956971b8a`. Pre-merge CI [#47780202462](https://github.com/purple-idiot/purpleidiot/actions/runs/47780202462) passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Post-merge main CI [#47796565140](https://github.com/purple-idiot/purpleidiot/actions/runs/47796565140) passed all ten jobs; tracker deployment [#47796564790](https://github.com/purple-idiot/purpleidiot/actions/runs/47796564790) succeeded.


### Q6.5 — Noise-aware compilation model comparison (verified)
- Add an explicit caller-data model for per-gate error probabilities, optional uncertainty and cost metadata.
- Compare source and candidate circuits using multiplicative independent-gate survival; retain provenance and model assumptions.
- Report expected success/error and uncertainty indicators without treating them as confidence intervals.
- Fail closed for missing gate data and invalid probabilities, uncertainty or costs. No inferred vendor data, automatic rewrite, semantic-equivalence claim or physical-improvement claim.
- PR [#231](https://github.com/purple-idiot/purpleidiot/pull/231) merged as `654f2e5ad59e8e0b51c55f82e45695977c9debe2`; PR CI #47796864447 passed all ten jobs, post-merge main CI [#47797077239](https://github.com/purple-idiot/purpleidiot/actions/runs/47797077239) passed all ten jobs, and tracker deployment [#47797077250](https://github.com/purple-idiot/purpleidiot/actions/runs/47797077250) succeeded.


### Q6.6 — Logical-qubit and fault-tolerant resource estimation (verified)
- Add an explicit caller-calibrated rotated-surface-code scaling model; no implicit threshold or device defaults.
- Select the smallest odd code distance meeting the requested block logical-error target, or report `target_met=False` at the configured maximum.
- Calculate per-logical and total physical-qubit overhead from caller-supplied area, linear and constant coefficients.
- Preserve model provenance and assumptions; explicitly bound independent-patch and scaling-law assumptions.
- Add deterministic tests for monotonicity, boundary conditions, invalid inputs, unmet targets and serialization.
- PR [#232](https://github.com/purple-idiot/purpleidiot/pull/232) squash-merged as `7b6500631c34fc404211d460830741394af1a4d1`.
- Latest-head PR CI [#47797445112](https://github.com/purple-idiot/purpleidiot/actions/runs/47797445112) completed successfully: all ten jobs passed, including Python 3.9–3.13 build/test and all five MPS optional-extra jobs.
- Post-merge main CI [#47797719048](https://github.com/purple-idiot/purpleidiot/actions/runs/47797719048) completed successfully: all ten jobs passed. Tracker deployment [#47797718751](https://github.com/purple-idiot/purpleidiot/actions/runs/47797718751) succeeded.
- Public API: `LOGICAL_RESOURCE_SCHEMA_VERSION`, `LogicalResourceEstimate`, `estimate_logical_resources`. The first model is explicitly caller-calibrated `rotated_surface_code`; it selects the smallest odd distance meeting the block-error target or returns `target_met=False` at the maximum. Physical-qubit overhead is calculated from caller-supplied coefficients. This is a scaling estimate, not decoder simulation, threshold validation or hardware guarantee.


## 2026-12-07 — Q6.7 implementation started

- Branch: `quenting/q6-7-syndrome-decoder-contracts`, based on the verified `main` checkpoint after Q6.6 documentation reconciliation.
- Added `StabilizerCheck`, `SyndromeCircuit`, `SyndromeRecord`, `SyndromeDecoder`, `PauliCorrection`, `DecoderResult`, `build_syndrome_circuit` and `decode_syndrome`; exported the public API.
- Builder creates one terminally measured ancilla per pairwise-commuting X/Z check; signed check outcomes are normalized into a stable record. Decoder selection remains caller-owned; proposals are validated but not applied.
- Added focused tests for bit-/phase-error syndromes, sign handling, serialization, invalid checks, measurement parsing and decoder validation.
- Explicit limitations: no Y check factors, noisy or mid-circuit measurement, repeated rounds, built-in decoder, correction execution or hardware/fault-tolerance claim.
- Status: implementation and focused test source committed; run the complete CI matrix and packaging checks before marking Q6.7 verified.


## 2026-12-07 — Q6.7 verified: syndrome circuits and decoder contracts

- PR #234 squash-merged as `ea2d5b39177a2788648cedacb734edaab73ff1e1`.
- PR CI #47799409182 passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Post-merge main CI #47799646703 also passed all ten jobs; tracker deployment #47799646603 succeeded.
- Focused tests validate bit-flip and phase-flip syndrome extraction, signed checks, deterministic record serialization, invalid/non-commuting checks, malformed measurement input, decoder return type, correction bounds and metadata.
- Public API: `StabilizerCheck`, `SyndromeCircuit`, `SyndromeRecord`, `SyndromeDecoder`, `PauliCorrection`, `DecoderResult`, `build_syndrome_circuit` and `decode_syndrome`.
- Limitations remain explicit: ideal terminal measurement only; X/Z check factors only; no noisy or mid-circuit measurement, repeated rounds, built-in decoder, correction application or hardware fault-tolerance claim.
- Next task: Q6.8 — integrated compiler/QEC release gate.


## 2026-12-07 — Q6.8 integrated compiler/QEC release gate started

- Branch: `quenting/q6-8-integrated-compiler-qec-release-gate`, based on the merged Q6.7 acceptance record.
- Added `tests/test_quenting_q6_8_release_gate.py`: deterministic end-to-end fixture covers compiler IR serialization/digests and pass provenance, target compilation and compatibility, statevector fidelity, explicit-duration scheduling, caller-supplied noise comparison, ideal syndrome extraction, caller-supplied decoder validation and logical-resource estimation.
- The fixture assembles canonical JSON evidence and checks repeatability; it uses synthetic inputs and explicit caller-supplied assumptions only.
- Added [Q6.8 integrated release-gate design](quenting-q6-8-integrated-release-gate.md), and updated roadmap, test plan and tracker.
- Acceptance remains pending full Python 3.9–3.13/MPS CI, wheel/sdist audit, PR merge, post-merge main CI and tracker deployment.
- Q6.8 is the final numbered Q6 checkpoint; no Q6.9 is planned. No hardware execution, decoder optimality, logical-error suppression or external qualification is claimed.


## 2026-12-07 — Q6.8 verified: integrated compiler/QEC release gate

- PR #236 squash-merged as `1dfe5b585931a19711cbf56cf0fdc5966f28c828`.
- PR CI #47803174628 passed all ten jobs across Python 3.9–3.13 and MPS optional extras, including unit tests and wheel/sdist packaging audits.
- Post-merge main CI #47803408705 passed all ten jobs; Quenting tracker deployment #47803408656 succeeded.
- Integrated test `tests/test_quenting_q6_8_release_gate.py` verifies compiler IR serialization and digest stability, explicit pass provenance, target compilation and compatibility, statevector semantic fidelity, explicit-duration scheduling, caller-supplied noise comparison, ideal syndrome extraction, caller decoder validation, logical-resource estimation and deterministic canonical evidence.
- Synthetic fixtures only. No physical QPU execution, production decoder performance, noisy/repeated-round QEC qualification, logical-error suppression, universal threshold or external qualification is claimed.
- Q6.8 is the final numbered Q6 checkpoint. Q6.1–Q6.8 are complete; no Q6.9 is planned. Next phase is Q7 — Physical design and EDA/PDK integration.


## 2026-12-07 — Q7.1 technology-neutral netlist started

- Branch: `quenting/q7-1-technology-neutral-netlist`, based on verified Q6 main.
- Added `NetlistPin`, `NetlistComponent`, `NetConnection`, `NetlistNet`, `NetlistPort`, `NetlistValidationReport` and `Netlist`; exported the public API.
- Structural validation covers duplicate component/net/port/pin references, unknown component/pin/net links, duplicate connections, pins assigned to multiple nets and underconnected nets. Unconnected pins are warnings.
- Versioned strict serialization, canonical JSON and SHA-256 digest are included; component/net/port/pin ordering is canonicalized.
- Added focused tests for valid connectivity, schema round-trip, deterministic serialization, invalid references, duplicate connections and malformed metadata.
- Added [Q7.1 design/API documentation](quenting-q7-1-netlist.md) and decomposed Q7 into Q7.1–Q7.8. Q7.8 is final; no Q7.9 is planned.
- Explicit limitation: technology-neutral logical connectivity only. No electrical sign-off, PDK, geometry, DRC/LVS, GDS/OASIS export or manufacturing readiness is claimed.
- Acceptance pending full CI and packaging matrix, PR merge, post-merge main CI and tracker deployment.


## 2026-12-07 — Q7.1 verified: technology-neutral netlist

- PR #238 squash-merged as `c77416b0b3cdb8ecb6bc70b64350c1ab7293a6d9`.
- PR CI #47804649462 passed all ten jobs; post-merge main CI #47804862841 passed all ten jobs across Python 3.9–3.13 and MPS optional extras, including wheel/sdist packaging audits.
- Quenting tracker deployment #47804862649 succeeded.
- Public API: `NetlistPin`, `NetlistComponent`, `NetConnection`, `NetlistNet`, `NetlistPort`, `NetlistValidationReport` and `Netlist`.
- Focused tests cover valid connectivity, schema round-trip, canonical digest stability, invalid references, duplicate connections and multiple-net assignments.
- Scope remains technology-neutral logical connectivity only; no electrical, PDK, geometric, DRC/LVS or fabrication sign-off.
- Next: Q7.2 — logical-to-physical placement integration.


## 2026-12-07 — Q7.2 logical-to-physical placement integration started

- Branch: `quenting/q7-2-netlist-placement-binding`, based on verified Q7.1 main.
- Added `NetlistLayoutBinding`, `NetlistPlacementIssue`, `NetlistPlacementReport` and `validate_netlist_placement`; exported the API.
- Requires every logical netlist component to have exactly one caller-declared binding to an existing qubit/coupler geometry object. Prevents multiple components from claiming the same geometry object.
- Carries forward logical netlist validation and existing parametric layout bounds/spacing violations; produces deterministic resolved geometry evidence.
- Added focused tests for valid bindings, missing/unknown components, unknown geometry, duplicate mappings, layout violations, invalid netlists and deterministic output.
- Added [Q7.2 placement binding documentation](quenting-q7-2-placement-binding.md); Q7.3 remains next after Q7.2 acceptance.
- Scope limitation: existing qubit/coupler geometry only. No placement inference, arbitrary shape engine, PDK layers, electrical rules, DRC/LVS or manufacturing readiness.
- Acceptance pending full CI/package matrix, PR merge, post-merge main CI and tracker deployment.


## 2026-12-07 — Q7.2 verified: logical-to-physical placement integration

- PR #240 squash-merged as `52f4164e77a18715a0240310f65510ca5c2102cd`.
- PR CI #47805965189 passed all ten jobs; post-merge main CI #47806190987 passed all ten jobs across Python 3.9–3.13 and MPS optional extras, including wheel/sdist packaging audits.
- Quenting tracker deployment #47806191102 succeeded.
- Public API: `NetlistLayoutBinding`, `NetlistPlacementIssue`, `NetlistPlacementReport` and `validate_netlist_placement`.
- Focused tests cover full binding coverage, unknown/missing components and geometry, duplicate mappings, propagated logical/layout violations and deterministic reports.
- No placement inference, arbitrary shape engine, PDK rules, DRC/LVS or manufacturing-readiness claim.
- Next: Q7.3 — versioned PDK import contract and technology-layer metadata.


## 2026-12-07 — Q7.3 PDK import contract started

- Branch: `quenting/q7-3-pdk-import-contract`, based on verified Q7.2 main.
- Added `TechnologyLayer`, `PDKManifest`, `PDKImportIssue`, `PDKImportReport`, `PDKImportResult`, `validate_pdk_manifest` and `import_pdk_manifest`; exported the API.
- Manifest records explicit PDK identity, revision, units, source provenance, foundry label, layer number/datatype/purpose and caller metadata.
- Strict schema parsing, canonical layer ordering, SHA-256 digest and duplicate name/numeric mapping checks are included.
- Added focused tests for valid/invalid manifests, round-trip, digest reproducibility, duplicate layer mappings, empty maps, invalid metadata and malformed documents.
- Added [Q7.3 PDK import documentation](quenting-q7-3-pdk-import.md).
- Explicit limitation: source provenance is caller-declared, not authenticated. No rule deck, DRC/LVS, geometry, electrical limits or foundry sign-off is implied.
- Acceptance pending full CI/package matrix, PR merge, post-merge main CI and tracker deployment.


## 2026-12-07 — Q7.3 verified: PDK import and technology-layer metadata

- PR #242 squash-merged as `082fc0c09f1ab9fdd213b05a182b2f6b1999df60`.
- PR CI #47807362503 passed all ten jobs; post-merge main CI #47807599151 passed all ten jobs across Python 3.9–3.13 and MPS optional extras, including wheel/sdist packaging audits.
- Quenting tracker deployment #47807599056 succeeded.
- Public API: `TechnologyLayer`, `PDKManifest`, `PDKImportIssue`, `PDKImportReport`, `PDKImportResult`, `validate_pdk_manifest` and `import_pdk_manifest`.
- Tests cover strict schema import, canonical digest, duplicate layer names/numeric pairs, empty maps, invalid units/metadata and malformed documents.
- Source provenance remains caller-declared and unauthenticated. No rule-deck execution, DRC/LVS or foundry sign-off is claimed.
- Next: Q7.4 — explicit design-rule metadata and provenance.


## 2026-12-07 — Q7.4 design-rule metadata started

- Branch: `quenting/q7-4-design-rule-metadata`, based on verified Q7.3 main.
- Added `DesignRule`, `DesignRuleDeck`, `DesignRuleIssue`, `DesignRuleValidationReport` and `validate_design_rule_deck`; exported the API.
- Rules carry explicit numeric value, unit, type, scope, layers, severity and source reference. Decks bind to the exact Q7.3 PDK manifest SHA-256 digest and identity/revision.
- Validation checks duplicate rule IDs, empty decks, PDK digest/identity mismatch and unknown layer references. Strict schema, canonical rule ordering and digest are included.
- Added focused tests for valid PDK binding, serialization, duplicate IDs, unknown layers, digest mismatch and invalid declarations.
- Added [Q7.4 design-rule metadata documentation](quenting-q7-4-design-rule-metadata.md).
- Explicit limitation: metadata only. No geometry evaluation, foundry deck authentication, DRC/LVS execution or sign-off.
- Acceptance pending full CI/package matrix, PR merge, post-merge main CI and tracker deployment.


## 2026-12-07 — Q7.4 verified: design-rule metadata and provenance

- PR #244 squash-merged as `edad9ee1bcb490207c90ff39ba481acc7a724091`.
- PR CI #47808848493 passed all ten jobs; post-merge main CI #47809092296 passed all ten jobs across Python 3.9–3.13 and MPS optional extras, including wheel/sdist packaging audits.
- Quenting tracker deployment #47809092174 succeeded.
- Public API: `DesignRule`, `DesignRuleDeck`, `DesignRuleIssue`, `DesignRuleValidationReport` and `validate_design_rule_deck`.
- Tests cover explicit units/scopes/severity/source references, exact PDK manifest binding, duplicate IDs, unknown layers, digest mismatch, strict schema and deterministic digest.
- Metadata only: no geometry evaluation, DRC/LVS execution or foundry sign-off.
- Next: Q7.5 — provider-neutral DRC/LVS adapter contracts and reproducible reports.


## Q7.5 — DRC/LVS adapter contracts (verified)

- Implementation branch: `quenting/q7-5-drc-lvs-adapter-contracts`.
- Adds `EDAAdapterCapabilities`, `EDAAdapter`, `EDARunRequest`, `EDARunResult`, `EDAArtifact`, `EDARunner` and structured `EDARunReport`.
- DRC requests require a rule deck bound to the exact supplied PDK manifest; LVS requests require explicit layout and netlist digests.
- Only the explicitly supplied adapter is invoked. Operation, adapter/tool identity and version, and request digest must match.
- Provider results require report/log artifact references and SHA-256 declarations. Violations are accepted execution outcomes but never passes; exceptions and mismatches fail closed.
- PR #247 merged as `9f9bbefe7157d4718968e6416fd881d407e11c5e`.
- PR CI run [#47812315724](https://github.com/purple-idiot/purpleidiot/actions/runs/47812315724) passed all ten jobs; post-merge main CI run [#47812531553](https://github.com/purple-idiot/purpleidiot/actions/runs/47812531553) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Tracker deployment run [#47812531583](https://github.com/purple-idiot/purpleidiot/actions/runs/47812531583) succeeded.
- Scope remains provider-reported software evidence; no engine, artifact-byte authentication, independent tool execution verification or foundry sign-off.


## Q7.7 — Multiphysics and packaging adapter contracts (in progress)

- Branch: `quenting/q7-7-multiphysics-packaging-adapters`.
- Added provider-neutral request/capability/adapter/result/report contracts for electromagnetic, optical, thermal and packaging analysis.
- Requests bind exact geometry and PDK digests, design revision, finite JSON-compatible inputs and provenance; packaging additionally requires an explicit package profile.
- Runner invokes only the explicitly supplied adapter and validates supported analysis kind, required input names, request digest, adapter/tool identity and completed status.
- Completed results require report/package-report and reproducibility log artifact references; artifact bytes are not independently fetched or authenticated.
- No domain solver, unit inference, material library, coupled solver, package stackup generator or physical/package qualification is included.
- Focused tests: `tests/test_quenting_q7_7_multiphysics.py`; PR CI acceptance pending.


## Q7.6 — Post-merge verification closure

- PR #248 merged as `71ea975979513658d2a28c3437af92b4bf9f0b19`.
- PR CI #47818409897 passed all ten jobs across Python 3.9–3.13, MPS optional extras and wheel/sdist packaging audits.
- Post-merge main CI #47819608073 completed successfully; all ten jobs passed.
- Tracker deployment #47819607998 completed successfully.
- Q7.6 is verified; Q7.7 is the active checkpoint.


## Q7.8 — Integrated physical-design/manufacturability release gate (verified)

- PR #250 squash-merged as `933dc11d938c5fe926bc3676470a6229f4610f5d`; latest-head PR CI #47823594283, post-merge main CI #47824590255 (10/10) and tracker deployment #47824590251 succeeded.
- Added `PhysicalDesignReleaseRequest`, `PhysicalDesignEvidence`, `PhysicalDesignReleaseGate`, and deterministic `PhysicalDesignEvidenceBundle`.
- Gate consolidates mandatory Q7 core evidence categories: netlist, placement, PDK, design-rule deck, geometry, DRC, LVS, layout export, packaging, regression, package audit, independent review and foundry sign-off.
- Enforces exact design ID/revision and PDK ID/revision/digest identity, unique evidence IDs, required evidence coverage, failed/missing evidence handling, SHA-256 references and finite JSON provenance.
- EM/optical/thermal evidence can be required explicitly; no domain is silently assumed.
- Source/reviewer/foundry identity and artifact hashes are caller-declared; no artifact-byte verification, real PDK fixture, DRC/LVS execution or manufacturing authorization is provided.
- Focused tests: `tests/test_quenting_q7_8_physical_design_release.py`; Q7 is complete and Q7.8 is the final numbered Q7 checkpoint. No physical qualification or fabrication authorization is implied.


## Q7.7 — Multiphysics and packaging adapter contracts (verified)

- PR #249 squash-merged to `main` as `753b7e7b8c1b1808f7d805821e5a0a5fe32a79be`.
- PR CI #47820344678 passed all ten jobs; post-merge main CI #47822657556 passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Tracker deployment #47822657856 succeeded.
- Provider-neutral EM/optical/thermal/packaging contracts, explicit request identity/provenance, required input validation and adapter result identity checks are integrated.
- No solver, physical validation or package qualification is included.


## 2026-12-07 — Q8.1 Instrument Adapter SDK started

- Branch: `quenting/q8-1-instrument-adapter-sdk-mainline`, based on verified Q7.8 merge `933dc11d938c5fe926bc3676470a6229f4610f5d`.
- Repository audit confirmed the existing synchronous Q3.11 QPU adapter contract (`hardware.py`) and basic lab experiment boundary (`lab.py`). Q8.1 is additive and provides a separate asynchronous instrument lifecycle; it does not replace or break the existing QPU API.
- Added `src/idiot/quenting/instrument.py` with versioned instrument capabilities, identity, explicit operator/authorization/safety declarations, finite JSON request and provenance validation, typed measurement/result records, async adapter protocol, fail-closed runner, bounded execution timeout and cancellation request.
- Added `DeterministicInstrumentSimulator` as a software-only reference adapter. It is not a vendor integration and does not contact physical equipment.
- Added focused tests in `tests/test_quenting_q8_1_instrument_sdk.py` for capability/request/result validation, lifecycle, identity mismatch, safety checks, operation/timeout limits, cancellation and simulator labeling.
- Exported the Q8.1 API from `idiot.quenting`; added the module to the wheel/sdist package-content audit.
- Added `docs/quenting-q8-1-instrument-adapter-sdk.md`, Q8.1 acceptance criteria to the test plan, the Q8.1 API section to Quenting docs, and the five-milestone Q8 breakdown to the roadmap.
- PR #252 was squash-merged as `6869cb61096a36dc874dd36e518ad47ed87feef5`. Corrected-head PR CI #47827447734 passed all ten jobs; post-merge main CI #47827729949 passed all ten jobs; tracker deployment #47827730457 succeeded. Python 3.11 ran 1,331 full-suite tests (23 skipped), including all 22 Q8.1 tests; wheel/sdist audits, clean installs and optional-extra package checks passed.
- Explicit trust boundary: operator/authorization IDs and safety-check acknowledgements are caller declarations; no identity authentication, physical interlock verification, vendor SDK, credentials, transport or real instrument execution is claimed.
- Next action: inspect the branch diff and CI results, fix any failures, then complete roadmap/progress/tracker evidence at the Q8.1 verification checkpoint.


## Q8.1 — Instrument Adapter SDK (verified)

- PR #252 squash-merged to `main` as `6869cb61096a36dc874dd36e518ad47ed87feef5`.
- Corrected-head PR CI #47827447734 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI #47827729949 passed all ten jobs.
- Tracker publication PR #253 merged; final hosted tracker deployment #47828510467 completed successfully. PR #253 CI #47828151636 and post-publication main CI #47828510360 both passed all ten jobs.
- Python 3.11 full repository suite: 1,331 tests, 23 skipped; all 22 focused Q8.1 tests passed.
- Wheel/sdist package audits, clean installs, public import smoke test and optional-extra package checks passed.
- Public async instrument lifecycle, typed capabilities/identity/request/measurement/result contracts, explicit operator/authorization/safety declarations, finite JSON provenance, timeout/cancellation handling and deterministic software-only simulator are integrated.
- Quenting remains independent of TACTO. No vendor adapter, physical instrument execution, operator authentication or physical interlock verification is claimed.
- Q8.1 is complete. Next milestone: Q8.2 — Experiment Scheduler (planned; not started).


## 2026-12-07 — Q8.2 Experiment Scheduler started

- Branch: `quenting/q8-2-experiment-scheduler`, based on current `main` after verified Q8.1 and tracker publication.
- Repository audit found `src/idiot/quenting/scheduler.py` is the existing dependency-aware circuit-operation scheduler. It is preserved unchanged; Q8.2 is implemented separately in `experiment_scheduler.py`.
- Added `SQLiteExperimentStore` with WAL mode, synchronous FULL commits, typed request/result serialization, priority/FIFO sequence, state transitions and durable result capture.
- Added `ExperimentScheduler` with one serialized worker for one explicitly selected, already-connected Q8.1 `InstrumentAdapterRunner`. Lower integer priorities run first; ties preserve submission order.
- Added queued/running/completed/failed/cancelled states, cancellation before and during execution, queued-job recovery after restart, and safe failure of interrupted running jobs without automatic replay.
- Persisted request data includes operator, authorization ID, safety-check declarations and provenance; the scheduler forwards the original Q8.1 request to the runner and never connects or discovers a device.
- Provider exception text is not persisted; only exception type and a generic diagnostic are stored.
- Added public API exports, package wheel/sdist audit entry, focused tests and `docs/quenting-q8-2-experiment-scheduler.md`.
- Updated the five-milestone Q8 roadmap and acceptance test plan. Q8.1–Q8.4 are verified; Q8.5 is the final remaining milestone; no additional Q8 milestone is introduced.
- Initial PR CI run #47829492248 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs. Python 3.11 ran 1,344 repository tests (23 skipped), including all 16 Q8.2 scheduler tests; wheel/sdist and clean-install audits passed. Final latest-head PR CI #47830157305 passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Merge, post-merge main CI and hosted tracker deployment remain pending.


## Q8.2 — Experiment Scheduler (verified)

- PR #254 squash-merged to `main` as `304df12767b2058784ad10c2f92a80a04dccdb67`.
- Final latest-head PR CI #47830502359 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Python 3.11 full repository suite: 1,347 tests, 23 skipped; all 16 focused Q8.2 scheduler tests passed.
- Post-merge main CI #47830766914 passed all ten jobs.
- Hosted tracker deployment #47830767063 succeeded.
- SQLite WAL/FULL durable queue/result store, deterministic priority/FIFO ordering, serialized execution, explicit Q8.1 runner boundary, queued/active cancellation, queued recovery and no-replay interrupted-job policy are merged.
- Authorization/operator/safety metadata and provenance persist and pass unchanged to the Q8.1 runner. Provider error text is not persisted.
- Quenting remains independent of TACTO. The scheduler is single-process/single-instrument and does not claim distributed queue semantics or exactly-once physical execution.
- Q8.2 is complete. Q8.3 begins as a provider-neutral multi-provider registry; vendor-specific packages will be added independently when official API documentation and authorized sandbox access are available.


## Q8.3 — Multi-provider QPU Adapter Registry (verified)

- PR #255 squash-merged to `main` as `9326aa7b0e95c4ff75a70d27d1e94dad34524f7e`.
- Latest-head PR CI #47833561340 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI #47841270914 passed all ten jobs; tracker deployment #47841271014 succeeded.
- Added provider-neutral provider/device metadata, explicit multi-provider registration and exact provider/device runner creation. The runner remains disconnected and uses the Q8.1 lifecycle; scheduling remains in Q8.2.
- No default provider/device, implicit discovery, automatic fallback or connection. IBM Quantum, Quantinuum, IonQ, AWS Braket, Azure Quantum, IQM, Rigetti, QuEra and OQC are optional adapter targets only; no vendor SDK or physical QPU execution is bundled or claimed.
- Vendor-specific sandbox evidence remains a separate adapter-level responsibility. Q8.3 is complete.

## 2026-12-07 — Q8.4 Hardware-in-the-Loop Testing verified

- Branch: `quenting/q8-4-hardware-in-loop-testing`, based on verified Q8.3 merge `9326aa7b0e95c4ff75a70d27d1e94dad34524f7e`.
- Added a provider-neutral HIL test suite over one explicitly selected, already-connected Q8.1 `InstrumentAdapterRunner`; it does not discover, connect, schedule, retry or fall back.
- Added simulator, provider-sandbox and live-hardware execution modes with distinct adapter-reported provenance. Sandbox execution requires explicit opt-in; live hardware additionally requires an exact acknowledgement. These are host-side guardrails, not authentication or physical interlocks.
- Added typed measurement expectations with exact names/units and optional inclusive bounds, per-case pass/fail evidence, suite counts, sanitized provider failure diagnostics and continued execution after individual case failures.
- Added focused tests in `tests/test_quenting_q8_4_hardware_in_loop.py`, public API exports, wheel/sdist package audit coverage and [Q8.4 design documentation](quenting-q8-4-hardware-in-loop.md).
- PR #256 squash-merged as `2867005eecfc66c660fb9ada88c6eecb8db2b419`. Latest-head PR CI #47845949520 passed all ten jobs; post-merge main CI #47850705523 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs; tracker deployment #47850705343 succeeded on attempt 2 after a transient Pages artifact lookup failure. Q8.4 is verified. No physical hardware, vendor sandbox or independently authenticated live-device execution is claimed.


## 2026-12-07 — Q8.5 Security, Credentials and Audit verified

- Branch: `quenting/q8-5-security-credentials-audit`, based on the verified Q8.4 documentation checkpoint.
- Added host-managed opaque credential references, exact principal/provider/resource/operation/scope/authorization matching, expiry checks and a fail-closed broker. The resolver is host-supplied; Quenting does not include or select a vendor secret manager.
- Credential resolution occurs only after an allowed decision is durably audited. Audit write or resolver failures fail closed; resolved values are not cached or persisted by the broker. Lease string/repr output is redacted and leases can be closed.
- Added recursive sensitive-field and inline-token redaction, plus a SQLite WAL/FULL append-only event log with UPDATE/DELETE triggers and a SHA-256 hash chain.
- Added focused Q8.5 tests and public API exports, package wheel/sdist audit coverage, and [Q8.5 design documentation](quenting-q8-5-security-credentials-audit.md).
- Security limitations are explicit: Python strings cannot be guaranteed zeroized; local SQLite triggers/hash chains do not defeat a database owner or replace independent external digest anchoring, IAM, HSM, SSO or host identity proof.
- PR #257 squash-merged as `bd3852213c1a70ac45ae223c776d9e4bb9254627`; latest-head PR CI #47854158253 passed all ten jobs; post-merge main CI #47857717345 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs; tracker deployment #47857717382 succeeded. Q8.5 is verified and Q8 is complete; no Q8.6 is planned.


## 2026-12-07 — Q9.1 Characterization experiment templates started

- Branch: `quenting/q9-1-characterization-experiment-templates`, based on verified Q8.5 merge `bd3852213c1a70ac45ae223c776d9e4bb9254627`.
- Architecture audit confirmed existing `lab.py` experiment plan/spec/measurement contracts, Q8 instrument adapter and scheduler, and existing T1/T2 exponential characterization plus calibration records. Q9.1 is additive and reuses these contracts.
- Added a provider-neutral template catalog for T1 relaxation, T2 Ramsey, gate-sequence fidelity, readout assignment and calibration-parameter drift.
- Templates validate required caller context, finite JSON-compatible values, sweep ordering/types, both readout basis states and bounded sweep size; generated plans use existing `ExperimentPlan` / `ExperimentSpec` records.
- No hardware/provider selection, instrument connection, scheduling, execution, fit engine or calibration mutation is performed by the template layer.
- Added focused Q9.1 tests, public API exports, wheel/sdist package audit coverage and Q9.1 design documentation. PR CI and acceptance verification are pending.


## 2026-12-07 — Q9.1 merged; Q9.2 statistical analysis started

- Q9.1 PR #258 squash-merged as `142e8f6b9808e138545586fb25b9c081cbadfa11`. Latest-head PR CI #47859422472 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs. Post-merge main CI #47861886611 was queued/running at this checkpoint; post-merge completion and tracker deployment remain to be verified.
- Q9.1 provides five provider-neutral templates and compiles them into the existing lab plan/spec contracts. No hardware execution or vendor selection is introduced.
- Q9.2 branch: `quenting/q9-2-statistical-analysis-engine`, based on Q9.1 merge `142e8f6b9808e138545586fb25b9c081cbadfa11`.
- Q9.2 implementation adds weighted linear least squares, optional known standard deviations, residual/chi-square diagnostics, standard errors, Student-t confidence intervals and uncertainty-aware log-linear exponential decay fitting.
- Existing `CharacterizationAnalyzer` and `DecaySample` APIs remain unchanged. New statistical APIs are additive and use only the Python standard library.
- Added AICc model comparison between constant and linear trends with a minimum sample-size guard; the candidate set is explicit and does not imply automatic multi-exponential physical model selection.
- Focused Q9.2 tests cover Student-t quantiles, weighted/unweighted fits, known uncertainty propagation, confidence intervals, residual diagnostics and AICc selection. Public exports, wheel/sdist package audit coverage and design documentation are added. PR and CI acceptance pending.


## 2026-12-07 — Q9.2 merged; Q9.3 calibration lifecycle started

- Q9.2 PR #259 squash-merged to `main` as `d85dd12afa5d9fe6771e13c6b098c46f9ed09e12`; its latest-head CI #47862715752 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Q9.3 branch: `quenting/q9-3-calibration-lifecycle`, based on Q9.2 merge `d85dd12afa5d9fe6771e13c6b098c46f9ed09e12`.
- Added append-only calibration revision snapshots with canonical SHA-256 identifiers and parent ancestry; approvals/rejections are append-only, and activation requires the latest decision to be approved.
- Rollback creates a new revision referencing an approved historical revision; it never rewrites history and requires its own approval before activation.
- Added unit-safe revision comparisons and explicit caller-threshold percentage drift alerts. No unit conversion, inferred thresholds, hardware calibration, operator authentication or device-twin mutation is claimed.
- Added public exports, focused Q9.3 tests, package audit coverage, design documentation and test-plan coverage. PR and CI acceptance are pending.


## 2026-12-07 — Q9.3 calibration lifecycle verified; Q9.4 started

- Q9.3 PR #260 squash-merged as `a8e41e54d361dc64048548f32246b5e47bbd8a6a`.
- Latest-head PR CI #47863689644 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI #47863966905 passed all ten jobs; tracker deployment #47863966866 succeeded.
- Q9.3 provides deeply immutable, content-addressed calibration snapshots, append-only approvals/rejections, approval-gated activation, rollback-as-new-revision, unit-safe comparisons and explicit percentage drift alerts. No hardware calibration, operator authentication or device-twin mutation is claimed.
- Q9.4 branch: `quenting/q9-4-benchmarking-reproducibility`, based on verified Q9.3 merge `a8e41e54d361dc64048548f32246b5e47bbd8a6a`.
- Q9.4 adds fixed characterization protocols, raw measurement digests, explicit evidence classification, required Python/Quenting/platform/adapter/device metadata, calibration revision references, fair paired-run comparisons and a portable SHA-256 manifest.
- Comparison requires matching protocol digest, evidence classification and exact units; unspecified evidence is not comparable. Relative change is null for a zero baseline.
- Added public exports, focused tests, package wheel/sdist audit coverage, design documentation, roadmap and test-plan updates. PR and CI acceptance are pending.


## 2026-12-07 — Q9.4 benchmarking verified; Q9.5 final checkpoint started

- Q9.4 PR #261 squash-merged as `eab4fe5c0076559a300d52a740ca154193ea4e6a`.
- Latest-head PR CI #47864660595 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI #47864948123 passed all ten jobs; tracker deployment #47864948251 succeeded.
- Q9.4 adds content-addressed characterization protocols, raw-measurement digests, evidence classification, required environment/tool/device metadata, calibration revision references, fair paired-run comparisons and tamper-evident manifests.
- Q9.5 branch: `quenting/q9-5-digital-twin-correlation-release-gate`, based on verified Q9.4 merge `eab4fe5c0076559a300d52a740ca154193ea4e6a`.
- Q9.5 composes device digital twins, platform-model outputs, reference manifests, uncertainty-preserving comparison metrics, Q9.4 benchmark manifests and Q9.3 calibration references.
- Release gate requires complete exact-unit mappings, explicitly passing tolerances, measured evidence classification, and matching benchmark evidence class/device/calibration identity. Synthetic/published-reference/unspecified evidence remains archived but cannot pass the measured-evidence gate.
- Added evidence-bundle integrity checks, public exports, focused tests, package audit coverage, docs, test-plan, roadmap, progress and tracker updates. PR and CI acceptance pending.
- Q9.5 is the final numbered Q9 checkpoint; no Q9.6 is planned.


## 2026-12-07 — Q9 complete and verified

- Q9.5 PR #262 squash-merged as `4f4ccd53a2e3f830107c1e4feb20b14ebdaf3836`.
- Latest-head PR CI #47865551457 passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs.
- Post-merge main CI #47865821281 passed all ten jobs; Quenting tracker deployment #47865821198 succeeded.
- Q9.5 release gate correlates exact device/model/reference identities, preserves uncertainty semantics and error metrics, requires measured evidence and explicit passing tolerances, checks matching Q9.4 benchmark device/classification and Q9.3 calibration revision, and archives a canonical integrity-checked evidence bundle.
- **Q9.1–Q9.5 are all verified. Q9 is complete.** The roadmap remains exactly five milestones; Q9.5 is final and no Q9.6 exists.


## 2026-12-07 — Q9 verified; Q10.1 manufacturing genealogy started

- Q9.5 PR #262 squash-merged as `4f4ccd53a2e3f830107c1e4feb20b14ebdaf3836`; latest-head CI #47865551457 and post-merge main CI #47865821281 passed all ten jobs; tracker deployment #47865821198 succeeded. Q9.1–Q9.5 are verified and Q9 is complete.
- Q10 roadmap decomposed into five bounded milestones, with Q10.5 the final checkpoint and no Q10.6 planned.
- Q10.1 branch: `quenting/q10-1-lot-genealogy-traceability`, based on verified Q9 completion commit `edfb9f9ef15298951f9c3232b98b0c5929874082`.
- Added append-only manufacturing entity and event records for lots, wafers, dies, packages, assemblies and materials; parent-first lineage; event input/output checks; source references and explicit evidence classes; ancestor/descendant/event queries; canonical digest-verified export and restore.
- Scope is a provider-neutral traceability ledger, not a MES, equipment controller or production certification system. Focused tests, public exports, package audit coverage, Q10 roadmap, test plan, progress and tracker updates are included. PR and CI acceptance pending.


## 2026-12-07 — Q10.1 verified; Q10.2 process traveler implementation started

- Q10.1 PR #266 squash-merged to `main` as `c0d14865bd1101d7a7b5dee83f4ffb2c44baed58`.
- Post-merge main CI [#47870623367](https://github.com/purple-idiot/purpleidiot/actions/runs/47870623367) completed successfully: all ten jobs passed, with zero failures.
- Quenting tracker deployment [#47870623551](https://github.com/purple-idiot/purpleidiot/actions/runs/47870623551) succeeded.
- **Q10.1 is verified.** The five-milestone Q10 roadmap is unchanged; Q10.5 is final and no Q10.6 is planned.
- Q10.2 branch: `quenting/q10-2-process-traveler-evidence`, based on verified Q10.1 merge `c0d14865bd1101d7a7b5dee83f4ffb2c44baed58`.
- Q10.2 introduces versioned process-route revisions, ordered step definitions, append-only operator evidence, immutable step execution records tied to exact route revisions, evidence-type and approval gates, deviation references, rework links and canonical SHA-256 export/restore.
- Scope is an evidence ledger and process-traveler data contract, not a scheduler, equipment controller, identity provider, MES or production authorization system. Focused tests, public API exports, wheel/sdist audit coverage, design documentation, test plan, roadmap, progress and tracker updates are in progress. PR/CI acceptance pending.


## 2026-12-07 — Q10.2 verified; Q10.3 defect and failure-analysis implementation started

- Q10.2 PR #267 squash-merged to `main` as `ff4c100defa33185c096ea48647313eb46ccca6b`.
- Latest-head PR CI #47871597860 passed all ten jobs. Post-merge main CI #47873189761 passed all ten jobs; tracker deployment #47873189794 succeeded.
- **Q10.2 is verified.** Q10 remains exactly five milestones; Q10.5 is final and no Q10.6 is planned.
- Q10.3 branch: `quenting/q10-3-defect-failure-analysis`, based on verified Q10.2 merge `ff4c100defa33185c096ea48647313eb46ccca6b`.
- Added controlled defect categories with parent hierarchy, nonconformance records linked to category IDs, typed failure-analysis observations, containment records, and references to external corrective/preventive actions.
- Added append-only IDs, referential checks, explicit evidence classification, timezone-aware timestamps, finite JSON metadata, deterministic export/restore and SHA-256 integrity validation.
- Scope is a provider-neutral quality evidence ledger, not an automated QMS/CAPA workflow, root-cause inference engine, disposition authority, MES integration or production authorization. Focused tests, public exports, package audit coverage, design documentation and test-plan updates are in progress; PR/CI acceptance pending.


## 2026-12-07 — Q10.3 verified; Q10.4 statistical process and yield control started

- Q10.3 PR #268 squash-merged to `main` as `e4c43f3d18708629d09643af090e1fca2ed74de2`.
- Latest-head PR CI #47874228455 passed all ten jobs; post-merge main CI #47876738076 passed all ten jobs; tracker deployment #47876737887 succeeded.
- **Q10.3 is verified.** Controlled defect taxonomy, append-only nonconformance and failure-analysis evidence, containment and corrective/preventive action references, and integrity-checked export/restore are complete.
- Q10 remains exactly five milestones; Q10.5 is final and no Q10.6 is planned.
- Q10.4 branch: `quenting/q10-4-statistical-process-yield-control`, based on verified Q10.3 merge `e4c43f3d18708629d09643af090e1fca2ed74de2`.
- Q10.4 will add source-linked process measurements, explicit control-chart rules, capability summaries, yield trends and confidence intervals. Preserve raw observations, units, provenance, evidence classification and statistical assumptions; do not infer missing inputs, automatically adjust processes or authorize production release.


## 2026-12-07 — Q10.4 verified; Q10.5 reliability and qualification started

- Q10.4 PR #269 squash-merged to `main` as `962d128746bc101ab8da4d935dad7bacbf9221f2`.
- Latest-head PR CI [#47877901850](https://github.com/purple-idiot/purpleidiot/actions/runs/47877901850) passed all ten jobs.
- Post-merge main CI [#47878425371](https://github.com/purple-idiot/purpleidiot/actions/runs/47878425371) passed all ten jobs; tracker deployment [#47878425389](https://github.com/purple-idiot/purpleidiot/actions/runs/47878425389) succeeded.
- **Q10.4 is verified.** Statistical process analytics retain source-linked measurements, explicit control-chart rules, capability assumptions, first-pass yield and Wilson confidence intervals. No automatic process adjustment or production-release authority.
- Q10 remains exactly five milestones; Q10.5 is the final checkpoint and no Q10.6 is planned.
- Q10.5 reliability, qualification evidence and integration adapters is now active, based on verified Q10.4 merge `962d128746bc101ab8da4d935dad7bacbf9221f2`.
- Planned scope: provider-neutral reliability/qualification evidence, test plans and checklists, explicit acceptance gates, and optional isolated MES/foundry adapter contracts. External dependencies remain explicit and fail closed; no certification or production authorization is implied.


## 2026-12-07 — Q10.5 reliability and qualification implementation

- Started `quenting/q10-5-reliability-qualification-adapters` from the verified Q10.4 main-line update.
- Added `manufacturing_reliability_qualification.py`: append-only, sequential reliability plan revisions; product-bound sample rosters; explicit stress/acceptance inputs; sample exposure records including right-censored non-failures; descriptive exposure/failure-rate/MTBF summaries; and failure-mode counts.
- Added qualification plans, controlled requirements, source-linked evidence records, product/revision matching, explicit independent-review requirements and a fail-closed evidence-completeness report.
- Added canonical JSON export/restore with SHA-256 integrity and reference validation.
- Added provider-neutral adapter capability/request/result contracts for MES/foundry/QMS systems. Contract validation checks operation/schema/identity only and performs no discovery, credentials, network I/O or dispatch.
- Added focused Q10.5 tests, public exports, wheel/sdist package audit coverage, test-plan acceptance criteria and [Q10.5 design documentation](quenting-q10-5-reliability-qualification.md). CI acceptance pending.
- Explicit limitations: no test execution, accelerated-life model or lifetime extrapolation, standard interpretation, evidence authentication, concrete external integration, certification, foundry sign-off or production authorization.


## 2026-12-07 — Q10.5 verified; Q10 complete

- Q10.5 PR #270 squash-merged to `main` as `2aa5e847740b73b7c08664137011ad5e17af7d47`.
- Latest-head PR CI [#47879780094](https://github.com/purple-idiot/purpleidiot/actions/runs/47879780094) passed all ten jobs; post-merge main CI [#47880052525](https://github.com/purple-idiot/purpleidiot/actions/runs/47880052525) also passed all ten jobs, including Python 3.9–3.13 build/test and all five MPS optional-extra jobs.
- **Q10.5 is verified. Q10.1–Q10.5 are all verified; Q10 is complete.** The five-milestone boundary is unchanged; no Q10.6 is planned.
- Reliability evidence includes plan-bound sample exposures and censored non-failures; reports are descriptive and do not fit acceleration/lifetime models. Qualification gates enforce required passing evidence, exact product revision and declared independent review, but do not certify products or authorize production.
- MES/foundry adapter contracts validate explicit capabilities, authorization references, idempotency and request/result identity locally. No external I/O or concrete vendor integration is included.


## Q11 — Unified Quenting Studio

Q11 is bounded to exactly Q11.1–Q11.5. Q11.1–Q11.5 are verified and Q11 is complete. Q11 contains exactly five milestones; no Q11.6 is planned. Q12 is the next planned phase.


## Q11.2 — Unified engineering workspaces (verified)

- PR #272 squash-merged to `main` as `2dee0ddf84713adb793824b84cc0387b53e59494`.
- Latest-head PR CI [#47884102867](https://github.com/purple-idiot/purpleidiot/actions/runs/47884102867) passed all ten jobs; post-merge main CI [#47884362027](https://github.com/purple-idiot/purpleidiot/actions/runs/47884362027) passed all ten jobs. Both include Python 3.9–3.13 build/test and all five MPS optional-extra jobs.
- Adds the project-aware `/quenting/studio` dashboard, eight-domain workspace directory, project lifecycle controls, revision inspection and project-context handoff to the existing circuit/layout workbench.
- Circuit/simulation and chip layout are interactive Studio surfaces. Algorithms, physics/device models, pulse, lab, characterization and manufacturing/quality remain explicitly classified as Python API-only.
- Simulation and layout require explicit supported-platform selection; no architecture or project is auto-selected. Existing Creative, TACTO and `/quenting` workbench routes remain available.
- Q11.2 is verified. Q11.3 Results and Evidence follows as the next milestone in the historical Q11 sequence.


### Q11.1 — Project registry and lifecycle (verified)

- PR #271 squash-merged to `main` as `94269bc481f80f0cf9fe04797e2afba3406dd316`.
- Latest-head PR CI [#47882439012](https://github.com/purple-idiot/purpleidiot/actions/runs/47882439012) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Post-merge main CI [#47882689507](https://github.com/purple-idiot/purpleidiot/actions/runs/47882689507) passed all ten jobs.
- Local project registry supports create/list/read/update, explicit activation, archive/restore and sequential metadata snapshots with atomic JSON writes. Platform remains optional and no project is auto-activated. No hardware/provider integration or domain-artifact relocation is implied.

### Q11.2 — Unified engineering workspaces (verified)

- Implementation branch: `quenting/q11-2-unified-studio-workspaces`.
- Adds `/quenting/studio`, a project-aware landing page, lifecycle controls, revision inspection and an eight-domain workspace directory.
- Circuit simulation and generic layout planning are interactive Studio surfaces; algorithm, physics, pulse, lab, characterization and manufacturing are explicitly labeled Python API-only until dedicated UI integrations exist.
- Workbench navigation carries project context. Simulation and layout requests now require an explicit supported platform; no architecture is preselected.
- Acceptance is pending latest-head CI, merge and post-merge validation.


## 2026-12-08 — Q11.4 verified; Q11.5 adapter management started (historical checkpoint)

- Q11.4 PR #277 squash-merged to `main` as `1b88610b6ae2d9846e0eff7db0688187a839cd62`. Latest-head PR CI [#47957885494](https://github.com/purple-idiot/purpleidiot/actions/runs/47957885494) passed all ten jobs; post-merge main CI [#47958193696](https://github.com/purple-idiot/purpleidiot/actions/runs/47958193696) passed all ten jobs; tracker deployment [#47958193723](https://github.com/purple-idiot/purpleidiot/actions/runs/47958193723) succeeded. **Q11.4 is verified.**
- Q11 remains bounded to exactly Q11.1–Q11.5. Q11.5 is the final checkpoint; no Q11.6 is planned.
- Q11.5 branch: `quenting/q11-5-adapter-management-release-gate`, based on the verified Q11.4 merge.
- Added atomic local adapter metadata registry with strict schema/field validation, explicit configured-only selection, operator-declared offline/configured/blocked/disabled states, allowlisted operation permissions and opaque credential references. Added Studio APIs, accessible Adapter Management UI and a local fail-closed completeness gate.
- The gate reports `ready_for_operator_review` only after explicit selection and permissions are present; it is not a connectivity, authorization or production-readiness claim. No plugin import, credential resolution, network access or external dispatch is implemented.
- Added focused Q11.5 store/API tests and UI accessibility/package-asset checks; updated roadmap, test plan and tracker. PR and CI acceptance pending.


## 2026-12-08 — Q11 complete; Q12 is next

- **Q11.5 is verified and Q11 is complete.** PR #278 squash-merged to `main` as `2252b5b2120138f5cd7d22eab3500a5fbddbd715`. Latest-head PR CI [#47958818283](https://github.com/purple-idiot/purpleidiot/actions/runs/47958818283) passed all ten jobs; post-merge main CI [#47959843850](https://github.com/purple-idiot/purpleidiot/actions/runs/47959843850) passed all ten jobs; tracker deployment [#47959843794](https://github.com/purple-idiot/purpleidiot/actions/runs/47959843794) succeeded.
- Q11.1–Q11.5 are all verified. Q11 contains exactly five milestones; no Q11.6 exists.
- Q11.5 adds persistent adapter metadata inventory, explicit configured-only selection, operator-declared adapter state, allowlisted operation permissions, opaque credential references, accessible management UI and a fail-closed local completeness gate. It does not load plugins, resolve credentials, connect to providers or dispatch external operations.
- The local release gate indicates metadata completeness for operator review only; it is not provider connectivity, an authorization engine, hardware qualification, certification or production approval.
- **Next phase: Q12 — Integrated reference workflow and qualification.** Q12 remains planned and has not started.


## 2026-12-08 — Q12 roadmap approved; Q12.1 ready to start

- Q12 is decomposed into exactly six bounded milestones: Q12.1 reference platform/design baseline; Q12.2 design-to-compile integration; Q12.3 layout and physical-verification handoff; Q12.4 characterization and analysis; Q12.5 immutable end-to-end evidence/reproducibility; Q12.6 independent review and qualification gate.
- Q12.6 is the final checkpoint; no Q12.7 is planned.
- No vendor, foundry, PDK, instrument or reference chip is silently selected. Q12.1 must make the reference case an explicit operator decision and document unavailable dependencies.
- Physical DRC/LVS, lab execution, foundry sign-off and production qualification are not inferred from software tests or synthetic fixtures. Missing external dependencies remain visibly blocked.
- **Next task: Q12.1 — Reference Platform and Design Baseline.** Implementation has not started; the next chat should begin by auditing existing platform/design contracts and proposing an explicit, user-reviewable reference-case selection without hardcoding a provider.


## 2026-12-08 — Q12.1 reference baseline implementation started

- Approved reference case: provider-neutral two-qubit superconducting (transmon-family) software reference design. The selection is scoped to this reference case and does not set a Quenting-wide default.
- Implementation branch: `quenting/q12-1-reference-design-baseline`, based on the current Q12 roadmap/tracker checkpoint.
- Added `ReferenceDesignBaseline`, `ReferenceDesignValidationReport` and `validate_reference_design_baseline`. The contract binds explicit platform parameters and numeric units to a logical netlist, technology-neutral parametric layout, toolchain identity, layout-bound design constraints, explicit workflow-stage availability and external dependency states.
- Vendor, foundry, PDK, instrument and DRC/LVS engine are each recorded as unselected. Synthetic values are required for Q12.1; no measured-device claims are made.
- Added focused tests for valid baseline, deterministic digest, platform/schema rejection, parameter-unit coverage, design-constraint/layout consistency, required workflow stages, external dependency declarations, layout/connectivity consistency, synthetic evidence classification and invalid inputs.
- Added Q12.1 design/acceptance documentation and public API exports. Full CI and acceptance remain pending; do not mark Q12.1 verified until all ten jobs pass and merge/post-merge tracker deployment are confirmed.
- No hardware execution, DRC/LVS, lab qualification, foundry sign-off or production certification is claimed.


## 2026-12-08 — Q12.1 verified; Q12.2 started

- **Q12.1 is verified and complete.** PR #280 squash-merged to `main` as `d4f0e530e196ddcd226998bd7528e171fdc958c6`.
- Latest-head PR CI [#47963511442](https://github.com/purple-idiot/purpleidiot/actions/runs/47963511442) passed all ten jobs. Post-merge main CI [#47963878995](https://github.com/purple-idiot/purpleidiot/actions/runs/47963878995) passed all ten jobs. Tracker deployment [#47963878921](https://github.com/purple-idiot/purpleidiot/actions/runs/47963878921) succeeded.
- **Q12.2 is active.** Branch: `quenting/q12-2-design-to-compile-workflow`.
- Added `ReferenceDesignWorkflowResult`, `ReferenceWorkflowStage` and `run_reference_design_workflow`. The workflow requires an explicitly supplied baseline, circuit and target profile; target width/connectivity must exactly match the reference design.
- The orchestration records metadata-only `DeviceModel` binding, existing target compilation, ideal state-vector simulation, stage statuses, evidence classifications and deterministic SHA-256 digests for source/compiled IR, target, outputs and the full workflow.
- T1/T2 remain synthetic metadata; no physical model/noise is inferred. Physical DRC/LVS and lab characterization remain blocked because PDK/engine and instrument are unselected.
- Added focused Q12.2 tests and API/workflow documentation. PR CI and full acceptance are pending; do not mark Q12.2 verified until latest-head 10/10 CI, merge, post-merge main 10/10 CI and tracker deployment are confirmed.


## 2026-12-08 — Q12.2 verified; Q12.3 layout handoff implementation started

- **Q12.2 is verified and complete.** PR #281 squash-merged to main as `6ea92ee3938002f302b8bd603ca6729df855317f`. Latest-head PR CI [#47964483841](https://github.com/purple-idiot/purpleidiot/actions/runs/47964483841) passed all ten jobs; post-merge main CI [#47965585195](https://github.com/purple-idiot/purpleidiot/actions/runs/47965585195) passed all ten jobs; tracker deployment [#47965585201](https://github.com/purple-idiot/purpleidiot/actions/runs/47965585201) succeeded.
- Q12 remains exactly six milestones; Q12.6 is final and no Q12.7 is planned.
- **Q12.3 is verified and complete.** PR #282 squash-merged to `main` as `47cf706b7d2cca17042186b6c08d103b1c611cff`. Latest-head PR CI [#47967096763](https://github.com/purple-idiot/purpleidiot/actions/runs/47967096763) passed all ten jobs; post-merge main CI [#47968418911](https://github.com/purple-idiot/purpleidiot/actions/runs/47968418911) passed all ten jobs; tracker deployment [#47968419100](https://github.com/purple-idiot/purpleidiot/actions/runs/47968419100) succeeded.
- Added `ReferencePhysicalHandoffResult`, ordered stage records and `build_reference_physical_handoff`. The API requires the exact Q12.1 baseline, a digest-valid matching Q12.2 workflow and explicit unique bindings for every logical netlist component.
- The handoff contains a placement report, generic bounds/spacing validation, deterministic JSON layout and SVG preview artifacts, artifact SHA-256 values, source/baseline/workflow/netlist/layout digests and an overall handoff digest.
- PDK/layer mapping, design-rule evaluation, GDSII/OASIS writer, physical DRC, LVS and foundry sign-off remain blocked. JSON/SVG are technology-neutral planning artifacts only; no physical DRC/LVS or fabrication-ready geometry is claimed.
- Added focused Q12.3 acceptance tests, public API exports and design documentation. Q12.3 acceptance is software-contract and CI verification only; no physical verification is inferred.

## 2026-12-08 — Q12.3 verified; Q12.4 started

- Q12.3 PR #282 is merged as `47cf706b7d2cca17042186b6c08d103b1c611cff`; latest-head PR CI #47967096763 and post-merge main CI #47968418911 passed all ten jobs; tracker deployment #47968419100 succeeded.
- Q12.4 is now the active implementation milestone. Scope: connect available characterization records to the analysis engine while requiring explicit calibration revision, units, acquisition conditions, source/provenance and evidence classification. Synthetic fixtures must remain labeled synthetic; measured, published and simulated evidence remain distinct.
- No instrument is selected. Live characterization/instrument execution remains optional, explicitly authorized and blocked unless a concrete supported adapter and operator authorization are supplied. Q12.4 must not infer calibration, units, uncertainty, hardware identity or physical qualification.
- Q12 remains exactly six milestones; Q12.6 is final and no Q12.7 is planned.


## 2026-12-08 — Q12.6 verified; Q12 complete

- **Q12.6 is verified and complete.** PR #293 squash-merged to `main` as `fae50c72f6cdbf7d54621981b905823906e64ad2`.
- Latest-head PR CI [#47975972345](https://github.com/purple-idiot/purpleidiot/actions/runs/47975972345) passed all ten jobs. Post-merge main CI [#47976181573](https://github.com/purple-idiot/purpleidiot/actions/runs/47976181573) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Added `ReferenceIndependentReview`, `ReviewFinding`, `build_reference_independent_review` and `verify_reference_independent_review`. The immutable review binds the exact Q12.5 bundle digest, records distinct declared reviewer/submitter identities, reviewer role, timezone-aware timestamp, scope, all eight required checklist responses, findings, rationale and external evidence references.
- Failed checklist responses and unresolved major/blocking findings result in a blocked decision. Resolved/accepted findings require rationale. Deterministic canonical JSON and SHA-256 detect review-record tampering and replay against a different Q12.5 bundle.
- External evidence references are retained but not independently validated. Reviewer identities are declared but not authenticated. Software evidence review acceptance does not establish physical qualification, foundry sign-off or production authorization; all remain explicitly not established. No instrument acquisition, physical DRC/LVS, foundry review or production release is performed.
- Q12 is complete with exactly six milestones (Q12.1–Q12.6). Q12.6 is final; no Q12.7 exists. Completion refers to the software evidence workflow and review gate only, not physical or production qualification.


## Q13 — Autonomous Quantum Chip Design and Pre-Foundry Engineering

- Started on `quenting/q13-pre-foundry-chip-design`, based on current `main`; `main` remains untouched.
- Reference target is the existing provider-neutral two-qubit transmon software case. No foundry, vendor, PDK or physical QPU is selected.
- Q13 is an implementation program, not an acceptance claim. Existing device schemas, netlist/layout, PDK metadata, export/DRC/LVS contracts and Q12 evidence workflow are foundations only.
- First audit finding: Q7/Q12 documentation and implementation have conflicting status statements around native GDSII writing. Consolidation and independent artifact round-trip verification are first priority.
- Q13.1 initial implementation added on branch: versioned chip specification, physical primitives (polygon/path/circle/rectangle), component and terminal/net models, die-bound checks, deterministic serialization and design digest. Focused tests added; CI verification pending.
- No physical DRC/LVS, solver execution, PDK qualification or foundry readiness is claimed at start.


## Q13 branch implementation update (2026-12-10)

- Q13.1: versioned process-neutral chip specification, geometry primitives, component/net connectivity, die-bound validation, deterministic serialization/digest, and two-qubit transmon reference generator.
- Q13.2: deterministic physical-layout compiler emits canonical JSON and SVG preview; structural checks reject zero-area/self-intersecting polygons and zero-length path segments. Added focused tests and public API exports.
- Fixed the Q13.1 test import syntax defect found during this check.
- CI status: no GitHub Actions workflow run or commit status was returned for the latest branch commit at the time of this update. Tests are authored but not claimed as executed.
- Q13.2 scope remains process-neutral. No DRC/LVS, routing synthesis, PDK rule evaluation, EM simulation or fabrication qualification is claimed.


## Q13.3 branch update (2026-12-10)

- Added a Q13 GDSII export path from the compiled physical layout artifact. Supported primitive mapping: polygon, rectangle, circle-to-boundary approximation and path.
- Requires explicit layer-role, layer-name and exact PDK-purpose bindings; validates the PDK manifest and units; verifies layout artifact identity/digest; emits GDSII bytes plus byte/layout/specification/PDK digests.
- Added tests for GDSII record framing and element counts, polygon/circle output, missing mapping, purpose mismatch, unit mismatch and tampered layout artifacts.
- Added the new Q13 modules to wheel/sdist package-content CI auditing.
- Independent GDSII read-back, actual PDK DRC/LVS, EM solver and foundry review remain outstanding.


## Q13.3 read-back update (2026-12-10)

- Added a separate in-process GDSII record reader and export verifier. It validates record framing, library/cell structure, supported BOUNDARY/PATH records, layers, widths, XY payloads, units, cell name, shape counts and byte/layout/specification digests.
- Added focused read-back tests, including truncated stream, tampered bytes and mismatched source layout.
- The first CI run exposed a writer digest newline-encoding defect and an incorrectly scoped non-finite-parameter test; both have been corrected.
- Corrected CI rerun #48514601134 is queued. No pass is claimed yet.
- External KLayout read-back and real PDK DRC/LVS remain outstanding.


## Q13 external-parser integration update (2026-12-10)

- Added optional KLayout batch CLI read-back adapter; it reads the exact generated GDSII bytes and checks top-cell identity, cell count, layer/datatype pairs, per-layer shape counts and database-unit grid against the source layout.
- Adapter tests use a mocked process runner. They verify the orchestration and fail-closed comparisons but do not count as a real KLayout execution.
- No KLayout executable or real process kit has been run/selected yet. Real host execution and PDK DRC/LVS remain external acceptance gates.


## Q13.5 circuit model update (2026-12-10)

- Added an ideal transmon charge-basis spectrum solver using the Hamiltonian H/h = 4 EC (n-ng)^2 - EJ cos(phi), in GHz.
- Computes low energy levels, f01 and anharmonicity; compares a requested charge cutoff with a larger cutoff to report convergence.
- Uses the standard library only; no NumPy/SciPy dependency added.
- This is a circuit-level ideal model only. It does not extract EJ/EC from layout, run EM simulation or claim fabricated-device prediction.


## Q13 platform selection research (2026-12-10)

- Added `docs/quenting-q13-platform-selection.md` with current provider access, device regions, QPU costs, open PDK/foundry candidates, host requirements and an executable staged pilot.
- Recommended free smoke test: IBM Quantum Open Plan (10 minutes/month).
- Recommended paid hardware pilot: IQM Garnet via AWS Braket ($0.30/task + $0.00145/shot; device region eu-north-1).
- Recommended optional layout/simulation base: QPDK v0.4.4 (Python >=3.12,<3.15); QPDK is generic and explicitly has no full design-rule table.
- TII QFoundry Process v1.2 is a real process-specific PDK with a public KLayout DRC macro; external fabrication access remains unconfirmed. TII's QPU cloud service was initially partner-only.
- No provider/foundry selection is frozen and no paid QPU task has been submitted.


## QPDK adapter update (2026-12-10)

- Added optional `quantum-layout` dependency pinned to QPDK 0.4.4 for Python 3.12–3.13 only; no change to Quenting's base dependencies.
- Added a lazy adapter for upstream QPDK transmon, resonator, interdigital-capacitor and composite readout components, plus a two-transmon shared-readout test vehicle and GDSII export with SHA-256 provenance.
- The QPDK test vehicle does not implement a dedicated qubit-qubit entangling coupler and uses QPDK's generic process stack. It is not a replacement for the Quenting coupling reference or a foundry-qualified design.
- Adapter has not yet been executed on a host with QPDK installed; CI only checks that missing optional dependencies fail cleanly.


## Q13 process-specific DRC adapter update (2026-12-10)

- Added a Quenting wrapper around UEIF's existing KLayout batch adapter for trusted host-configured DRC decks.
- Requires the exact PDK manifest bound into the GDSII export; stages exact bytes; runs `layout.drc`; binds output to source layout, GDSII digest, PDK ID/revision/digest and DRC deck SHA-256.
- DRC process success is not interpreted as zero violations; the generated report must be inspected separately.
- Tests mock the KLayout process. No real QFoundry DRC execution has been performed because no QFoundry-compatible mask layout, host executable or external process authorization has been established.


## CI verification — Q13 implementation increment

- GitHub Actions run `48516999529` passed all 10 jobs on commit `130c8ff2f170ebb53663bb8d59aedf76ec64f954`.
- Passed base build/test matrix on Python 3.9, 3.10, 3.11, 3.12 and 3.13.
- Passed MPS optional-extra matrix on Python 3.9, 3.10, 3.11, 3.12 and 3.13.
- This verifies package build/install, public imports, unit tests and optional MPS integration. It does not verify a real KLayout executable, a real PDK DRC, EM solver execution, cloud QPU access or fabrication.


## 2026-12-10 — Q13/Q14 merge reconciliation and Q15 lifecycle closure

- Q13 PR #385 merged to `main` as `fdf63053df64f9ea5d6f645ebf661dfc2ef8801f`. Post-merge workflow #48534949887 completed successfully: all ten Python 3.9–3.13 base and MPS optional-extra jobs passed.
- Q13 provides the process-neutral chip specification/reference generator, deterministic layout JSON/SVG, GDSII writer and in-process read-back, optional KLayout read-back/DRC adapters, ideal transmon spectrum model, optional QPDK adapter and host preflight.
- Q13 remains an active engineering program: physical component/layout completeness, real KLayout execution, real process PDK/DRC/LVS, EM solver execution, constraint-driven optimization and integrated pre-foundry release remain open. Mocked adapter tests and synthetic PDK fixtures are not physical validation.
- Q14 PR #386 merged to `main` as `320b2b38a1088ebd71a20a41849bb26a13420868`. Post-merge workflow #48536726739 completed successfully: all ten jobs passed.
- Q14 adds natural-language objective capture and generic discovery prompts only. It does not yet capture discovery answers, create typed requirements, record accept/reject approvals or generate a chip design.
- Q15 is the active lifecycle-closure program. Its baseline and gap register are documented in `docs/quenting-lifecycle-closure-plan.md`; the roadmap defines Q15.1–Q15.9.
- The approved reference case remains the provider-neutral two-qubit superconducting transmon software design. No vendor, foundry, PDK, instrument or QPU is selected by default.
- No real foundry DRC/LVS, EM solver, physical QPU, fabrication or production qualification is claimed. External stages remain blocked until real tools, data, authorization and independent evidence exist.


## Q15.2 implementation update — 2026-12-10

- Added explicit discovery answer capture to `Case`; answers retain the question ID, declared actor, timezone-aware timestamp and case revision. Repeated answers append history; they do not automatically create requirements.
- Added discoverable reference-profile catalog and explicit selection of the two-qubit transmon reference profile.
- Added pending-by-default requirement proposals, a user-supplied design name, independent accept/reject decisions, append-only decision history, revision tracking, serialization/reconstruction and a digest-bound approved requirements document.
- The approved requirements output is not yet a `ChipSpecification` and does not generate geometry, GDSII, solver output or a release package. Those are Q15.3 onward.
- Focused tests and API documentation are authored. CI verification is pending on draft PR #387.


## Q15.2 Studio integration update — 2026-12-10

- Added the local `/quenting/design-intake` page and linked it from Quenting Studio.
- The UI now exposes objective entry, discovery answer forms, explicit reference-profile selection, design naming, and independent Yes/No controls for each proposed requirement.
- Case answers, proposal naming and decisions are saved as immutable project-scoped result artifacts. Each new snapshot links to its parent artifact; prior revisions are retained.
- Added `engineering_case` and `design_proposal` artifact types plus the `engineering_record` classification to the existing Quenting results store.
- Added project-scoped Studio API endpoints and tests for end-to-end intake, decisions, project isolation, artifact persistence across Studio restart and page/script delivery.
- The Studio UI is a local single-user interface. Its actor label is caller-declared, not authenticated. It produces an approved requirements document only; Q15.3 still needs to generate the architecture and chip specification.
- CI on the earlier API-only snapshot found one test expectation error (a required item was incorrectly treated as optional); the test was corrected. The first Studio-integrated CI run then found two UI/workspace assertions that were corrected. Latest-head workflow #48540913351 passed all ten jobs: five Python 3.9–3.13 build/test jobs and five MPS optional-extra jobs.


## Q15.3 implementation update — 2026-12-10

- Added digest and consistency validation for approved requirements, including profile identity, canonical requirement membership and append-only decision-history consistency.
- Added a requirements-to-chip-specification bridge that reuses the existing Q13 two-qubit transmon reference generator.
- The generator requires explicit `parameter_source="synthetic_reference"`; it has no implicit default. User-supplied target values are not implemented.
- The generated `ChipSpecification` binds the approved-requirements digest, proposal ID and case ID into provenance and explicitly records `not_process_qualified`.
- Added a project artifact type for `chip_specification`, a Studio generation endpoint, idempotent artifact persistence and an explicit unchecked consent control in Design Intake.
- The Studio displays the synthetic reference values before generation. Substrate, junction process and PDK remain unselected.
- Focused architecture and Studio tests are authored; CI verification is pending for the Q15.3 changes.


## Q15.4 implementation update — 2026-12-10

- Connected saved chip specifications to the Q13 structural geometry validator and deterministic JSON/SVG physical layout compiler.
- Added a project-scoped `physical_layout` artifact with the layout digest, canonical JSON, SVG, structural report, source specification digest and parent artifact link.
- Added Studio endpoints and a layout-preview panel. The user can compile and inspect the SVG from the generated chip specification; saved previews survive restart.
- Repeated compilation for the same specification artifact is idempotent.
- The report explicitly preserves the existing validator's limitations: no PDK layer map, DRC/LVS, minimum clearance, overlap, impedance, EM, thermal or fabrication checks.
- Focused API and persistence tests are authored; CI verification is pending for Q15.3/Q15.4.


## Q15.5 implementation update — 2026-12-10

- Added project-scoped PDK manifest import and validation, including a clearly labelled synthetic two-layer reference map for demonstrations.
- Added explicit geometry-role to PDK-layer bindings, GDSII generation, in-process structural read-back and immutable `gdsii_export` artifacts with source/PDK/layout digests and downloadable bytes.
- Added optional KLayout host read-back with explicit `passed`, `not_available` and `failed` outcomes; executed reports persist as parent-linked evidence.
- Added Studio controls for importing/selecting a PDK manifest, mapping roles, exporting/downloading GDSII and requesting KLayout read-back.
- Synthetic PDK metadata is marked not-for-fabrication; caller-declared PDK provenance is not authenticated.
- No trusted foundry DRC/LVS deck is available or assumed. Process-specific DRC/LVS, EM, thermal and fabrication sign-off remain blocked pending real process resources.
- Focused PDK/GDSII/Studio tests passed in workflow #48545574703 (10/10 jobs).


## Q15.6 implementation update — 2026-12-10

- Connected the existing ideal charge-basis transmon solver to the generated two-qubit reference ChipSpecification.
- Added an explicit leading-order EJ/EC derivation from synthetic target frequency and anharmonicity; the exact solver reports predicted spectrum and residuals rather than forcing a target match.
- Added per-transmon results, numerical convergence state, source specification digest and model limitations.
- Added project-scoped immutable `physics_analysis` artifacts, Studio controls and API list/run endpoints.
- The analysis runs each transmon independently. Coupler, readout network, decoherence, drive, EM, thermal and fabrication effects remain outside this model.
- Focused physics and Studio persistence tests are authored; CI verification is pending.


## Q15.6 parameter optimization update — 2026-12-10

- Added a deterministic finite-difference Newton optimizer with backtracking and positive EJ/EC constraints.
- The optimizer starts from Q15.6's leading-order estimate and fits each isolated transmon to its synthetic target transition frequency and anharmonicity.
- Reports include initial/optimized EJ and EC, EJ/EC ratio, iteration count, exact spectrum, convergence and final target residuals.
- Added immutable project-scoped `physics_optimization` artifacts, idempotent persistence, Studio controls and API endpoints.
- The optimizer does not alter the physical layout or optimize coupling, resonators, process, EM or thermal behavior.
- Focused optimization and Studio persistence tests are authored; CI verification is pending.


## Q15.6 implementation update — 2026-12-10

- Connected the existing trusted-host KLayout DRC adapter to the project-backed Studio lifecycle.
- DRC execution is enabled only by host environment configuration and an exact PDK manifest digest match. The browser cannot submit an arbitrary executable or deck path.
- Preserved report bytes, report digest, deck digest, PDK digest, GDSII digest and layout digest in the immutable DRC execution evidence artifact.
- Added Studio controls for requesting configured DRC, viewing evidence and downloading the report.
- Added explicit `not_configured` and `blocked` outcomes when host resources or PDK binding are unavailable.
- A successful deck execution is not interpreted as zero violations; the report requires review. LVS and fabrication sign-off remain separate gates.
- Focused DRC and Studio API tests are authored; CI verification is pending.


## Q15.7 implementation update — 2026-12-10

- Added a deterministic pre-foundry ZIP handoff bound to the exact approved proposal, chip specification, physical layout, PDK manifest and GDSII export lineage.
- Included available KLayout read-back, DRC report, ideal-transmon spectrum and EJ/EC fit records when present.
- Added per-file SHA-256 entries, source artifact identities, a machine-readable manifest and the existing Q7 physical-design release gate assessment.
- The release gate retains missing/failed required evidence. The archive is a reproducible handoff snapshot, not a release approval or fabrication authorization.
- Added Studio build/list/download controls and deterministic/idempotent package tests.
- The project result store has a 2 MiB JSON payload limit; package generation has an explicit 1.3 MB ZIP guard pending external artifact storage.
- Q15.7 CI verification is pending.


## Q15.6/Q15.7 verification correction — 2026-12-10

- Integrated workflow #48551083052 exposed two defects: a failed DRC result lacked the required EDA error code, and the handoff builder assumed the latest proposal's direct parent was the case rather than traversing immutable proposal revisions.
- Added the required DRC error code for non-zero process exits.
- Updated handoff lineage resolution to walk proposal revisions back to the engineering case, verify stable proposal identity and include the revision history in the archive.
- Added regression assertions for both findings.
- Corrected latest branch head: `28d7925a782db4c1dc4726ab7923616317a17215`.
- Rerun workflow #48551602759 is queued; no acceptance claim is made until all ten jobs complete.


## Q15.5–Q15.7 integrated CI acceptance — 2026-12-10

- Fixed both failures from workflow #48551083052 and the revision-counter issue from #48551708809.
- The DRC failed-result contract now includes its required error code.
- Pre-foundry packaging traverses the immutable proposal revision chain back to its engineering case and stores the numeric result-artifact revision separately from the design revision label.
- Latest integrated workflow #48551986026 passed all ten jobs: Python 3.9–3.13 build/test and MPS optional-extra jobs.
- This verifies the software tests and package audit only. No real host KLayout DRC, LVS, foundry sign-off or fabrication validation was run.
