# Quenting Q4.9 — Explicit Pulse Timing Sensitivity Scenarios

## Scope

Q4.9 adds deterministic sensitivity analysis for absolute-time `PulseSchedule` timing. Each scenario supplies one start-time offset and one duration scale per scheduled event.

## API

- `PulseTimingScenario` stores a unique scenario name, `start_time_offsets_us` and positive `duration_scales`.
- `analyze_pulse_timing_scenarios(schedule, scenarios, initial_state=None, simulator=None)` evaluates the nominal schedule and each caller-defined timing variation.
- Results include the varied `PulseResult` and state fidelity relative to nominal.
- Schedule composition mode is preserved. The same schedule validation rules apply after perturbation, so invalid overlaps remain rejected unless the schedule explicitly enables same-qubit combination.
- Negative resulting start times and non-positive duration scales are rejected.

## Interpretation and limits

Offsets and duration scales are deterministic caller inputs. They are not measured timing jitter, probability distributions, confidence intervals or hardware timing specifications. The simulator does not add free-evolution phases during idle gaps, infer a clock model or characterize instrument latency. This feature measures sensitivity within Quenting's existing pulse model only. No physical timing accuracy is implied.
