import math
import unittest

from idiot.quenting import (
    Circuit,
    Hamiltonian,
    StateVectorSimulator,
    estimate_algorithm_resources,
    quantum_approximate_optimization,
)


class QuentingQ55QAOATests(unittest.TestCase):
    def test_two_qubit_maxcut_reaches_optimal_cut_state(self):
        # C = (I - Z0 Z1) / 2. The identity contributes only a global phase.
        cost = Hamiltonian(2)
        cost.add_term(0.5, ())
        cost.add_term(-0.5, ((0, "Z"), (1, "Z")))
        circuit = quantum_approximate_optimization(
            cost, gammas=(math.pi / 2,), betas=(math.pi / 8,)
        )
        state = StateVectorSimulator().statevector(circuit)
        probabilities = tuple(abs(amplitude) ** 2 for amplitude in state)
        self.assertAlmostEqual(probabilities[0], 0.0, places=10)
        self.assertAlmostEqual(probabilities[3], 0.0, places=10)
        self.assertAlmostEqual(probabilities[1] + probabilities[2], 1.0, places=10)
        self.assertAlmostEqual(cost.energy(state), 1.0, places=10)

    def test_identity_terms_are_global_phase_only(self):
        with_identity = Hamiltonian(2)
        with_identity.add_term(7.25, ())
        with_identity.add_term(-0.5, ((0, "Z"), (1, "Z")))
        without_identity = Hamiltonian(2)
        without_identity.add_term(-0.5, ((0, "Z"), (1, "Z")))
        left = quantum_approximate_optimization(with_identity, (0.3,), (0.2,))
        right = quantum_approximate_optimization(without_identity, (0.3,), (0.2,))
        self.assertEqual(left.operations, right.operations)

    def test_multilayer_circuit_and_structural_resources(self):
        cost = Hamiltonian(3)
        cost.add_term(1.0, ((0, "Z"),))
        cost.add_term(0.25, ((0, "Z"), (2, "Z")))
        circuit = quantum_approximate_optimization(
            cost, gammas=(0.1, -0.2), betas=(0.3, 0.4)
        )
        report = estimate_algorithm_resources(circuit, "qaoa")
        self.assertEqual(circuit.qubits, 3)
        self.assertEqual(report.algorithm, "qaoa")
        self.assertEqual(report.gate_count, len(circuit.operations))
        self.assertEqual(report.depth, circuit.depth)
        self.assertEqual(sum(report.operation_counts[i][1]
                             for i in range(len(report.operation_counts))
                             if report.operation_counts[i][0] == "rx"), 6)

    def test_cost_hamiltonian_is_not_mutated(self):
        cost = Hamiltonian(2)
        cost.add_term(1.0, ((0, "Z"), (1, "Z")))
        original = tuple(cost.terms)
        quantum_approximate_optimization(cost, (0.2,), (0.1,))
        self.assertEqual(tuple(cost.terms), original)

    def test_invalid_qaoa_inputs_fail_closed(self):
        cost = Hamiltonian(2)
        cost.add_term(1.0, ((0, "Z"),))
        with self.assertRaises(TypeError):
            quantum_approximate_optimization(object(), (0.1,), (0.2,))
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(cost, (), ())
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(cost, (0.1,), (0.2, 0.3))
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(cost, (float("nan"),), (0.2,))
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(cost, (0.1,), (True,))
        non_diagonal = Hamiltonian(2)
        non_diagonal.add_term(1.0, ((0, "X"),))
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(non_diagonal, (0.1,), (0.2,))
        identity_only = Hamiltonian(1)
        identity_only.add_term(2.0, ())
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(identity_only, (0.1,), (0.2,))
        with self.assertRaises(ValueError):
            quantum_approximate_optimization(Hamiltonian(1), (0.1,), (0.2,))


if __name__ == "__main__":
    unittest.main()
