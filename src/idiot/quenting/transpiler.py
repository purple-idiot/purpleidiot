"""Provider-neutral gate decomposition and connectivity-aware compilation."""
import math
from dataclasses import dataclass

from .circuit import Circuit, GateOperation
from .target import TargetProfile


@dataclass(frozen=True)
class TargetCompilationReport:
    source_gate_count: int
    decomposed_gate_count: int
    compiled_gate_count: int
    inserted_swaps: int
    routed_gates: int
    initial_layout: tuple
    final_layout: tuple
    layout_restored: bool
    equivalence: str
    warnings: tuple

    def as_dict(self):
        return {
            "source_gate_count": self.source_gate_count,
            "decomposed_gate_count": self.decomposed_gate_count,
            "compiled_gate_count": self.compiled_gate_count,
            "inserted_swaps": self.inserted_swaps,
            "routed_gates": self.routed_gates,
            "initial_layout": list(self.initial_layout),
            "final_layout": list(self.final_layout),
            "layout_restored": self.layout_restored,
            "equivalence": self.equivalence,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class TargetCompilationResult:
    circuit: Circuit
    report: TargetCompilationReport

    @property
    def logical_to_physical(self):
        return self.report.final_layout


def _decompose_gate(name, targets, params, native_gates, operation_index, depth=0):
    """Expand one operation into the explicitly declared native gate set."""
    native = set(native_gates)
    if name in native:
        return [GateOperation(name, tuple(targets), tuple(params))]
    if depth >= 12:
        raise ValueError(
            "operation {} gate '{}' exceeded the decomposition depth limit".format(
                operation_index, name
            )
        )

    q = targets[0] if targets else None
    specs = None
    if name == "x" and "rx" in native:
        specs = [("rx", (q,), (math.pi,))]
    elif name == "x" and {"rz", "ry"}.issubset(native):
        specs = [("rx", (q,), (math.pi,))]
    elif name == "y" and "ry" in native:
        specs = [("ry", (q,), (math.pi,))]
    elif name == "y" and {"rz", "rx"}.issubset(native):
        specs = [("ry", (q,), (math.pi,))]
    elif name == "z" and "rz" in native:
        specs = [("rz", (q,), (math.pi,))]
    elif name == "z" and {"rx", "ry"}.issubset(native):
        specs = [("rz", (q,), (math.pi,))]
    elif name == "s" and ("rz" in native or {"rx", "ry"}.issubset(native)):
        specs = [("rz", (q,), (math.pi / 2.0,))]
    elif name == "t" and ("rz" in native or {"rx", "ry"}.issubset(native)):
        specs = [("rz", (q,), (math.pi / 4.0,))]
    elif name == "h" and {"rz", "ry"}.issubset(native):
        specs = [("rz", (q,), (math.pi,)), ("ry", (q,), (math.pi / 2.0,))]
    elif name == "h" and {"rz", "rx"}.issubset(native):
        specs = [
            ("rz", (q,), (-math.pi / 2.0,)),
            ("rx", (q,), (math.pi / 2.0,)),
            ("rz", (q,), (math.pi / 2.0,)),
            ("rx", (q,), (math.pi,)),
        ]
    elif name == "rx" and {"rz", "ry"}.issubset(native):
        specs = [
            ("rz", (q,), (math.pi / 2.0,)),
            ("ry", (q,), params),
            ("rz", (q,), (-math.pi / 2.0,)),
        ]
    elif name == "ry" and {"rz", "rx"}.issubset(native):
        specs = [
            ("rz", (q,), (-math.pi / 2.0,)),
            ("rx", (q,), params),
            ("rz", (q,), (math.pi / 2.0,)),
        ]
    elif name == "rz" and {"rx", "ry"}.issubset(native):
        specs = [
            ("rx", (q,), (-math.pi / 2.0,)),
            ("ry", (q,), params),
            ("rx", (q,), (math.pi / 2.0,)),
        ]
    elif name == "cx" and "cz" in native and (
            "h" in native or {"rz", "ry"}.issubset(native)
            or {"rz", "rx"}.issubset(native)):
        _, target = targets
        specs = [("h", (target,), ()), ("cz", targets, ()), ("h", (target,), ())]
    elif name == "cz" and "cx" in native and (
            "h" in native or {"rz", "ry"}.issubset(native)
            or {"rz", "rx"}.issubset(native)):
        _, target = targets
        specs = [("h", (target,), ()), ("cx", targets, ()), ("h", (target,), ())]
    elif name == "swap" and (
            "cx" in native or ("cz" in native and (
                "h" in native or {"rz", "ry"}.issubset(native)
                or {"rz", "rx"}.issubset(native)))):
        first, second = targets
        specs = [
            ("cx", (first, second), ()),
            ("cx", (second, first), ()),
            ("cx", (first, second), ()),
        ]

    if specs is None:
        raise ValueError(
            "operation {} gate '{}' cannot be decomposed into target native gates".format(
                operation_index, name
            )
        )

    expanded = []
    for child_name, child_targets, child_params in specs:
        expanded.extend(_decompose_gate(
            child_name, child_targets, child_params, native_gates,
            operation_index, depth + 1,
        ))
    return expanded


def _normalize_layout(layout, logical_qubits, physical_qubits):
    if layout is None:
        return tuple(range(logical_qubits))
    if not isinstance(layout, (tuple, list)):
        raise TypeError("initial_layout must be a tuple or list")
    if len(layout) != logical_qubits:
        raise ValueError("initial_layout must contain one physical index per logical qubit")
    normalized = tuple(layout)
    if any(isinstance(q, bool) or not isinstance(q, int) for q in normalized):
        raise TypeError("initial_layout indices must be integers")
    if any(q < 0 or q >= physical_qubits for q in normalized):
        raise ValueError("initial_layout contains an out-of-range physical qubit")
    if len(set(normalized)) != len(normalized):
        raise ValueError("initial_layout must map logical qubits to distinct physical qubits")
    return normalized


def compile_circuit_for_target(circuit, target, initial_layout=None, restore_layout=True):
    """Translate and route a circuit for an explicit TargetProfile.

    Routing SWAPs are restored immediately by default, preserving the caller's
    initial logical-to-physical placement. With restore_layout=False, routing
    permutations are retained and reported in final_layout; callers must use
    that mapping when interpreting physical output wires.
    """
    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be a Circuit")
    if not isinstance(target, TargetProfile):
        raise TypeError("target must be a TargetProfile")
    if circuit.qubits > target.qubit_count:
        raise ValueError("circuit uses more qubits than the target declares")
    if not isinstance(restore_layout, bool):
        raise TypeError("restore_layout must be a boolean")

    initial = _normalize_layout(initial_layout, circuit.qubits, target.qubit_count)
    layout = list(initial)
    decomposed = []
    for index, operation in enumerate(circuit.operations):
        expanded = _decompose_gate(
            operation.name, operation.targets, operation.params,
            target.native_gates, index,
        )
        decomposed.extend((index, gate) for gate in expanded)

    graph = {index: set() for index in range(target.qubit_count)}
    for first, second in target.connectivity:
        graph[first].add(second)
        graph[second].add(first)

    def shortest_path(start, goal):
        queue = [start]
        parent = {start: None}
        for current in queue:
            if current == goal:
                break
            for neighbor in sorted(graph[current]):
                if neighbor not in parent:
                    parent[neighbor] = current
                    queue.append(neighbor)
        if goal not in parent:
            raise ValueError(
                "no declared connectivity path between physical qubits {} and {}".format(
                    start, goal
                )
            )
        path = []
        current = goal
        while current is not None:
            path.append(current)
            current = parent[current]
        return list(reversed(path))

    compiled = Circuit(target.qubit_count)
    inserted_swaps = routed_gates = 0
    warnings = []

    def append_native(operation):
        compiled.operations.append(operation)

    def append_h(physical, source_index):
        for gate in _decompose_gate("h", (physical,), (), target.native_gates, source_index):
            append_native(gate)

    def append_adjacent(operation, source_index):
        if operation.name == "cx" and target.directed_connectivity:
            first, second = operation.targets
            allowed = set(target.directed_connectivity)
            if (first, second) not in allowed:
                if (second, first) not in allowed:
                    raise ValueError(
                        "operation {} CX uses a coupler with no declared supported direction".format(
                            source_index
                        )
                    )
                append_h(first, source_index)
                append_h(second, source_index)
                append_native(GateOperation("cx", (second, first), ()))
                append_h(first, source_index)
                append_h(second, source_index)
                return
        append_native(operation)

    def emit_swap(first, second, source_index):
        swap_ops = _decompose_gate(
            "swap", (first, second), (), target.native_gates, source_index
        )
        for swap_op in swap_ops:
            append_adjacent(swap_op, source_index)

    def move_logical(first_logical, path, source_index):
        nonlocal inserted_swaps
        forward = list(zip(path[:-2], path[1:-1]))
        for physical_a, physical_b in forward:
            emit_swap(physical_a, physical_b, source_index)
            inserted_swaps += 1
            for logical, physical in enumerate(layout):
                if physical == physical_a:
                    layout[logical] = physical_b
                elif physical == physical_b:
                    layout[logical] = physical_a
        return forward

    for source_index, operation in decomposed:
        if len(operation.targets) == 1:
            logical = operation.targets[0]
            append_native(GateOperation(
                operation.name, (layout[logical],), operation.params
            ))
            continue

        first_logical, second_logical = operation.targets
        physical_first = layout[first_logical]
        physical_second = layout[second_logical]

        if not target.connectivity:
            append_native(GateOperation(
                operation.name, (physical_first, physical_second), operation.params
            ))
            warnings.append(
                "No connectivity map declared; two-qubit placement was not routed or validated."
            )
            continue

        path = shortest_path(physical_first, physical_second)
        if len(path) == 2:
            append_adjacent(GateOperation(
                operation.name, (physical_first, physical_second), operation.params
            ), source_index)
            continue

        routed_gates += 1
        if operation.name == "swap" and "swap" in target.native_gates:
            forward = list(zip(path[:-1], path[1:]))
            sequence = forward + list(reversed(forward[:-1]))
            for physical_a, physical_b in sequence:
                emit_swap(physical_a, physical_b, source_index)
            inserted_swaps += max(0, len(sequence) - 1)
            continue

        forward = move_logical(first_logical, path, source_index)
        routed_first = layout[first_logical]
        routed_second = layout[second_logical]
        append_adjacent(GateOperation(
            operation.name, (routed_first, routed_second), operation.params
        ), source_index)
        if restore_layout:
            for physical_a, physical_b in reversed(forward):
                emit_swap(physical_a, physical_b, source_index)
                inserted_swaps += 1
                for logical, physical in enumerate(layout):
                    if physical == physical_a:
                        layout[logical] = physical_b
                    elif physical == physical_b:
                        layout[logical] = physical_a

    return TargetCompilationResult(
        compiled,
        TargetCompilationReport(
            len(circuit.operations), len(decomposed), len(compiled.operations),
            inserted_swaps, routed_gates, initial, tuple(layout), restore_layout,
            "unitary equivalence up to global phase", tuple(dict.fromkeys(warnings)),
        ),
    )
