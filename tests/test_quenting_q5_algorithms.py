import math
import unittest

from idiot.quenting import (
    ALGORITHM_LIBRARY_SCHEMA_VERSION,
    Circuit,
    StateVectorSimulator,
    estimate_algorithm_resources,
    quantum_fourier_transform,
)


class QuentingQ5AlgorithmTests(unittest.TestCase):
    def test_qft_one_qubit_is_hadamard(self):
        circuit = quantum_fourier_transform(1)
        actual = StateVectorSimulator().statevector(circuit)
        expected = (1 / math.sqrt(2), 1 / math.sqrt(2))
        # Circuit gates omit an explicit global-phase operation; compare the
        # complete output vector up to the physically irrelevant global phase.
        phase = actual[0] / expected[0]
        self.assertAlmostEqual(abs(abs(phase) - 1.0), 0.0, places=10)
        for left, right in zip(actual, expected):
            self.assertAlmostEqual(abs(left - phase * right), 0.0, places=10)

    def test_two_qubit_qft_known_basis_vector(self):
        circuit = Circuit(2).x(0)
        circuit.operations.extend(quantum_fourier_transform(2).operations)
        actual = StateVectorSimulator().statevector(circuit)
        expected = (0.5, 0.5j, -0.5, -0.5j)
        for left, right in zip(actual, expected):
            self.assertAlmostEqual(abs(left - right), 0.0, places=10)

    def test_inverse_qft_recovers_every_two_qubit_basis_state(self):
        simulator = StateVectorSimulator()
        forward = quantum_fourier_transform(2)
        inverse = quantum_fourier_transform(2, inverse=True)
        for basis in range(4):
            circuit = Circuit(2)
            for qubit in range(2):
                if basis & (1 << qubit):
                    circuit.x(qubit)
            circuit.operations.extend(forward.operations)
            circuit.operations.extend(inverse.operations)
            state = simulator.statevector(circuit)
            for index, amplitude in enumerate(state):
                expected = 1.0 + 0j if index == basis else 0j
                self.assertAlmostEqual(abs(amplitude - expected), 0.0, places=10)

    def test_qft_without_swaps_is_supported(self):
        circuit = quantum_fourier_transform(3, swaps=False)
        self.assertEqual(circuit.qubits, 3)
        self.assertFalse(any(op.name == "swap" for op in circuit.operations))

    def test_algorithm_resource_estimate_is_structural_and_versioned(self):
        circuit = quantum_fourier_transform(3)
        report = estimate_algorithm_resources(circuit, "qft")
        self.assertEqual(report.schema_version, ALGORITHM_LIBRARY_SCHEMA_VERSION)
        self.assertEqual(report.algorithm, "qft")
        self.assertEqual(report.qubits, 3)
        self.assertEqual(report.gate_count, len(circuit.operations))
        self.assertEqual(report.two_qubit_gate_count,
                         sum(count for name, count in report.operation_counts
                             if name in {"cx", "cz", "swap"}))
        self.assertEqual(report.depth, circuit.depth)

    def test_invalid_algorithm_inputs_fail_closed(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(qubits=value), self.assertRaises(ValueError):
                quantum_fourier_transform(value)
        with self.assertRaises(TypeError):
            quantum_fourier_transform(2, inverse=1)
        with self.assertRaises(TypeError):
            estimate_algorithm_resources(object())
        with self.assertRaises(ValueError):
            estimate_algorithm_resources(Circuit(1), "  ")


if __name__ == "__main__":
    unittest.main()
