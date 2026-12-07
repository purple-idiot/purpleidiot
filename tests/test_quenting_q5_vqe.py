import math
import unittest

from idiot.quenting import (
    Circuit,
    Hamiltonian,
    StateVectorBackend,
    StateVectorSimulator,
    VQEResult,
    variational_quantum_eigensolver,
)


class QuentingQ5VQETests(unittest.TestCase):
    def setUp(self):
        self.backend = StateVectorBackend(StateVectorSimulator(max_qubits=4))

    @staticmethod
    def grid_optimizer(objective, initial):
        candidates = ((-math.pi,), (-math.pi / 2,), (0.0,),
                      (math.pi / 2,), (math.pi,))
        return min(candidates, key=objective)

    def test_vqe_finds_ground_state_of_single_qubit_z_hamiltonian(self):
        hamiltonian = Hamiltonian(1).add_term(1.0, {0: "Z"})

        def ansatz(parameters):
            return Circuit(1).ry(0, parameters[0])

        result = variational_quantum_eigensolver(
            ansatz, hamiltonian, (0.2,), self.grid_optimizer,
            self.backend, shots=256, seed=19,
        )
        self.assertIsInstance(result, VQEResult)
        self.assertAlmostEqual(result.energy, -1.0, places=12)
        self.assertAlmostEqual(abs(result.optimal_parameters[0]), math.pi, places=12)
        self.assertEqual(result.backend_name, "statevector")
        self.assertGreaterEqual(result.evaluations, 2)
        self.assertEqual(len(result.energy_history), result.evaluations)

    def test_x_basis_rotation_on_positive_x_eigenstate(self):
        hamiltonian = Hamiltonian(1).add_term(0.5, {0: "X"})
        result = variational_quantum_eigensolver(
            lambda _parameters: Circuit(1).h(0), hamiltonian, (0.0,),
            lambda objective, initial: initial, self.backend, shots=256, seed=7,
        )
        self.assertAlmostEqual(result.energy, 0.5, places=12)

    def test_y_basis_rotation_on_positive_y_eigenstate(self):
        hamiltonian = Hamiltonian(1).add_term(-0.75, {0: "Y"})
        result = variational_quantum_eigensolver(
            lambda _parameters: Circuit(1).h(0).s(0), hamiltonian, (0.0,),
            lambda objective, initial: initial, self.backend, shots=256, seed=7,
        )
        self.assertAlmostEqual(result.energy, -0.75, places=12)

    def test_two_qubit_pauli_parity_and_identity_offset(self):
        hamiltonian = Hamiltonian(2)
        hamiltonian.add_term(-2.0, {0: "Z", 1: "Z"})
        hamiltonian.add_term(0.25, {})

        def ansatz(_parameters):
            return Circuit(2).h(0).cx(0, 1)

        result = variational_quantum_eigensolver(
            ansatz, hamiltonian, (0.0,), lambda objective, initial: initial,
            self.backend, shots=128, seed=3,
        )
        self.assertAlmostEqual(result.energy, -1.75, places=12)

    def test_optimizer_is_explicit_and_controls_objective(self):
        calls = []

        def optimizer(objective, initial):
            calls.append(tuple(initial))
            objective(initial)
            return (math.pi,)

        hamiltonian = Hamiltonian(1).add_term(1.0, {0: "Z"})
        result = variational_quantum_eigensolver(
            lambda p: Circuit(1).ry(0, p[0]), hamiltonian, (0.0,),
            optimizer, self.backend, shots=64,
        )
        self.assertEqual(calls, [(0.0,)])
        self.assertAlmostEqual(result.energy, -1.0, places=12)

    def test_invalid_optimizer_ansatz_backend_and_inputs_fail_closed(self):
        hamiltonian = Hamiltonian(1).add_term(1.0, {0: "Z"})
        ansatz = lambda p: Circuit(1).ry(0, p[0])
        with self.assertRaises(TypeError):
            variational_quantum_eigensolver(ansatz, hamiltonian, (0.0,), None, self.backend)
        with self.assertRaises(TypeError):
            variational_quantum_eigensolver(ansatz, hamiltonian, (0.0,), lambda f, p: p, object())
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(ansatz, hamiltonian, (), lambda f, p: p, self.backend)
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(ansatz, hamiltonian, (float("nan"),), lambda f, p: p, self.backend)
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(ansatz, hamiltonian, (0.0,), lambda f, p: p, self.backend, shots=0)
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(ansatz, hamiltonian, (0.0,), lambda f, p: p, self.backend, seed=-1)
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(lambda p: Circuit(2), hamiltonian, (0.0,), lambda f, p: p, self.backend)

    def test_malformed_backend_counts_fail_closed(self):
        from types import SimpleNamespace

        backend = SimpleNamespace(
            capabilities=SimpleNamespace(name="malformed", max_qubits=1),
            run=lambda circuit, shots=1024, seed=None: SimpleNamespace(counts={"x": 1}),
        )
        hamiltonian = Hamiltonian(1).add_term(1.0, {0: "Z"})
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(
                lambda p: Circuit(1).ry(0, p[0]), hamiltonian, (0.0,),
                lambda objective, initial: objective(initial), backend,
            )

    def test_non_finite_optimizer_result_fails_closed(self):
        hamiltonian = Hamiltonian(1).add_term(1.0, {0: "Z"})
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(
                lambda p: Circuit(1).ry(0, p[0]), hamiltonian, (0.0,),
                lambda objective, initial: (float("nan"),), self.backend,
            )

    def test_backend_qubit_limit_is_checked_before_optimization(self):
        small_backend = StateVectorBackend(StateVectorSimulator(max_qubits=1))
        hamiltonian = Hamiltonian(2).add_term(1.0, {0: "Z"})
        with self.assertRaises(ValueError):
            variational_quantum_eigensolver(
                lambda p: Circuit(2), hamiltonian, (0.0,),
                lambda objective, initial: initial, small_backend,
            )


if __name__ == "__main__":
    unittest.main()
