"""Matrix-free Pauli Hamiltonian construction and small-system dynamics."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PauliTerm:
    coefficient: float
    operators: tuple


@dataclass(frozen=True)
class PhysicsResult:
    statevector: tuple
    initial_energy: float
    final_energy: float
    norm: float
    duration: float
    steps: int


class Hamiltonian:
    """Hermitian Pauli-sum Hamiltonian with RK4 Schrödinger evolution."""
    _AXES = {"I", "X", "Y", "Z"}

    def __init__(self, qubits):
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("Hamiltonian qubits must be a positive integer")
        self.qubits = qubits
        self.terms = []

    def add_term(self, coefficient, operators):
        if (isinstance(coefficient, bool) or not isinstance(coefficient, (int, float))
                or not math.isfinite(coefficient)):
            raise ValueError("Hamiltonian coefficient must be finite and real")
        if isinstance(operators, dict):
            operators = tuple(operators.items())
        normalized = []
        seen = set()
        for item in operators:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError("Pauli operators must be (qubit, axis) pairs")
            qubit, axis = item
            if isinstance(qubit, bool) or not isinstance(qubit, int) or not 0 <= qubit < self.qubits:
                raise ValueError("Pauli operator references an invalid qubit")
            if qubit in seen:
                raise ValueError("a Pauli term cannot target a qubit more than once")
            if not isinstance(axis, str) or axis.upper() not in self._AXES:
                raise ValueError("Pauli axis must be I, X, Y or Z")
            seen.add(qubit)
            if axis.upper() != "I":
                normalized.append((qubit, axis.upper()))
        self.terms.append(PauliTerm(float(coefficient), tuple(sorted(normalized))))
        return self

    def apply(self, statevector):
        state = tuple(complex(value) for value in statevector)
        dimension = 1 << self.qubits
        if len(state) != dimension:
            raise ValueError("statevector length does not match Hamiltonian qubit count")
        output = [0j] * dimension
        for term in self.terms:
            for basis, amplitude in enumerate(state):
                target = basis
                phase = 1 + 0j
                for qubit, axis in term.operators:
                    bit = bool(basis & (1 << qubit))
                    if axis == "X":
                        target ^= 1 << qubit
                    elif axis == "Y":
                        target ^= 1 << qubit
                        phase *= -1j if bit else 1j
                    elif axis == "Z" and bit:
                        phase = -phase
                output[target] += term.coefficient * phase * amplitude
        return tuple(output)

    def energy(self, statevector):
        state = tuple(complex(value) for value in statevector)
        applied = self.apply(state)
        norm = sum(abs(value) ** 2 for value in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
            raise ValueError("energy expectation requires a normalized statevector")
        expectation = sum(value.conjugate() * applied[index]
                          for index, value in enumerate(state))
        if abs(expectation.imag) > 1e-7:
            raise ArithmeticError("Hermitian Hamiltonian produced a complex expectation")
        return float(expectation.real)

    def evolve(self, statevector, duration, steps=100):
        state = tuple(complex(value) for value in statevector)
        if len(state) != 1 << self.qubits:
            raise ValueError("statevector length does not match Hamiltonian qubit count")
        norm = sum(abs(value) ** 2 for value in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
            raise ValueError("initial statevector must be normalized")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration):
            raise ValueError("duration must be finite")
        if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
            raise ValueError("steps must be a positive integer")
        initial_energy = self.energy(state)
        dt = float(duration) / steps

        def derivative(vector):
            return tuple(-1j * value for value in self.apply(vector))

        for _ in range(steps):
            k1 = derivative(state)
            k2 = derivative(tuple(value + dt * slope / 2 for value, slope in zip(state, k1)))
            k3 = derivative(tuple(value + dt * slope / 2 for value, slope in zip(state, k2)))
            k4 = derivative(tuple(value + dt * slope for value, slope in zip(state, k3)))
            state = tuple(
                value + dt * (a + 2*b + 2*c + d) / 6
                for value, a, b, c, d in zip(state, k1, k2, k3, k4)
            )
        final_norm = math.sqrt(sum(abs(value) ** 2 for value in state))
        if final_norm == 0 or not math.isfinite(final_norm):
            raise ArithmeticError("Hamiltonian evolution produced an invalid state")
        state = tuple(value / final_norm for value in state)
        return PhysicsResult(
            state, initial_energy, self.energy(state), 1.0,
            float(duration), steps,
        )
