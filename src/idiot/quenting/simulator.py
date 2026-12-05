"""Dependency-free state-vector quantum circuit simulator."""
import math
import random

from .circuit import Circuit
from .models import NoiseModel, SimulationResult


class StateVectorSimulator:
    """Ideal state-vector simulation with optional stochastic Pauli errors.

    Qubit 0 is the least-significant bit in the state index. The implementation
    is exponential in qubit count and intended for small circuits and teaching,
    not large-scale quantum workloads.
    """
    def __init__(self, max_qubits=20):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        self.max_qubits = max_qubits

    @staticmethod
    def _single_matrix(name, params):
        if name == "x": return ((0, 1), (1, 0))
        if name == "y": return ((0, -1j), (1j, 0))
        if name == "z": return ((1, 0), (0, -1))
        if name == "h":
            v = 1 / math.sqrt(2)
            return ((v, v), (v, -v))
        if name == "s": return ((1, 0), (0, 1j))
        if name == "t": return ((1, 0), (0, complex(math.cos(math.pi/4), math.sin(math.pi/4))))
        theta = params[0]
        c, s = math.cos(theta/2), math.sin(theta/2)
        if name == "rx": return ((c, -1j*s), (-1j*s, c))
        if name == "ry": return ((c, -s), (s, c))
        if name == "rz":
            return ((complex(math.cos(-theta/2), math.sin(-theta/2)), 0),
                    (0, complex(math.cos(theta/2), math.sin(theta/2))))
        raise ValueError("unsupported gate: {}".format(name))

    @staticmethod
    def _apply_single(state, qubit, matrix):
        mask = 1 << qubit
        for base in range(len(state)):
            if base & mask:
                continue
            other = base | mask
            a, b = state[base], state[other]
            state[base] = matrix[0][0] * a + matrix[0][1] * b
            state[other] = matrix[1][0] * a + matrix[1][1] * b

    @staticmethod
    def _apply_controlled(state, control, target, name):
        c_mask, t_mask = 1 << control, 1 << target
        for index in range(len(state)):
            if index & c_mask and not index & t_mask:
                other = index | t_mask
                if name == "cx":
                    state[index], state[other] = state[other], state[index]
                else:
                    state[other] = -state[other]

    @staticmethod
    def _apply_swap(state, first, second):
        first_mask, second_mask = 1 << first, 1 << second
        for index in range(len(state)):
            first_bit, second_bit = bool(index & first_mask), bool(index & second_mask)
            if first_bit != second_bit:
                other = index ^ first_mask ^ second_mask
                if index < other:
                    state[index], state[other] = state[other], state[index]

    def statevector(self, circuit, noise=None, seed=None):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.max_qubits:
            raise ValueError("circuit exceeds simulator max_qubits={}".format(self.max_qubits))
        if noise is not None and not isinstance(noise, NoiseModel):
            raise TypeError("noise must be a NoiseModel")
        rng = random.Random(seed)
        state = [0j] * (1 << circuit.qubits)
        state[0] = 1 + 0j
        noise = noise or NoiseModel()
        for operation in circuit.operations:
            if operation.name in Circuit._SINGLE:
                q = operation.targets[0]
                self._apply_single(state, q, self._single_matrix(operation.name, operation.params))
                if noise.bit_flip and rng.random() < noise.bit_flip:
                    self._apply_single(state, q, self._single_matrix("x", ()))
                if noise.phase_flip and rng.random() < noise.phase_flip:
                    self._apply_single(state, q, self._single_matrix("z", ()))
            elif operation.name in Circuit._CONTROLLED:
                self._apply_controlled(state, operation.targets[0], operation.targets[1], operation.name)
                if noise.bit_flip and rng.random() < noise.bit_flip:
                    self._apply_single(state, operation.targets[1], self._single_matrix("x", ()))
            elif operation.name == "swap":
                self._apply_swap(state, operation.targets[0], operation.targets[1])
            else:
                raise ValueError("unsupported operation: {}".format(operation.name))
        norm = sum(abs(amplitude) ** 2 for amplitude in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-9, abs_tol=1e-9):
            raise ArithmeticError("simulated state lost normalization")
        return tuple(state)

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        if (isinstance(readout_error, bool) or not isinstance(readout_error, (int, float))
                or not math.isfinite(readout_error) or not 0.0 <= readout_error <= 1.0):
            raise ValueError("readout_error must be finite and between 0 and 1")
        state = self.statevector(circuit, noise=noise, seed=seed)
        probabilities = [abs(amplitude) ** 2 for amplitude in state]
        rng = random.Random(seed)
        cumulative, total = [], 0.0
        for probability in probabilities:
            total += probability
            cumulative.append(total)
        counts = {}
        for _ in range(shots):
            sample = rng.random()
            index = next((i for i, bound in enumerate(cumulative) if sample <= bound), len(cumulative)-1)
            bits = list(format(index, "0{}b".format(circuit.qubits)))
            if readout_error:
                for position in range(len(bits)):
                    if rng.random() < readout_error:
                        bits[position] = "1" if bits[position] == "0" else "0"
            bitstring = "".join(bits)
            counts[bitstring] = counts.get(bitstring, 0) + 1
        observed = {key: value / shots for key, value in counts.items()}
        return SimulationResult(circuit.qubits, shots, counts, observed, state, seed)
