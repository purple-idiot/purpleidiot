# Quenting Q4.5 — Conservative Pulse Sequence Optimization

## Scope

Q4.5 adds a conservative optimization pass for sequential PulseSequence objects. It merges only adjacent rectangular pulses with exactly identical target, amplitude, phase and detuning.

## API

- `optimize_pulse_sequence(sequence)` returns a `PulseOptimizationResult` containing a new optimized sequence and original/optimized/merged pulse counts.
- The input sequence is not mutated.
- Adjacent eligible pulses are replaced by one pulse with the sum of their durations.
- Pulses with sampled envelopes, different targets or any differing control parameter are preserved.

## Correctness boundary

For eligible adjacent pulses, the Hamiltonian is constant and identical across the combined interval, so the exact constant-Hamiltonian evolution is preserved. The optimizer uses exact parameter equality and does not perform approximate merging, pulse rescaling, envelope approximation, global scheduling or platform-specific optimization.
