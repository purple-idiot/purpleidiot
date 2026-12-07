import math
import unittest
from types import SimpleNamespace

from idiot.quenting import (
    Hamiltonian, StateVectorBackend, HybridBenchmarkCase,
    compare_hybrid_to_classical, optimize_qaoa,
)


class QuentingQ58HybridTests(unittest.TestCase):
    @staticmethod
    def cost():
        value = Hamiltonian(2)
        value.add_term(0.5, ())
        value.add_term(-0.5, ((0, "Z"), (1, "Z")))
        return value

    @staticmethod
    def optimizer(objective, initial):
        candidates = (tuple(initial), (math.pi / 2.0, math.pi / 8.0))
        return min(((objective(candidate), candidate) for candidate in candidates),
                   key=lambda item: item[0])[1]

    def test_hybrid_qaoa_reaches_reference_maxcut_value(self):
        result = optimize_qaoa(
            self.cost(), (0.2,), (0.1,), self.optimizer,
            StateVectorBackend(), shots=2048, seed=23, sense="maximize",
        )
        self.assertAlmostEqual(result.value, 1.0, places=12)
        self.assertAlmostEqual(result.best_sampled_value, 1.0, places=12)
        self.assertIn(result.best_sampled_basis_index, (1, 2))
        self.assertEqual(result.evaluations, 3)
        self.assertEqual(result.backend_name, "statevector")
        self.assertTrue(hasattr(result.resource_estimate, "operation_count"))

    def test_repeated_seed_is_reproducible(self):
        optimizer = lambda _objective, initial: initial
        first = optimize_qaoa(self.cost(), (math.pi / 2,), (math.pi / 8,),
                              optimizer, StateVectorBackend(), shots=256, seed=7, sense="maximize")
        second = optimize_qaoa(self.cost(), (math.pi / 2,), (math.pi / 8,),
                               optimizer, StateVectorBackend(), shots=256, seed=7, sense="maximize")
        self.assertEqual(first.objective_history, second.objective_history)
        self.assertEqual(first.best_sampled_basis_index, second.best_sampled_basis_index)

    def test_benchmark_repetitions_use_distinct_recorded_seeds(self):
        case = HybridBenchmarkCase(
            "single-edge", self.cost(), (math.pi / 2,), (math.pi / 8,),
            lambda _objective, initial: initial, StateVectorBackend(),
            shots=128, seed=10, repetitions=3, sense="maximize",
        )
        report = case.run()
        self.assertEqual(report.case_id, "single-edge")
        self.assertEqual(report.seeds, (10, 11, 12))
        self.assertEqual(len(report.results), 3)
        payload = report.as_dict()
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["results"][0]["resource_estimate"]["backend_name"], "statevector")

    def test_classical_comparison_preserves_explicit_reference(self):
        result = optimize_qaoa(
            self.cost(), (math.pi / 2,), (math.pi / 8,),
            lambda _objective, initial: initial, StateVectorBackend(),
            shots=64, seed=4, sense="maximize",
        )
        comparison = compare_hybrid_to_classical(result, 1.0)
        self.assertEqual(comparison.classical_reference_value, 1.0)
        self.assertAlmostEqual(comparison.absolute_gap, 0.0)

    def test_invalid_sense_layers_backend_and_classical_reference_fail_closed(self):
        optimizer = lambda _objective, initial: initial
        with self.assertRaises(ValueError):
            optimize_qaoa(self.cost(), (0.1,), (0.2, 0.3), optimizer, StateVectorBackend())
        with self.assertRaises(ValueError):
            optimize_qaoa(self.cost(), (0.1,), (0.2,), optimizer, StateVectorBackend(), sense="best")
        with self.assertRaises(ValueError):
            optimize_qaoa(self.cost(), (0.1,), (0.2,), optimizer, StateVectorBackend(), shots=0)
        non_diagonal = Hamiltonian(1).add_term(1.0, ((0, "X"),))
        with self.assertRaises(ValueError):
            optimize_qaoa(non_diagonal, (0.1,), (0.2,), optimizer, StateVectorBackend())
        with self.assertRaises(ValueError):
            compare_hybrid_to_classical(
                optimize_qaoa(self.cost(), (0.1,), (0.2,), optimizer, StateVectorBackend()),
                float("nan"),
            )


    def test_malformed_backend_counts_and_qubit_capability_fail_closed(self):
        class FakeBackend:
            def __init__(self, max_qubits=2, counts=None):
                self.capabilities = SimpleNamespace(name="fake", max_qubits=max_qubits)
                self._counts = counts

            def run(self, _circuit, shots=1024, seed=None):
                return SimpleNamespace(counts=self._counts or {"bad": shots})

            def estimate_resources(self, _circuit):
                return SimpleNamespace(operation_count=0)

        with self.assertRaises(ValueError):
            optimize_qaoa(
                self.cost(), (0.1,), (0.2,),
                lambda objective, initial: (objective(initial), initial)[1],
                FakeBackend(counts={"not-a-bitstring": 32}), shots=32,
            )
        with self.assertRaises(ValueError):
            optimize_qaoa(
                self.cost(), (0.1,), (0.2,),
                lambda _objective, initial: initial, FakeBackend(max_qubits=1),
            )

    def test_optimizer_must_return_correct_parameter_count(self):
        with self.assertRaises(ValueError):
            optimize_qaoa(self.cost(), (0.1,), (0.2,),
                          lambda _objective, _initial: (0.3,), StateVectorBackend())


if __name__ == "__main__":
    unittest.main()
