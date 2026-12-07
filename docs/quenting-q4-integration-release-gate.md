# Quenting Q4.12 — Pulse Engineering Integration & Release Gate

## Purpose

Q4.12 is the final numbered checkpoint in the approved Q4 phase. It integrates the Q4.1–Q4.11 pulse/control capabilities and verifies their documented contracts together. Q4.12 does not create a new Q4.13 or extend the approved Q0–Q12 roadmap.

## Integrated acceptance coverage

- Sampled pulse envelopes and caller-defined causal FIR distortion compose without mutating the original envelope.
- Absolute-time scheduling supports independent simultaneous drives and opt-in additive same-qubit controls; the default remains fail-closed.
- Caller-defined schedule constraints validate amplitude, pulse duration, total duration, allowed targets and concurrency.
- Versioned JSON schedule export/import preserves the schedule and its opt-in combination setting.
- The integrated simulator path accepts explicit crosstalk and idle-frame detuning inputs, preserves state normalization and gives equivalent results before and after schedule round-trip.
- Conservative pulse optimization preserves reference evolution for mergeable rectangular controls.
- Calibration and timing sensitivity scenarios remain explicit deterministic inputs and produce comparisons against nominal simulation.
- Existing Q4 regression tests and the complete supported CI matrix remain green.

## Release-gate evidence

The gate is accepted only when:
1. The focused Q4 integration tests and existing pulse regression tests pass.
2. The repository CI matrix passes on Python 3.9–3.13, including the MPS optional-extra jobs and packaging checks.
3. Schedule interchange and backward-compatibility tests pass.
4. The roadmap, progress register, test plan and live tracker identify Q4.12 as the final Q4 checkpoint and record the same evidence.
5. Unsupported behavior and physical-validation boundaries remain explicit.

## Explicit limits and deferred physics

The current pulse engine remains a two-level mathematical simulator. Q4.12 does not claim leakage or multilevel physics, decoherence during idle periods, inferred calibration distributions, measured jitter, measured crosstalk coefficients, physical control-line response, or real instrument execution. Leakage/multilevel models remain deferred until a concrete model and authoritative reference cases are available for validation. Caller-supplied parameters are not measurements.

No hardware provider, platform, instrument or vendor is selected by this checkpoint. No instrument is contacted or controlled.

## Exit decision

Q4 is **Verified**. PR #217 is merged; pre-merge and post-merge ten-job CI runs passed. The live tracker artifact retry issue was corrected in PR #218, and Pages deployment run `47733941087` succeeded. Q4.12 is the final Q4 checkpoint; Q5 may proceed. This is repository-level verification, not physical-device validation.
