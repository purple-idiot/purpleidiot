# Quenting Q4.4 — Pulse Schedule Constraint Validation

## Scope

Q4.4 adds platform-neutral validation of a pulse schedule against explicit limits supplied by the caller. It does not select or infer a hardware platform.

## API

- `PulseConstraints` accepts optional maximum absolute peak amplitude, minimum/maximum pulse duration, maximum total schedule duration, maximum concurrent drive count and allowed target indices.
- `validate_pulse_schedule(schedule, constraints)` returns a `PulseConstraintReport` with validity, structured issues, logical pulse count, total duration and peak concurrency.
- Peak amplitude accounts for the largest absolute sampled-envelope multiplier.
- Concurrency is calculated from half-open pulse intervals; adjacent pulses do not overlap.

## Interpretation and limits

Constraints are caller-supplied software limits, not vendor specifications or device qualification. No default platform, amplitude limit, timing limit or target set is inferred. The validator does not compile or optimize schedules, model pulse distortion, or contact instruments. The report is a deterministic structural check against the values supplied by the caller.
