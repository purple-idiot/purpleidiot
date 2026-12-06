"""Dependency-free sparse state-vector circuit simulator."""
import math
import random
from dataclasses import dataclass

from .circuit import Circuit
from .models import NoiseModel
from .simulator import StateVectorSimulator


@dataclass(frozen=True)
class SparseSimulationResult:
    """Shot-sampled result retaining sparse basis-index/amplitude pairs."""
    qubit_count: int
    shots: int
    counts: dict
    probabilities: dict
    sparse_state: tuple
    seed: object = None

    def amplitude(self, basis_index):
        return dict(self.sparse_state).get(basis_index, 0j)

    @property
    def support_size(self):
        return len(self.sparse_state)


class SparseStateVectorSimulator:
    """Exact sparse evolution; no implicit truncation or amplitude thresholding.

    Qubit zero is the least-significant bit, matching the dense simulator.
    Sparse support can still grow exponentially for highly superposed circuits.
    """
    def __init__(self, max_qubits=30):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        self.max_qubits = max_qubits

    @staticmethod
    def _apply_single(state, qubit, matrix):
        mask = 1 << qubit
        bases = {index & ~mask for index in state}
        updated = {}
        for base in bases:
            a, b = state.get(base, 0j), state.get(base | mask, 0j)
            first = matrix[0][0] * a + matrix[0][1] * b
            second = matrix[1][0] * a + matrix[1][1] * b
            if first != 0j:
                updated[base] = first
            if second != 0j:
                updated[base | mask] = second
        state.clear()
        state.update(updated)

    @staticmethod
    def _apply_operation(state, operation):
        if operation.name in Circuit._SINGLE:
            matrix = StateVectorSimulator._single_matrix(operation.name, operation.params)
            SparseStateVectorSimulator._apply_single(state, operation.targets[0], matrix)
        elif operation.name == "cx":
            control, target = operation.targets
            cm, tm = 1 << control, 1 << target
            original = tuple(state.items())
            state.clear()
            for index, amplitude in original:
                mapped = index ^ tm if index & cm else index
                state[mapped] = amplitude
        elif operation.name == "cz":
            control, target = operation.targets
            cm, tm = 1 << control, 1 << target
            for index in tuple(state):
                if index & cm and index & tm:
                    state[index] = -state[index]
        elif operation.name == "swap":
            first, second = operation.targets
            fm, sm = 1 << first, 1 << second
            original = tuple(state.items())
            state.clear()
            for index, amplitude in original:
                if bool(index & fm) != bool(index & sm):
                    index ^= fm | sm
                state[index] = amplitude
        else:
            raise ValueError("unsupported operation: {}".format(operation.name))

    def state(self, circuit, noise=None, seed=None):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.max_qubits:
            raise ValueError("circuit exceeds sparse simulator max_qubits={}".format(self.max_qubits))
        if noise is not None and not isinstance(noise, NoiseModel):
            raise TypeError("noise must be a NoiseModel")
        rng = random.Random(seed)
        amplitudes = {0: 1 + 0j}
        noise = noise or NoiseModel()
        for operation in circuit.operations:
            self._apply_operation(amplitudes, operation)
            for qubit in operation.targets:
                if noise.bit_flip and rng.random() < noise.bit_flip:
                    self._apply_single(amplitudes, qubit, StateVectorSimulator._single_matrix("x", ()))
                if noise.phase_flip and rng.random() < noise.phase_flip:
                    self._apply_single(amplitudes, qubit, StateVectorSimulator._single_matrix("z", ()))
        norm = sum(abs(value) ** 2 for value in amplitudes.values())
        if not math.isclose(norm, 1.0, rel_tol=1e-9, abs_tol=1e-9):
            raise ArithmeticError("simulated sparse state lost normalization")
        return amplitudes

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        if (isinstance(readout_error, bool) or not isinstance(readout_error, (int, float))
                or not math.isfinite(readout_error) or not 0.0 <= readout_error <= 1.0):
            raise ValueError("readout_error must be finite and between 0 and 1")
        amplitudes = self.state(circuit, noise=noise, seed=seed)
        support = sorted(amplitudes)
        cumulative, total = [], 0.0
        for index in support:
            total += abs(amplitudes[index]) ** 2
            cumulative.append(total)
        if not math.isclose(total, 1.0, rel_tol=1e-9, abs_tol=1e-9):
            raise ArithmeticError("sparse measurement probabilities are not normalized")
        rng = random.Random(seed)
        counts = {}
        for _ in range(shots):
            sample = rng.random()
            position = next((i for i, bound in enumerate(cumulative) if sample <= bound),
                            len(cumulative) - 1)
            bits = list(format(support[position], "0{}b".format(circuit.qubits)))
            if readout_error:
                for bit in range(len(bits)):
                    if rng.random() < readout_error:
                        bits[bit] = "1" if bits[bit] == "0" else "0"
            bitstring = "".join(bits)
            counts[bitstring] = counts.get(bitstring, 0) + 1
        observed = {key: value / shots for key, value in counts.items()}
        return SparseSimulationResult(circuit.qubits, shots, counts, observed,
                                      tuple(sorted(amplitudes.items())), seed)
