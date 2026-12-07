# Quenting Q4.6 — Explicit Pulse Calibration Scenarios

## Scope

Q4.6 adds deterministic sensitivity analysis for caller-defined pulse-control variations. Each scenario supplies one amplitude scale and one detuning offset per logical pulse in a sequential PulseSequence.

## API

- `PulseCalibrationScenario` names a scenario and stores per-pulse amplitude scales and detuning offsets.
- `analyze_pulse_calibration_scenarios(sequence, scenarios, initial_state=None, simulator=None)` runs a nominal sequence and each varied sequence.
- Each scenario result includes its simulated state and fidelity relative to the nominal output.
- Parameter arrays must match the logical pulse count; scenario names must be unique.

## Interpretation and limits

Scenarios are explicit deterministic inputs, not probability samples. The analysis does not infer distributions, confidence intervals, parameter correlations, calibration quality or physical error bars. It is a software sensitivity comparison under the supplied variations. It currently accepts sequential PulseSequence inputs, not absolute-time PulseSchedule objects. No physical calibration data is automatically imported or modified.
