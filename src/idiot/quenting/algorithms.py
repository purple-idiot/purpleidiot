"""Versioned, backend-neutral reference algorithms for Quenting.

Qubit 0 is the least-significant bit, matching Circuit and StateVectorSimulator.
"""
from dataclasses import dataclass

from .circuit import Circuit, GateOperation

ALGORITHM_LIBRARY_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class AlgorithmResourceEstimate:
    """Structural resource counts; excludes runtime and physical error estimates."""

    algorithm: str
    schema_version: int
    qubits: int
    gate_count: int
    two_qubit_gate_count: int
    depth: int
    operation_counts: tuple


def quantum_fourier_transform(qubits, inverse=False, swaps=True):
    """Build an exact QFT circuit from the supported one- and two-qubit gates.

    The implementation uses controlled-phase decompositions into RZ and CX.
    The optional final bit-reversal swaps may be omitted when a caller accepts
    the bit-reversed output convention. No hardware target is selected.
    """
    if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
        raise ValueError("qubits must be a positive integer")
    if not isinstance(inverse, bool) or not isinstance(swaps, bool):
        raise TypeError("inverse and swaps must be booleans")

    circuit = Circuit(qubits)
    for target in range(qubits - 1, -1, -1):
        circuit.h(target)
        for control in range(target - 1, -1, -1):
            angle = 3.141592653589793 / (2 ** (target - control))
            if inverse:
                angle = -angle
            # Controlled phase diag(1, 1, 1, exp(i*angle)).
            circuit.rz(target, angle).cx(control, target)
            circuit.rz(target, -angle).cx(control, target)
    if swaps:
        for first in range(qubits // 2):
            circuit.swap(first, qubits - first - 1)

    if inverse:
        reversed_operations = []
        for operation in reversed(circuit.operations):
            if operation.name in {"rx", "ry", "rz"}:
                reversed_operations.append(
                    GateOperation(operation.name, operation.targets,
                                  tuple(-value for value in operation.params))
                )
            else:
                reversed_operations.append(operation)
        result = Circuit(qubits)
        result.operations = reversed_operations
        return result
    return circuit


def estimate_algorithm_resources(circuit, algorithm="custom"):
    """Return deterministic circuit-structure counts, not runtime predictions."""
    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be a Circuit")
    if not isinstance(algorithm, str) or not algorithm.strip():
        raise ValueError("algorithm must be a non-empty string")
    counts = circuit.count_ops()
    ordered_counts = tuple(sorted(counts.items()))
    two_qubit = sum(count for name, count in counts.items()
                    if name in {"cx", "cz", "swap"})
    return AlgorithmResourceEstimate(
        algorithm=algorithm.strip(),
        schema_version=ALGORITHM_LIBRARY_SCHEMA_VERSION,
        qubits=circuit.qubits,
        gate_count=len(circuit.operations),
        two_qubit_gate_count=two_qubit,
        depth=circuit.depth,
        operation_counts=ordered_counts,
    )
