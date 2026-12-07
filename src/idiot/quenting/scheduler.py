"""Dependency-aware circuit scheduling with explicit durations and resources."""
import math
from dataclasses import dataclass

from .circuit import Circuit
from .target import TargetProfile, validate_circuit_for_target


@dataclass(frozen=True)
class ScheduledOperation:
    operation_index: int
    gate: str
    targets: tuple
    start_time: float
    duration: float
    finish_time: float
    dependency_layer: int
    resources: tuple

    def as_dict(self):
        return {
            "operation_index": self.operation_index,
            "gate": self.gate,
            "targets": list(self.targets),
            "start_time": self.start_time,
            "duration": self.duration,
            "finish_time": self.finish_time,
            "dependency_layer": self.dependency_layer,
            "resources": list(self.resources),
        }


@dataclass(frozen=True)
class ResourceUsage:
    resource: str
    capacity: int
    peak_usage: int
    busy_time: float
    utilization: float

    def as_dict(self):
        return {
            "resource": self.resource,
            "capacity": self.capacity,
            "peak_usage": self.peak_usage,
            "busy_time": self.busy_time,
            "utilization": self.utilization,
        }


@dataclass(frozen=True)
class CircuitScheduleReport:
    gate_count: int
    dependency_depth: int
    makespan: float
    total_gate_time: float
    critical_path_time: float
    average_parallelism: float
    peak_parallel_gates: int
    time_unit: str
    target_id: str
    resource_usage: tuple

    def as_dict(self):
        return {
            "gate_count": self.gate_count,
            "dependency_depth": self.dependency_depth,
            "makespan": self.makespan,
            "total_gate_time": self.total_gate_time,
            "critical_path_time": self.critical_path_time,
            "average_parallelism": self.average_parallelism,
            "peak_parallel_gates": self.peak_parallel_gates,
            "time_unit": self.time_unit,
            "target_id": self.target_id,
            "resource_usage": [item.as_dict() for item in self.resource_usage],
        }


@dataclass(frozen=True)
class CircuitScheduleResult:
    operations: tuple
    report: CircuitScheduleReport

    @property
    def chronological(self):
        return tuple(sorted(
            self.operations,
            key=lambda item: (item.start_time, item.operation_index),
        ))

    def as_dict(self):
        return {
            "operations": [item.as_dict() for item in self.chronological],
            "report": self.report.as_dict(),
        }


def _validate_durations(circuit, gate_durations):
    if not isinstance(gate_durations, dict):
        raise TypeError("gate_durations must be a mapping")
    for key, value in gate_durations.items():
        if isinstance(key, bool) or not isinstance(key, (str, int)):
            raise TypeError("duration keys must be gate names or operation indices")
        if isinstance(key, int) and not 0 <= key < len(circuit.operations):
            raise ValueError("duration mapping contains an out-of-range operation index")
        if isinstance(key, str) and not key:
            raise ValueError("duration gate names must not be empty")
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value <= 0):
            raise ValueError("gate durations must be finite positive numbers")
    resolved = []
    for index, operation in enumerate(circuit.operations):
        if index in gate_durations:
            duration = gate_durations[index]
        elif operation.name in gate_durations:
            duration = gate_durations[operation.name]
        else:
            raise ValueError(
                "no explicit duration supplied for operation {} gate '{}'".format(
                    index, operation.name
                )
            )
        resolved.append(float(duration))
    return tuple(resolved)


def _validate_resources(circuit, resource_capacities, operation_resources):
    if resource_capacities is None:
        resource_capacities = {}
    if operation_resources is None:
        operation_resources = {}
    if not isinstance(resource_capacities, dict):
        raise TypeError("resource_capacities must be a mapping")
    if not isinstance(operation_resources, dict):
        raise TypeError("operation_resources must be a mapping")
    capacities = {}
    for name, capacity in resource_capacities.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("resource names must be non-empty strings")
        if (isinstance(capacity, bool) or not isinstance(capacity, int)
                or capacity < 1):
            raise ValueError("resource capacities must be positive integers")
        capacities[name] = capacity

    normalized = {}
    for index, names in operation_resources.items():
        if isinstance(index, bool) or not isinstance(index, int):
            raise TypeError("operation resource keys must be integer indices")
        if index < 0 or index >= len(circuit.operations):
            raise ValueError("operation_resources contains an out-of-range index")
        if not isinstance(names, (tuple, list)):
            raise TypeError("operation resource assignments must be tuples or lists")
        selected = tuple(names)
        if any(not isinstance(name, str) or not name.strip() for name in selected):
            raise ValueError("operation resource names must be non-empty strings")
        if len(set(selected)) != len(selected):
            raise ValueError("an operation cannot request the same resource twice")
        missing = set(selected) - set(capacities)
        if missing:
            raise ValueError(
                "resource capacities were not declared for: {}".format(
                    ", ".join(sorted(missing))
                )
            )
        normalized[index] = selected
    return capacities, normalized


def _peak_concurrency(intervals):
    events = []
    for start, finish in intervals:
        events.append((start, 1))
        events.append((finish, -1))
    active = peak = 0
    for _, delta in sorted(events, key=lambda item: (item[0], item[1])):
        active += delta
        peak = max(peak, active)
    return peak


def schedule_circuit(
    circuit,
    gate_durations,
    time_unit,
    resource_capacities=None,
    operation_resources=None,
    target_profile=None,
):
    """Schedule a unitary circuit using caller-supplied durations and resources.

    Operations preserve their source order on each qubit. Disjoint operations
    may overlap. Resource assignments are optional named capacity constraints;
    each operation consumes one unit of each resource it requests. Durations and
    the time unit are inputs, never inferred from a platform or vendor.
    """
    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be a Circuit")
    if not isinstance(time_unit, str) or not time_unit.strip():
        raise ValueError("time_unit must be a non-empty string")
    if target_profile is not None:
        if not isinstance(target_profile, TargetProfile):
            raise TypeError("target_profile must be a TargetProfile")
        compatibility = validate_circuit_for_target(circuit, target_profile)
        if not compatibility.compatible:
            first = compatibility.issues[0]
            raise ValueError(
                "circuit is incompatible with target '{}': operation {} {} ({})".format(
                    target_profile.target_id, first.operation_index,
                    first.gate, first.code
                )
            )

    durations = _validate_durations(circuit, gate_durations)
    capacities, assignments = _validate_resources(
        circuit, resource_capacities, operation_resources
    )

    reservations = {name: [] for name in capacities}
    last_finish = [0.0] * circuit.qubits
    last_layer = [0] * circuit.qubits
    critical_finish = [0.0] * circuit.qubits
    scheduled = []

    for index, operation in enumerate(circuit.operations):
        dependency_start = max(last_finish[q] for q in operation.targets)
        dependency_layer = 1 + max(last_layer[q] for q in operation.targets)
        duration = durations[index]
        resources = assignments.get(index, ())
        start = dependency_start

        # Advance to the earliest release time until all requested capacities
        # are available for the complete operation interval.
        while True:
            conflicts = []
            proposed_finish = start + duration
            for resource in resources:
                intervals = reservations[resource]
                breakpoints = {start}
                for reserved_start, reserved_finish in intervals:
                    if start < reserved_start < proposed_finish:
                        breakpoints.add(reserved_start)
                    if start < reserved_finish < proposed_finish:
                        breakpoints.add(reserved_finish)
                for point in sorted(breakpoints):
                    if point >= proposed_finish:
                        continue
                    active = [
                        reserved_finish
                        for reserved_start, reserved_finish in intervals
                        if reserved_start <= point < reserved_finish
                    ]
                    if len(active) >= capacities[resource]:
                        conflicts.append(min(active))
                        break
            if not conflicts:
                break
            next_start = min(conflicts)
            if next_start <= start:
                raise RuntimeError("resource scheduler failed to advance time")
            start = next_start

        finish = start + duration
        for resource in resources:
            reservations[resource].append((start, finish))
        for qubit in operation.targets:
            last_finish[qubit] = finish
            last_layer[qubit] = dependency_layer

        path_start = max(critical_finish[q] for q in operation.targets)
        path_finish = path_start + duration
        for qubit in operation.targets:
            critical_finish[qubit] = path_finish

        scheduled.append(ScheduledOperation(
            index, operation.name, tuple(operation.targets), start, duration,
            finish, dependency_layer, tuple(resources),
        ))

    makespan = max((item.finish_time for item in scheduled), default=0.0)
    total_gate_time = sum(durations)
    critical_path = max(critical_finish, default=0.0)
    peak_parallel = _peak_concurrency(
        [(item.start_time, item.finish_time) for item in scheduled]
    )
    resource_usage = []
    for name in sorted(capacities):
        intervals = reservations[name]
        busy = sum(finish - start for start, finish in intervals)
        peak = _peak_concurrency(intervals)
        utilization = (
            busy / (makespan * capacities[name]) if makespan > 0 else 0.0
        )
        resource_usage.append(ResourceUsage(
            name, capacities[name], peak, busy, utilization
        ))

    report = CircuitScheduleReport(
        len(scheduled),
        max(last_layer, default=0),
        makespan,
        total_gate_time,
        critical_path,
        total_gate_time / makespan if makespan > 0 else 0.0,
        peak_parallel,
        time_unit.strip(),
        target_profile.target_id if target_profile is not None else "",
        tuple(resource_usage),
    )
    return CircuitScheduleResult(tuple(scheduled), report)
