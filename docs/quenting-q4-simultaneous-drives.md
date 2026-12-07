# Quenting Q4.2 — Simultaneous Independent Drives

## Scope

Q4.2 adds an absolute-time pulse schedule that permits overlapping drives on distinct qubits. Each pulse may use the sampled piecewise-constant envelope introduced in Q4.1. Schedule time is measured in microseconds.

## API

- `PulseSchedule(qubits)` creates a schedule for a fixed register.
- `schedule.add(pulse, start_time_us=...)` adds a pulse at an explicit non-negative start time.
- `PulseSimulator.run_schedule(schedule, initial_state=None)` evolves all scheduled drives across the union of pulse and envelope-segment boundaries.
- The result's pulse count is the number of scheduled logical pulses; duration is the schedule's final end time, including idle gaps.

## Concurrency contract

- Overlapping pulses on distinct qubits are supported. Their local single-qubit updates commute and may be applied in either order.
- By default, overlapping pulses on the same qubit are rejected. Q4.8 adds an explicit `combine_same_qubit_drives=True` mode that sums control vectors under a linear same-rotating-frame Hamiltonian assumption; see [combined drives](quenting-q4-combined-drives.md).
- Adjacent same-qubit pulses are permitted.
- This is not a crosstalk or coupled multi-qubit interaction model.

## Limits and validation

The simulator remains a two-level, unitary rotating-frame model. No leakage, crosstalk, distortion, calibration uncertainty, provider schedule format or instrument execution is implemented. Tests compare simultaneous independent pi drives with the equivalent ideal circuit and verify same-qubit overlap rejection. No physical accuracy is implied.
