"""Small-system density-matrix simulator with local Kraus noise channels."""
import math
import random

from .circuit import Circuit
from .models import DensityMatrixResult, DensityNoiseModel
from .simulator import StateVectorSimulator


class DensityMatrixSimulator:
    """Density-operator evolution for small noisy quantum circuits.

    This exact dense implementation scales as O(4**n) memory and is capped at
    five qubits by default. It is useful for validating simple channel models,
    not for large-scale device simulation.
    """
    def __init__(self, max_qubits=5):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        self.max_qubits = max_qubits

    @staticmethod
    def _apply_vector(vector, operation):
        if operation.name in Circuit._SINGLE:
            StateVectorSimulator._apply_single(
                vector, operation.targets[0],
                StateVectorSimulator._single_matrix(operation.name, operation.params),
            )
        elif operation.name in Circuit._CONTROLLED:
            StateVectorSimulator._apply_controlled(
                vector, operation.targets[0], operation.targets[1], operation.name
            )
        elif operation.name == "swap":
            StateVectorSimulator._apply_swap(vector, operation.targets[0], operation.targets[1])
        else:
            raise ValueError("unsupported operation: {}".format(operation.name))

    @classmethod
    def _unitary_evolution(cls, density, operation):
        size = len(density)
        left = [[0j] * size for _ in range(size)]
        for column in range(size):
            vector = [density[row][column] for row in range(size)]
            cls._apply_vector(vector, operation)
            for row, value in enumerate(vector):
                left[row][column] = value
        result = [[0j] * size for _ in range(size)]
        for row in range(size):
            vector = [left[row][column].conjugate() for column in range(size)]
            cls._apply_vector(vector, operation)
            for column, value in enumerate(vector):
                result[row][column] = value.conjugate()
        return result

    @staticmethod
    def _apply_kraus(density, qubit, operators):
        size = len(density)
        mask = 1 << qubit
        result = [[0j] * size for _ in range(size)]
        for operator in operators:
            left = [[0j] * size for _ in range(size)]
            for column in range(size):
                vector = [density[row][column] for row in range(size)]
                for base in range(size):
                    if base & mask:
                        continue
                    other = base | mask
                    a, b = vector[base], vector[other]
                    vector[base] = operator[0][0] * a + operator[0][1] * b
                    vector[other] = operator[1][0] * a + operator[1][1] * b
                for row, value in enumerate(vector):
                    left[row][column] = value
            for row in range(size):
                vector = [left[row][column].conjugate() for column in range(size)]
                for base in range(size):
                    if base & mask:
                        continue
                    other = base | mask
                    a, b = vector[base], vector[other]
                    vector[base] = operator[0][0] * a + operator[0][1] * b
                    vector[other] = operator[1][0] * a + operator[1][1] * b
                for column, value in enumerate(vector):
                    result[row][column] += value.conjugate()
        return result

    @staticmethod
    def _channels(density, qubit, noise):
        if noise.amplitude_damping:
            gamma = noise.amplitude_damping
            k0 = ((1, 0), (0, math.sqrt(1.0 - gamma)))
            k1 = ((0, math.sqrt(gamma)), (0, 0))
            density = DensityMatrixSimulator._apply_kraus(density, qubit, (k0, k1))
        if noise.phase_damping:
            probability = noise.phase_damping
            identity = ((math.sqrt(1.0 - probability), 0),
                        (0, math.sqrt(1.0 - probability)))
            k0 = ((math.sqrt(probability), 0), (0, 0))
            k1 = ((0, 0), (0, math.sqrt(probability)))
            density = DensityMatrixSimulator._apply_kraus(
                density, qubit, (identity, k0, k1)
            )
        if noise.depolarizing:
            probability = noise.depolarizing
            scale = math.sqrt(probability / 3.0)
            identity = ((math.sqrt(1.0 - probability), 0),
                        (0, math.sqrt(1.0 - probability)))
            x = ((0, scale), (scale, 0))
            y = ((0, -1j * scale), (1j * scale, 0))
            z = ((scale, 0), (0, -scale))
            density = DensityMatrixSimulator._apply_kraus(
                density, qubit, (identity, x, y, z)
            )
        return density

    def density_matrix(self, circuit, noise=None):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.max_qubits:
            raise ValueError("circuit exceeds density simulator max_qubits={}".format(self.max_qubits))
        if noise is not None and not isinstance(noise, DensityNoiseModel):
            raise TypeError("noise must be a DensityNoiseModel")
        noise = noise or DensityNoiseModel()
        size = 1 << circuit.qubits
        density = [[0j] * size for _ in range(size)]
        density[0][0] = 1 + 0j
        for operation in circuit.operations:
            density = self._unitary_evolution(density, operation)
            for target in operation.targets:
                density = self._channels(density, target, noise)
        trace = sum(density[index][index].real for index in range(size))
        if not math.isclose(trace, 1.0, rel_tol=1e-8, abs_tol=1e-8):
            raise ArithmeticError("density matrix lost unit trace")
        return tuple(tuple(row) for row in density)

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        if (isinstance(readout_error, bool) or not isinstance(readout_error, (int, float))
                or not math.isfinite(readout_error) or not 0.0 <= readout_error <= 1.0):
            raise ValueError("readout_error must be finite and between 0 and 1")
        density = self.density_matrix(circuit, noise=noise)
        raw = [max(0.0, density[index][index].real) for index in range(len(density))]
        total = sum(raw)
        if total <= 0:
            raise ArithmeticError("density matrix has no measurable probability")
        probabilities = [value / total for value in raw]
        cumulative, running = [], 0.0
        for probability in probabilities:
            running += probability
            cumulative.append(running)
        rng = random.Random(seed)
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
        return DensityMatrixResult(
            circuit.qubits, shots, counts, observed, density, seed
        )
