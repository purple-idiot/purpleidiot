"""Quantum-state metrics for Bloch vectors, fidelity and entanglement."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class BlochVector:
    x: float
    y: float
    z: float

    @property
    def radius(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)


def _normalized_state(statevector):
    state = tuple(complex(value) for value in statevector)
    if not state:
        raise ValueError("statevector must not be empty")
    norm = sum(abs(value) ** 2 for value in state)
    if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
        raise ValueError("statevector must be normalized")
    if len(state) & (len(state) - 1):
        raise ValueError("statevector length must be a power of two")
    return state


def bloch_vector(statevector):
    """Return the Bloch coordinates for a normalized one-qubit pure state."""
    state = _normalized_state(statevector)
    if len(state) != 2:
        raise ValueError("Bloch vector requires exactly one qubit")
    alpha, beta = state
    coherence = alpha.conjugate() * beta
    return BlochVector(
        2.0 * coherence.real,
        2.0 * coherence.imag,
        abs(alpha) ** 2 - abs(beta) ** 2,
    )


def density_bloch_vector(density_matrix):
    """Return Bloch coordinates from a normalized 2x2 density matrix."""
    if len(density_matrix) != 2 or any(len(row) != 2 for row in density_matrix):
        raise ValueError("density Bloch vector requires a 2x2 matrix")
    trace = density_matrix[0][0] + density_matrix[1][1]
    if not math.isclose(complex(trace).real, 1.0, rel_tol=1e-7, abs_tol=1e-7):
        raise ValueError("density matrix must have unit trace")
    coherence = complex(density_matrix[0][1])
    return BlochVector(
        2.0 * coherence.real,
        -2.0 * coherence.imag,
        (complex(density_matrix[0][0]).real - complex(density_matrix[1][1]).real),
    )


def state_fidelity(first, second):
    """Squared overlap fidelity for two normalized pure state vectors."""
    a, b = _normalized_state(first), _normalized_state(second)
    if len(a) != len(b):
        raise ValueError("statevectors must have equal dimensions")
    overlap = sum(left.conjugate() * right for left, right in zip(a, b))
    return min(1.0, max(0.0, float(abs(overlap) ** 2)))


def entanglement_entropy(statevector, qubit=0):
    """Von Neumann entropy (bits) of one qubit reduced from a pure state."""
    state = _normalized_state(statevector)
    qubits = int(math.log2(len(state)))
    if qubits < 2:
        raise ValueError("entanglement entropy requires at least two qubits")
    if isinstance(qubit, bool) or not isinstance(qubit, int) or not 0 <= qubit < qubits:
        raise ValueError("qubit index is outside this state")
    mask = 1 << qubit
    p0 = p1 = 0.0
    coherence = 0j
    for basis, amplitude in enumerate(state):
        if basis & mask:
            p1 += abs(amplitude) ** 2
        else:
            p0 += abs(amplitude) ** 2
            coherence += amplitude * state[basis | mask].conjugate()
    discriminant = math.sqrt(max(0.0, (p0 - p1) ** 2 + 4.0 * abs(coherence) ** 2))
    eigenvalues = ((1.0 + discriminant) / 2.0, (1.0 - discriminant) / 2.0)
    entropy = 0.0
    for value in eigenvalues:
        if value > 1e-15:
            entropy -= value * math.log(value, 2)
    return entropy
