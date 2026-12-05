"""Small repetition-code helpers for bit-flip error detection and correction."""
import math
from dataclasses import dataclass

from .circuit import Circuit


@dataclass(frozen=True)
class SyndromeReport:
    probabilities: dict
    most_likely: tuple
    correction_qubit: int


class BitFlipRepetitionCode:
    """Three-qubit repetition code for idealized single bit-flip errors.

    This helper analyzes a supplied state vector; it does not model noisy
    syndrome ancillas, measurement back-action, repeated rounds or fault
    tolerance.
    """
    DATA_QUBITS = (0, 1, 2)

    @staticmethod
    def encode(circuit, logical_qubit=0, ancillas=(1, 2)):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if len(ancillas) != 2 or len({logical_qubit, *ancillas}) != 3:
            raise ValueError("repetition encoding requires three distinct qubits")
        targets = (logical_qubit,) + tuple(ancillas)
        for target in targets:
            if isinstance(target, bool) or not isinstance(target, int) or not 0 <= target < circuit.qubits:
                raise ValueError("encoding qubit index is outside the circuit")
        circuit.cnot(logical_qubit, ancillas[0])
        circuit.cnot(logical_qubit, ancillas[1])
        return circuit

    @staticmethod
    def _validate_state(statevector, data_qubits):
        state = tuple(complex(value) for value in statevector)
        if not state or len(state) & (len(state) - 1):
            raise ValueError("statevector length must be a power of two")
        norm = sum(abs(value) ** 2 for value in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
            raise ValueError("statevector must be normalized")
        if len(data_qubits) != 3 or len(set(data_qubits)) != 3:
            raise ValueError("exactly three distinct data qubits are required")
        qubits = int(math.log2(len(state)))
        if any(isinstance(q, bool) or not isinstance(q, int) or not 0 <= q < qubits for q in data_qubits):
            raise ValueError("data qubit index is outside the statevector")
        return state

    def syndrome_distribution(self, statevector, data_qubits=(0, 1, 2)):
        state = self._validate_state(statevector, data_qubits)
        first, middle, last = data_qubits
        probabilities = {}
        for basis, amplitude in enumerate(state):
            probability = abs(amplitude) ** 2
            if probability <= 1e-15:
                continue
            b0 = 1 if basis & (1 << first) else 0
            b1 = 1 if basis & (1 << middle) else 0
            b2 = 1 if basis & (1 << last) else 0
            syndrome = (b0 ^ b1, b1 ^ b2)
            probabilities[syndrome] = probabilities.get(syndrome, 0.0) + probability
        return probabilities

    @staticmethod
    def correction_qubit(syndrome):
        mapping = {(0, 0): None, (1, 0): 0, (1, 1): 1, (0, 1): 2}
        key = tuple(syndrome)
        if key not in mapping:
            raise ValueError("syndrome must be a two-bit tuple")
        return mapping[key]

    def analyze(self, statevector, data_qubits=(0, 1, 2)):
        probabilities = self.syndrome_distribution(statevector, data_qubits)
        syndrome = max(probabilities, key=probabilities.get)
        local_qubit = self.correction_qubit(syndrome)
        correction = data_qubits[local_qubit] if local_qubit is not None else None
        return SyndromeReport(probabilities, syndrome, correction)

    def correct(self, statevector, syndrome, data_qubits=(0, 1, 2)):
        state = list(self._validate_state(statevector, data_qubits))
        local_qubit = self.correction_qubit(syndrome)
        if local_qubit is None:
            return tuple(state)
        mask = 1 << data_qubits[local_qubit]
        for index in range(len(state)):
            other = index ^ mask
            if index < other:
                state[index], state[other] = state[other], state[index]
        return tuple(state)


class PhaseFlipRepetitionCode:
    """Three-qubit phase-flip repetition code via Hadamard conjugation."""
    def __init__(self):
        self._bit_flip = BitFlipRepetitionCode()

    def encode(self, circuit, logical_qubit=0, ancillas=(1, 2)):
        self._bit_flip.encode(circuit, logical_qubit, ancillas)
        for qubit in (logical_qubit,) + tuple(ancillas):
            circuit.h(qubit)
        return circuit

    @staticmethod
    def _to_bitflip_basis(statevector, data_qubits):
        from .simulator import StateVectorSimulator
        state = list(BitFlipRepetitionCode._validate_state(statevector, data_qubits))
        for qubit in data_qubits:
            StateVectorSimulator._apply_single(
                state, qubit, StateVectorSimulator._single_matrix("h", ())
            )
        return state

    def syndrome_distribution(self, statevector, data_qubits=(0, 1, 2)):
        transformed = self._to_bitflip_basis(statevector, data_qubits)
        return self._bit_flip.syndrome_distribution(transformed, data_qubits)

    def analyze(self, statevector, data_qubits=(0, 1, 2)):
        probabilities = self.syndrome_distribution(statevector, data_qubits)
        syndrome = max(probabilities, key=probabilities.get)
        local_qubit = self._bit_flip.correction_qubit(syndrome)
        correction = data_qubits[local_qubit] if local_qubit is not None else None
        return SyndromeReport(probabilities, syndrome, correction)

    def correct(self, statevector, syndrome, data_qubits=(0, 1, 2)):
        from .simulator import StateVectorSimulator
        transformed = self._to_bitflip_basis(statevector, data_qubits)
        corrected = list(self._bit_flip.correct(transformed, syndrome, data_qubits))
        for qubit in data_qubits:
            StateVectorSimulator._apply_single(
                corrected, qubit, StateVectorSimulator._single_matrix("h", ())
            )
        return tuple(corrected)
