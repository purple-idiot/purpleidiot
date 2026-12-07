import unittest

from idiot.quenting import (
    Circuit,
    StateVectorSimulator,
    estimate_algorithm_resources,
    grover_search,
)


class QuentingQ5GroverTests(unittest.TestCase):
    def test_two_qubit_single_marked_state_is_amplified(self):
        circuit = grover_search(2, [2])
        state = StateVectorSimulator().statevector(circuit)
        marked_probability = abs(state[2]) ** 2
        self.assertAlmostEqual(marked_probability, 1.0, places=10)

    def test_caller_can_supply_multiple_marked_states(self):
        circuit = grover_search(3, [1, 6])
        state = StateVectorSimulator().statevector(circuit)
        probability = sum(abs(state[index]) ** 2 for index in (1, 6))
        self.assertGreater(probability, 0.9)

    def test_explicit_zero_iterations_preserves_uniform_superposition(self):
        circuit = grover_search(2, [3], iterations=0)
        state = StateVectorSimulator().statevector(circuit)
        for amplitude in state:
            self.assertAlmostEqual(abs(abs(amplitude) - 0.5), 0.0, places=10)

    def test_all_states_marked_requires_no_amplification(self):
        circuit = grover_search(2, [0, 1, 2, 3])
        state = StateVectorSimulator().statevector(circuit)
        self.assertAlmostEqual(sum(abs(value) ** 2 for value in state), 1.0, places=10)

    def test_grover_circuit_supports_structural_resource_report(self):
        circuit = grover_search(2, [1])
        report = estimate_algorithm_resources(circuit, "grover")
        self.assertEqual(report.algorithm, "grover")
        self.assertEqual(report.qubits, 2)
        self.assertEqual(report.gate_count, len(circuit.operations))

    def test_invalid_grover_inputs_fail_closed(self):
        for qubits in (0, -1, True, 1.5, 11):
            with self.subTest(qubits=qubits), self.assertRaises(ValueError):
                grover_search(qubits, [0])
        for marked in ([],):
            with self.subTest(marked=marked), self.assertRaises(ValueError):
                grover_search(2, marked)
        with self.assertRaises(TypeError):
            grover_search(2, "01")
        with self.assertRaises(TypeError):
            grover_search(2, [True])
        with self.assertRaises(ValueError):
            grover_search(2, [4])
        with self.assertRaises(ValueError):
            grover_search(2, [1, 1])
        with self.assertRaises(TypeError):
            grover_search(2, [1], iterations=True)
        with self.assertRaises(ValueError):
            grover_search(2, [1], iterations=-1)


if __name__ == "__main__":
    unittest.main()
