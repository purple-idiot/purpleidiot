# Quenting Q4.11 — Explicit Idle-Frame Evolution

## Scope

Q4.11 adds caller-supplied per-qubit idle-frame detuning to absolute-time pulse schedule simulation. It allows a qubit with no directly scheduled pulse active during a schedule interval to accumulate rotating-frame phase during that interval.

## API and behavior

- `PulseSimulator.run_schedule(..., idle_detunings_rad_per_us=...)` accepts one finite detuning value per schedule qubit.
- `None` preserves the prior zero-idle-evolution behavior.
- Idle detuning is applied during intervals bounded by scheduled pulse/envelope boundaries when a qubit has no directly active pulse.
- If crosstalk contributes a drive to an otherwise inactive spectator, the explicit idle detuning is combined with that induced drive.
- A directly active pulse uses its own declared detuning for that interval; the idle detuning is not added on top of it.
- No evolution is added before the first schedule event or after the final event.

## Limits

This is an explicit rotating-frame model driven by caller-supplied constant detunings. It is not a clock-jitter model, does not infer qubit frequencies or drift, and does not model decoherence during idle periods. No physical calibration is implied.
