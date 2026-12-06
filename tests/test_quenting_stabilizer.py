"""Q2.3 stabilizer-tableau correctness and scalability tests."""
import math
import unittest

from idiot import quenting


class QuentingStabilizerTests(unittest.TestCase):
    def setUp(self):
        self.simulator = quenting.StabilizerSimulator()

    def assert_distribution_matches_dense(self, circuit, atol=1e-9):
        state = self.simulator.state(circuit)
        actual = state.measurement_distribution(max_qubits=8)
        dense = quenting.StateVectorSimulator().statevector(circuit)
        expected = {
            format(index, "0{}b".format(circuit.qubits)): abs(amplitude) ** 2
            for index, amplitude in enumerate(dense)
            if abs(amplitude) ** 2 > atol
        }
        self.assertEqual(set(actual), set(expected))
        for bitstring, probability in expected.items():
            self.assertAlmostEqual(actual[bitstring], probability, delta=atol)
        self.assertAlmostEqual(sum(actual.values()), 1.0, delta=atol)
        return state

    def test_initial_and_pauli_basis_states(self):
        self.assertEqual(
            self.simulator.state(quenting.Circuit(3)).measurement_distribution(),
            {"000": 1.0},
        )
        self.assertEqual(
            self.simulator.state(quenting.Circuit(3).x(0)).measurement_distribution(),
            {"001": 1.0},
        )
        self.assert_distribution_matches_dense(quenting.Circuit(3).y(1).z(2).x(0))

    def test_single_qubit_clifford_gates_match_dense_probabilities(self):
        circuits = [
            quenting.Circuit(1).h(0),
            quenting.Circuit(1).s(0).h(0),
            quenting.Circuit(1).h(0).s(0).h(0),
            quenting.Circuit(1).y(0),
            quenting.Circuit(1).x(0).h(0).s(0),
            quenting.Circuit(2).h(1).s(1).h(0).y(0),
        ]
        for circuit in circuits:
            with self.subTest(operations=circuit.count_ops()):
                self.assert_distribution_matches_dense(circuit)

    def test_bell_ghz_and_phase_sign_constraints_match_dense(self):
        bell = quenting.Circuit(2).h(0).cx(0, 1)
        bell_flipped = quenting.Circuit(2).h(0).cx(0, 1).x(0)
        ghz = quenting.Circuit(3).h(0).cx(0, 1).cx(1, 2)
        self.assertEqual(
            set(self.assert_distribution_matches_dense(bell).measurement_distribution()),
            {"00", "11"},
        )
        self.assertEqual(
            set(self.assert_distribution_matches_dense(bell_flipped).measurement_distribution()),
            {"01", "10"},
        )
        self.assertEqual(
            set(self.assert_distribution_matches_dense(ghz).measurement_distribution()),
            {"000", "111"},
        )

    def test_cz_swap_and_reversed_control_match_dense(self):
        circuits = [
            quenting.Circuit(3).h(0).h(2).cz(0, 2),
            quenting.Circuit(3).h(2).cx(2, 0),
            quenting.Circuit(3).x(0).swap(0, 2),
            quenting.Circuit(3).h(0).cx(0, 2).swap(1, 2).cz(2, 0),
        ]
        for circuit in circuits:
            with self.subTest(operations=circuit.count_ops()):
                self.assert_distribution_matches_dense(circuit)

    def test_deterministic_seeded_sampling_and_bit_order(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        first = self.simulator.run(circuit, shots=512, seed=2026)
        second = self.simulator.run(circuit, shots=512, seed=2026)
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(sum(first.counts.values()), 512)
        self.assertTrue(set(first.counts).issubset({"00", "11"}))
        self.assertEqual(first.support_size, 2)
        self.assertAlmostEqual(sum(first.probabilities.values()), 1.0, delta=1e-12)
        x0 = self.simulator.run(quenting.Circuit(3).x(0), shots=8, seed=1)
        self.assertEqual(x0.counts, {"001": 8})

    def test_large_ghz_sampling_uses_tableau_not_dense_statevector(self):
        circuit = quenting.Circuit(80).h(0)
        for target in range(1, 80):
            circuit.cx(target - 1, target)
        result = quenting.StabilizerSimulator(max_qubits=80).run(
            circuit, shots=64, seed=17
        )
        self.assertEqual(result.support_size, 2)
        self.assertEqual(sum(result.counts.values()), 64)
        self.assertTrue(
            set(result.counts).issubset({"0" * 80, "1" * 80})
        )

    def test_distribution_expansion_guard(self):
        state = self.simulator.state(quenting.Circuit(5).h(0))
        with self.assertRaisesRegex(ValueError, "distribution expansion refused"):
            state.measurement_distribution(max_qubits=4)

    def test_non_clifford_gates_are_rejected(self):
        for circuit in (
            quenting.Circuit(1).t(0),
            quenting.Circuit(1).rx(0, math.pi / 2),
            quenting.Circuit(1).ry(0, math.pi / 2),
            quenting.Circuit(1).rz(0, math.pi / 2),
        ):
            with self.subTest(operations=circuit.count_ops()):
                with self.assertRaisesRegex(ValueError, "non-Clifford"):
                    self.simulator.state(circuit)

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            quenting.StabilizerSimulator(max_qubits=0)
        with self.assertRaises(ValueError):
            self.simulator.run(quenting.Circuit(1), shots=0)
        with self.assertRaises(ValueError):
            self.simulator.run(quenting.Circuit(1), seed=-1)
        with self.assertRaises(ValueError):
            self.simulator.run(quenting.Circuit(1), seed=True)
        with self.assertRaises(TypeError):
            self.simulator.state("not a circuit")


if __name__ == "__main__":
    unittest.main()
