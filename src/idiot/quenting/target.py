"""Provider-neutral hardware target profiles and circuit compatibility checks."""
from dataclasses import dataclass


TARGET_PROFILE_SCHEMA_VERSION = "1.0"
SUPPORTED_CIRCUIT_GATES = frozenset({
    "x", "y", "z", "h", "s", "t", "rx", "ry", "rz", "cx", "cz", "swap"
})
TWO_QUBIT_GATES = frozenset({"cx", "cz", "swap"})


@dataclass(frozen=True)
class TargetProfile:
    """Caller-selected target constraints; no vendor or target is selected implicitly."""

    target_id: str
    qubit_count: int
    native_gates: tuple
    connectivity: tuple = ()
    directed_connectivity: tuple = ()
    schema_version: str = TARGET_PROFILE_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != TARGET_PROFILE_SCHEMA_VERSION:
            raise ValueError("unsupported target profile schema version")
        if not isinstance(self.target_id, str) or not self.target_id.strip():
            raise ValueError("target_id must be a non-empty string")
        if isinstance(self.qubit_count, bool) or not isinstance(self.qubit_count, int) or self.qubit_count < 1:
            raise ValueError("qubit_count must be a positive integer")
        if not isinstance(self.native_gates, tuple) or not self.native_gates:
            raise ValueError("native_gates must be a non-empty tuple")
        if any(not isinstance(gate, str) or gate not in SUPPORTED_CIRCUIT_GATES for gate in self.native_gates):
            raise ValueError("native_gates contains an unsupported circuit gate")
        if len(set(self.native_gates)) != len(self.native_gates):
            raise ValueError("native_gates must not contain duplicates")
        for field in ("connectivity", "directed_connectivity"):
            edges = getattr(self, field)
            if not isinstance(edges, tuple):
                raise TypeError("{} must be a tuple".format(field))
            normalized = []
            for edge in edges:
                if not isinstance(edge, tuple) or len(edge) != 2:
                    raise ValueError("{} entries must be two-item tuples".format(field))
                a, b = edge
                if (isinstance(a, bool) or not isinstance(a, int) or
                        isinstance(b, bool) or not isinstance(b, int)):
                    raise TypeError("{} endpoints must be integers".format(field))
                if a < 0 or b < 0 or a >= self.qubit_count or b >= self.qubit_count or a == b:
                    raise ValueError("{} contains an invalid edge".format(field))
                key = (a, b) if field == "directed_connectivity" else tuple(sorted((a, b)))
                if key in normalized:
                    raise ValueError("{} contains duplicate edges".format(field))
                normalized.append(key)
        if self.directed_connectivity and not self.connectivity:
            raise ValueError("directed_connectivity requires connectivity to declare physical couplers")
        undirected = {tuple(sorted(edge)) for edge in self.connectivity}
        if any(tuple(sorted(edge)) not in undirected for edge in self.directed_connectivity):
            raise ValueError("directed_connectivity must be a subset of connectivity")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "target_id": self.target_id,
            "qubit_count": self.qubit_count,
            "native_gates": list(self.native_gates),
            "connectivity": [list(edge) for edge in self.connectivity],
            "directed_connectivity": [list(edge) for edge in self.directed_connectivity],
        }


@dataclass(frozen=True)
class TargetCompatibilityIssue:
    operation_index: int
    gate: str
    targets: tuple
    code: str
    message: str


@dataclass(frozen=True)
class TargetCompatibilityReport:
    target_id: str
    circuit_qubits: int
    compatible: bool
    issues: tuple

    def as_dict(self):
        return {
            "target_id": self.target_id,
            "circuit_qubits": self.circuit_qubits,
            "compatible": self.compatible,
            "issues": [
                {"operation_index": issue.operation_index, "gate": issue.gate,
                 "targets": list(issue.targets), "code": issue.code, "message": issue.message}
                for issue in self.issues
            ],
        }


def validate_circuit_for_target(circuit, target):
    """Report gate-set, width and coupler compatibility without rewriting a circuit."""
    from .circuit import Circuit

    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be a Circuit")
    if not isinstance(target, TargetProfile):
        raise TypeError("target must be a TargetProfile")
    issues = []
    if circuit.qubits > target.qubit_count:
        issues.append(TargetCompatibilityIssue(
            -1, "", (), "qubit_capacity",
            "circuit requires {} qubits but target declares {}".format(
                circuit.qubits, target.qubit_count
            ),
        ))
    couplers = {tuple(sorted(edge)) for edge in target.connectivity}
    directed = set(target.directed_connectivity)
    for index, operation in enumerate(circuit.operations):
        if operation.name not in target.native_gates:
            issues.append(TargetCompatibilityIssue(
                index, operation.name, operation.targets, "non_native_gate",
                "gate is not in the target's declared native gate set",
            ))
        if operation.name in TWO_QUBIT_GATES:
            a, b = operation.targets
            if tuple(sorted((a, b))) not in couplers:
                issues.append(TargetCompatibilityIssue(
                    index, operation.name, operation.targets, "missing_coupler",
                    "two-qubit operation uses a pair absent from target connectivity",
                ))
            elif operation.name == "cx" and directed and (a, b) not in directed:
                issues.append(TargetCompatibilityIssue(
                    index, operation.name, operation.targets, "unsupported_direction",
                    "target does not declare this directed CX orientation",
                ))
    return TargetCompatibilityReport(
        target.target_id, circuit.qubits, not issues, tuple(issues)
    )
