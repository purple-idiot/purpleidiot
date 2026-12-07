# Q6.4 — Scheduling and resource-aware reports

## Purpose

Q6.4 adds deterministic, dependency-aware circuit scheduling with explicit timing inputs and named resource constraints. It is a software planning/reporting layer; it does not submit work to hardware.

## Public API

- `schedule_circuit(circuit, gate_durations, time_unit, resource_capacities=None, operation_resources=None, target_profile=None)`
- `CircuitScheduleResult` contains immutable scheduled-operation records and a report; `chronological` presents operations sorted by start time and source index.
- `ScheduledOperation` records source index, gate, targets, start, duration, finish, dependency layer and resource assignments.
- `CircuitScheduleReport` records gate count, dependency depth, makespan, total gate time, critical-path time, average and peak parallelism, time unit, optional target ID and per-resource usage.
- `ResourceUsage` reports capacity, peak usage, busy time and normalized utilization.
- `Chip.schedule` delegates to the same public scheduler and checks the chip's declared qubit capacity.

## Scheduling semantics

- Operations preserve source order on every shared qubit.
- Operations on disjoint qubits may overlap.
- A gate's duration is supplied by gate name; an integer operation-index entry overrides the gate-name default.
- Every scheduled operation requires a finite positive duration. The caller must provide a non-empty time-unit label; no unit conversion or device default is inferred.
- Optional named resources have positive integer capacities. Each operation may request one unit of each assigned resource. The scheduler finds the earliest interval that satisfies all qubit dependencies and resource capacities, checking conflicts across the entire candidate interval.
- Optional `TargetProfile` validation rejects incompatible native gates, qubit capacity, couplers or directed CX orientation before scheduling.

## Reports

The report distinguishes:
- **Dependency depth:** longest number of gate layers under per-qubit ordering
- **Makespan:** finish time of the final scheduled operation
- **Total gate time:** sum of all operation durations
- **Critical-path time:** longest dependency-chain duration, ignoring additional resource contention
- **Average parallelism:** total gate time divided by makespan
- **Peak parallel gates:** maximum simultaneous gate count
- **Resource usage:** declared capacity, peak use, summed busy time and utilization over makespan × capacity

## Boundaries

Durations are explicit caller-provided values, not measured or inferred device timings. Resource assignments and capacities are likewise caller-supplied. The scheduler does not model calibration, pulse-level alignment, crosstalk, thermal constraints, queueing, vendor policies, gate error, or hardware execution. Its deterministic greedy list schedule is not claimed to be a globally optimal makespan solution.

## Acceptance

Q6.4 acceptance requires focused scheduling/resource tests, Python 3.9–3.13 core CI, MPS optional-extra jobs, wheel/sdist audit, clean installation checks, documentation review, and tracker deployment evidence.
