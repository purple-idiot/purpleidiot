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
            # Controlled phase diag(1, 1, 1, exp(i*angle)).
            circuit.rz(control, angle / 2).rz(target, angle / 2)
            circuit.cx(control, target).rz(target, -angle / 2)
            circuit.cx(control, target)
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



def _append_phase_oracle(circuit, marked_states):
    """Append a diagonal phase oracle using a Walsh parity decomposition.

    The empty Walsh term is a global phase and is intentionally omitted.
    """
    qubits = circuit.qubits
    size = 1 << qubits
    coefficients = [0.0] * size
    for state in marked_states:
        coefficients[state] = 1.0

    # In-place Walsh-Hadamard transform of the Boolean marking function.
    width = 1
    while width < size:
        for start in range(0, size, width * 2):
            for offset in range(width):
                left = coefficients[start + offset]
                right = coefficients[start + offset + width]
                coefficients[start + offset] = left + right
                coefficients[start + offset + width] = left - right
        width *= 2

    for mask in range(1, size):
        coefficient = coefficients[mask] / size
        if abs(coefficient) < 1e-15:
            continue
        pivot = (mask & -mask).bit_length() - 1
        controls = [q for q in range(qubits) if mask & (1 << q) and q != pivot]
        for control in controls:
            circuit.cx(control, pivot)
        circuit.rz(pivot, -2.0 * 3.141592653589793 * coefficient)
        for control in reversed(controls):
            circuit.cx(control, pivot)


def grover_search(qubits, marked_states, iterations=None):
    """Build Grover amplitude amplification for caller-supplied basis indices.

    marked_states contains integer computational-basis indices using the
    library's least-significant-bit qubit convention. The phase oracle is
    synthesized from that explicit set; no problem-specific oracle is guessed.
    The Walsh parity decomposition is exponential in qubit count, so this
    reference builder is intentionally limited to ten qubits.
    """
    import math

    if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
        raise ValueError("qubits must be a positive integer")
    if qubits > 10:
        raise ValueError("Grover reference construction is limited to ten qubits")
    if isinstance(marked_states, (str, bytes)):
        raise TypeError("marked_states must be an iterable of basis indices")
    try:
        supplied = tuple(marked_states)
    except TypeError:
        raise TypeError("marked_states must be an iterable of basis indices")
    if not supplied:
        raise ValueError("marked_states must not be empty")

    size = 1 << qubits
    for state in supplied:
        if isinstance(state, bool) or not isinstance(state, int):
            raise TypeError("marked state indices must be integers")
        if state < 0 or state >= size:
            raise ValueError("marked state index is outside the search space")
    if len(set(supplied)) != len(supplied):
        raise ValueError("marked_states must not contain duplicates")
    marked = tuple(sorted(supplied))

    if iterations is None:
        if len(marked) == size:
            rounds = 0
        else:
            angle = math.asin(math.sqrt(len(marked) / size))
            rounds = max(0, int(round(math.pi / (4.0 * angle) - 0.5)))
    else:
        if isinstance(iterations, bool) or not isinstance(iterations, int):
            raise TypeError("iterations must be a non-negative integer")
        if iterations < 0:
            raise ValueError("iterations must be a non-negative integer")
        rounds = iterations

    circuit = Circuit(qubits)
    for qubit in range(qubits):
        circuit.h(qubit)

    for _ in range(rounds):
        _append_phase_oracle(circuit, marked)
        # H^n, a phase flip on |0...0>, H^n is diffusion up to global phase.
        for qubit in range(qubits):
            circuit.h(qubit)
        _append_phase_oracle(circuit, (0,))
        for qubit in range(qubits):
            circuit.h(qubit)

    return circuit



def quantum_phase_estimation(precision_qubits, eigenphase):
    """Build QPE for the RZ eigenstate |1> with eigenvalue exp(2πi*eigenphase).

    The phase register uses qubits 0..precision_qubits-1 (qubit 0 is
    least-significant); the eigenstate ancilla is the final qubit and is
    prepared as |1>. Controlled powers of RZ(4π*eigenphase) are decomposed
    into RZ and CX gates, followed by the inverse QFT on the phase register.

    eigenphase is the unitary's parameter, not a measured result. This
    reference builder demonstrates QPE with an explicitly parameterized
    eigenunitary; it does not select a backend or infer hardware behavior.
    """
    import math

    if (isinstance(precision_qubits, bool)
            or not isinstance(precision_qubits, int)
            or precision_qubits < 1):
        raise ValueError("precision_qubits must be a positive integer")
    if precision_qubits > 20:
        raise ValueError("QPE reference construction is limited to twenty precision qubits")
    if (isinstance(eigenphase, bool)
            or not isinstance(eigenphase, (int, float))
            or not math.isfinite(eigenphase)
            or not 0.0 <= eigenphase < 1.0):
        raise ValueError("eigenphase must be finite and in the interval [0, 1)")

    target = precision_qubits
    circuit = Circuit(precision_qubits + 1)
    circuit.x(target)
    for control in range(precision_qubits):
        circuit.h(control)

    # Controlled-U^(2^control), where U=RZ(4π*eigenphase) and
    # U|1> = exp(2πi*eigenphase)|1>. CRZ(theta) uses two CX gates.
    for control in range(precision_qubits):
        theta = 4.0 * math.pi * float(eigenphase) * (1 << control)
        circuit.rz(target, theta / 2.0)
        circuit.cx(control, target)
        circuit.rz(target, -theta / 2.0)
        circuit.cx(control, target)

    inverse_qft = quantum_fourier_transform(
        precision_qubits, inverse=True, swaps=True
    )
    circuit.operations.extend(inverse_qft.operations)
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
