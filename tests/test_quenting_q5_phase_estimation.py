import unittest

from idiot.quenting import (
    StateVectorSimulator,
    estimate_algorithm_resources,
    quantum_phase_estimation,
)


class QuentingQ5PhaseEstimationTests(unittest.TestCase):
    def test_exact_binary_eigenphase_is_encoded_in_phase_register(self):
        # 0.375 * 2**3 = 3 exactly; target eigenstate remains |1>.
        circuit = quantum_phase_estimation(3, 0.375)
        state = StateVectorSimulator().statevector(circuit)
        expected_index = (1 << 3) | 3
        self.assertAlmostEqual(abs(state[expected_index]) ** 2, 1.0, places=10)
        self.assertEqual(len(state), 1 << 4)

    def test_phase_estimation_circuit_has_expected_resource_report(self):
        circuit = quantum_phase_estimation(3, 0.25)
        report = estimate_algorithm_resources(circuit, "qpe")
        self.assertEqual(report.algorithm, "qpe")
        self.assertEqual(report.qubits, 4)
        self.assertEqual(report.gate_count, len(circuit.operations))
        self.assertGreater(report.two_qubit_gate_count, 0)

    def test_invalid_precision_and_eigenphase_fail_closed(self):
        for precision in (0, -1, True, 1.5, 21):
            with self.subTest(precision=precision), self.assertRaises(ValueError):
                quantum_phase_estimation(precision, 0.25)
        for phase in (-0.01, 1.0, float("nan"), float("inf"), True, "0.25"):
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                quantum_phase_estimation(3, phase)


if __name__ == "__main__":
    unittest.main()
