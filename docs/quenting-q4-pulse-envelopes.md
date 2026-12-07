# Quenting Q4.1 — Sampled Pulse Envelopes

## Scope

Q4.1 adds a dependency-free sampled-envelope representation to the existing sequential rotating-frame pulse simulator. The existing rectangular Pulse API remains valid and retains its exact constant-Hamiltonian update.

## API

- `PulseEnvelope(samples)` stores a non-empty immutable tuple of finite real amplitude multipliers.
- Samples are applied in tuple order over equal-duration segments spanning the parent pulse's `duration_us`.
- Each segment is treated as a constant drive and propagated with the existing exact two-level rotating-frame unitary.
- `Pulse(..., envelope=None)` preserves rectangular behavior. Supplying a `PulseEnvelope` scales `amplitude_rad_per_us` by each sample.
- `PulseResult.pulse_count` counts logical pulses, not envelope segments; total duration remains the sum of pulse durations.

Example:

```python
from idiot import quenting

pulse = quenting.Pulse(
    target=0,
    amplitude_rad_per_us=3.0,
    duration_us=1.0,
    envelope=quenting.PulseEnvelope((0.0, 0.5, 1.0, 0.5, 0.0)),
)
sequence = quenting.PulseSequence(1).add(pulse)
result = quenting.PulseSimulator().run(sequence)
```

## Acceptance and limits

- The envelope is piecewise constant, not a continuous analytic waveform.
- Segments are sequential; simultaneous drives are not implemented.
- The model remains two-level and unitary. Leakage, crosstalk, distortion, calibration uncertainty, vendor schedule import/export and instrument execution are not implemented.
- No physical calibration or hardware accuracy is implied.
- Analytic acceptance includes equal-area, fixed-phase, zero-detuning equivalence with a rectangular pulse; this does not establish equivalence for changing phase or nonzero detuning.

## Validation

Tests cover envelope validation, backward-compatible rectangular pulses, equal-area analytic equivalence, duration accounting and state normalization.
