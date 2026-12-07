import math
import unittest

from idiot.quenting import StateVectorSimulator
from examples.quenting.chemistry_reference import (
    build_singlet_ansatz,
    build_two_orbital_model,
    exact_reference,
    hartree_fock_reference,
)


class QuentingQ57ChemistryReferenceTests(unittest.TestCase):
    def test_model_is_fresh_and_contains_documented_synthetic_terms(self):
        first = build_two_orbital_model()
        second = build_two_orbital_model()
        self.assertIsNot(first, second)
        self.assertEqual(first.qubits, 2)
        self.assertEqual(len(first.terms), 5)
        self.assertEqual(first.terms, second.terms)

    def test_hartree_fock_reference_prepares_one_excitation_basis_state(self):
        state = StateVectorSimulator(max_qubits=2).statevector(
            hartree_fock_reference()
        )
        self.assertAlmostEqual(abs(state[1]), 1.0, places=12)
        self.assertAlmostEqual(sum(abs(value) ** 2 for value in state), 1.0, places=12)
        self.assertAlmostEqual(build_two_orbital_model().energy(state), -1.0, places=12)

    def test_singlet_ansatz_preserves_one_excitation_subspace(self):
        simulator = StateVectorSimulator(max_qubits=2)
        for theta in (-math.pi, -0.7, 0.0, 0.8, math.pi):
            state = simulator.statevector(build_singlet_ansatz(theta))
            self.assertAlmostEqual(abs(state[0]), 0.0, places=12)
            self.assertAlmostEqual(abs(state[3]), 0.0, places=12)
            self.assertAlmostEqual(
                abs(state[1]) ** 2 + abs(state[2]) ** 2, 1.0, places=12
            )

    def test_documented_reference_point_is_an_exact_eigenstate(self):
        reference = exact_reference()
        model = reference["model"]
        state = reference["reference_state"]
        self.assertAlmostEqual(reference["hartree_fock_energy"], -1.0, places=12)
        self.assertAlmostEqual(reference["reference_energy"], -1.2, places=12)
        applied = model.apply(state)
        for actual, amplitude in zip(applied, state):
            self.assertAlmostEqual(abs(actual - (-1.2 * amplitude)), 0.0, places=12)

    def test_invalid_ansatz_parameters_fail_closed(self):
        for value in (True, float("nan"), float("inf"), "0.5", None):
            with self.assertRaises(ValueError):
                build_singlet_ansatz(value)


if __name__ == "__main__":
    unittest.main()
