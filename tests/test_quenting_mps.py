"""Q2.2b exact MPS analytic acceptance tests."""
import math
import unittest

from idiot import quenting

try:
    import numpy  # noqa: F401
except ImportError:
    numpy = None


@unittest.skipIf(numpy is None, "install purple-idiot[mps] for MPS tests")
class QuentingMPSTests(unittest.TestCase):
    def setUp(self):
        self.simulator = quenting.MPSSimulator()

    def assert_state_matches_dense(self, circuit, atol=1e-10):
        mps_state = self.simulator.state(circuit)
        dense = quenting.StateVectorSimulator().statevector(circuit)
        reconstructed = mps_state.to_statevector(max_qubits=8)
        self.assertEqual(len(reconstructed), len(dense))
        for actual, expected in zip(reconstructed, dense):
            self.assertAlmostEqual(abs(actual - expected), 0.0, delta=atol)
        self.assertAlmostEqual(mps_state.norm_squared(), 1.0, delta=atol)
        return mps_state

    def test_product_state_and_basis_index_lsb_mapping(self):
        state = self.simulator.state(quenting.Circuit(3).x(0).x(2))
        self.assertAlmostEqual(abs(state.amplitude(5) - 1.0), 0.0, delta=1e-12)
        self.assertAlmostEqual(abs(state.amplitude(0)), 0.0, delta=1e-12)
        self.assertEqual(state.bond_dimensions, (1, 1))
        self.assert_state_matches_dense(quenting.Circuit(3).x(0).x(2))

    def test_all_single_qubit_gate_families_match_dense(self):
        circuits = [
            quenting.Circuit(3).x(0),
            quenting.Circuit(3).y(1),
            quenting.Circuit(3).z(2),
            quenting.Circuit(3).h(0),
            quenting.Circuit(3).s(1),
            quenting.Circuit(3).t(2),
            quenting.Circuit(3).rx(0, 0.37),
            quenting.Circuit(3).ry(1, -0.81),
            quenting.Circuit(3).rz(2, 1.2),
        ]
        for circuit in circuits:
            with self.subTest(operations=circuit.count_ops()):
                self.assert_state_matches_dense(circuit)

    def test_bell_state_amplitudes_and_bond_growth(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        state = self.assert_state_matches_dense(circuit)
        root = 1.0 / math.sqrt(2.0)
        self.assertAlmostEqual(abs(state.amplitude(0) - root), 0.0, delta=1e-10)
        self.assertAlmostEqual(abs(state.amplitude(3) - root), 0.0, delta=1e-10)
        self.assertAlmostEqual(abs(state.amplitude(1)), 0.0, delta=1e-10)
        self.assertEqual(state.bond_dimensions, (2,))

    def test_ghz_state_has_bond_dimension_two_across_chain(self):
        circuit = quenting.Circuit(3).h(0).cx(0, 1).cx(1, 2)
        state = self.assert_state_matches_dense(circuit)
        root = 1.0 / math.sqrt(2.0)
        self.assertAlmostEqual(abs(state.amplitude(0) - root), 0.0, delta=1e-10)
        self.assertAlmostEqual(abs(state.amplitude(7) - root), 0.0, delta=1e-10)
        self.assertEqual(state.bond_dimensions, (2, 2))

    def test_reversed_control_direction_preserves_site_order(self):
        circuit = quenting.Circuit(2).h(1).cx(1, 0)
        self.assert_state_matches_dense(circuit)
        state = self.simulator.state(circuit)
        root = 1.0 / math.sqrt(2.0)
        self.assertAlmostEqual(abs(state.amplitude(0) - root), 0.0, delta=1e-10)
        self.assertAlmostEqual(abs(state.amplitude(3) - root), 0.0, delta=1e-10)

    def test_adjacent_cz_and_swap_match_dense(self):
        cz = quenting.Circuit(2).h(0).h(1).cz(0, 1)
        swap = quenting.Circuit(2).x(0).swap(0, 1)
        self.assert_state_matches_dense(cz)
        swapped = self.assert_state_matches_dense(swap)
        self.assertAlmostEqual(abs(swapped.amplitude(2) - 1.0), 0.0, delta=1e-10)

    def test_two_site_inverse_and_identity_properties(self):
        cx_twice = quenting.Circuit(2).h(0).cx(0, 1).cx(0, 1)
        swap_twice = quenting.Circuit(2).x(0).swap(0, 1).swap(0, 1)
        self.assert_state_matches_dense(cx_twice)
        self.assert_state_matches_dense(swap_twice)

    def test_exact_bond_limit_fails_without_truncating(self):
        simulator = quenting.MPSSimulator(max_bond_dimension=1)
        with self.assertRaisesRegex(ValueError, "No truncation was performed"):
            simulator.state(quenting.Circuit(2).h(0).cx(0, 1))

    def test_explicit_truncation_reports_weight_and_keeps_state_normalized(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        simulator = quenting.MPSSimulator(
            max_bond_dimension=1, truncation_tolerance=0.51
        )
        state = simulator.state(circuit)
        self.assertTrue(state.diagnostics.approximate)
        self.assertEqual(state.diagnostics.truncation_count, 1)
        self.assertAlmostEqual(
            state.diagnostics.discarded_weights[0], 0.5, delta=1e-10
        )
        self.assertAlmostEqual(
            state.diagnostics.cumulative_discarded_weight, 0.5, delta=1e-10
        )
        self.assertAlmostEqual(state.diagnostics.truncation_tolerance, 0.51)
        self.assertEqual(state.bond_dimensions, (1,))
        self.assertAlmostEqual(state.norm_squared(), 1.0, delta=1e-10)

    def test_truncation_budget_is_enforced_not_silently_exceeded(self):
        simulator = quenting.MPSSimulator(
            max_bond_dimension=1, truncation_tolerance=0.49
        )
        with self.assertRaisesRegex(ValueError, "cannot satisfy truncation_tolerance"):
            simulator.state(quenting.Circuit(2).h(0).cx(0, 1))

    def test_truncation_canonicalizes_external_environments(self):
        circuit = (
            quenting.Circuit(4)
            .h(0).cx(0, 1)
            .h(2).cx(2, 3)
            .cx(1, 2)
        )
        simulator = quenting.MPSSimulator(
            max_bond_dimension=1, truncation_tolerance=0.75
        )
        state = simulator.state(circuit)
        self.assertTrue(state.diagnostics.approximate)
        self.assertAlmostEqual(state.norm_squared(), 1.0, delta=1e-10)
        self.assertLessEqual(
            max(state.diagnostics.discarded_weights), 0.75 + 1e-12
        )

    def test_zero_tolerance_remains_exact_and_has_no_truncation(self):
        state = self.simulator.state(
            quenting.Circuit(2).h(0).cx(0, 1)
        )
        self.assertFalse(state.diagnostics.approximate)
        self.assertEqual(state.diagnostics.truncation_count, 0)
        self.assertEqual(state.diagnostics.discarded_weights, ())

    def test_invalid_truncation_tolerances(self):
        for tolerance in (-0.1, 1.0, float("nan"), float("inf"), True):
            with self.subTest(tolerance=tolerance):
                with self.assertRaises(ValueError):
                    quenting.MPSSimulator(truncation_tolerance=tolerance)

    def test_nonadjacent_gate_is_routed(self):
        self.assert_state_matches_dense(
            quenting.Circuit(3).h(0).cx(0, 2)
        )

    def test_nonadjacent_cx_routes_and_restores_logical_qubit_order(self):
        circuit = quenting.Circuit(3).h(0).cx(0, 2).x(1)
        self.assert_state_matches_dense(circuit)
        state = self.simulator.state(circuit)
        root = 1.0 / math.sqrt(2.0)
        self.assertAlmostEqual(abs(state.amplitude(2) - root), 0.0, delta=1e-10)
        self.assertAlmostEqual(abs(state.amplitude(7) - root), 0.0, delta=1e-10)

    def test_nonadjacent_reversed_control_and_swap_match_dense(self):
        reversed_control = quenting.Circuit(3).h(2).cx(2, 0)
        nonadjacent_swap = quenting.Circuit(3).x(0).swap(0, 2)
        self.assert_state_matches_dense(reversed_control)
        self.assert_state_matches_dense(nonadjacent_swap)
        swapped = self.simulator.state(nonadjacent_swap)
        self.assertAlmostEqual(abs(swapped.amplitude(4) - 1.0), 0.0, delta=1e-10)

    def test_seeded_terminal_sampling_is_reproducible(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        first = self.simulator.run(circuit, shots=512, seed=1234)
        second = self.simulator.run(circuit, shots=512, seed=1234)
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(sum(first.counts.values()), 512)
        self.assertTrue(set(first.counts).issubset({"00", "11"}))
        self.assertAlmostEqual(sum(first.probabilities.values()), 1.0, delta=1e-12)
        self.assertFalse(first.diagnostics.approximate)
        self.assertEqual(first.most_likely in {"00", "11"}, True)

    def test_remote_sampling_does_not_require_dense_statevector(self):
        circuit = quenting.Circuit(10).h(0).cx(0, 9)
        result = quenting.MPSSimulator(max_qubits=10).run(
            circuit, shots=128, seed=7
        )
        self.assertEqual(sum(result.counts.values()), 128)
        self.assertTrue(
            set(result.counts).issubset({"0000000000", "1000000001"})
        )

    def test_sampling_validates_shots_and_seed(self):
        with self.assertRaises(ValueError):
            self.simulator.run(quenting.Circuit(1), shots=0)
        with self.assertRaises(ValueError):
            self.simulator.run(quenting.Circuit(1), seed=-1)
        with self.assertRaises(ValueError):
            self.simulator.run(quenting.Circuit(1), seed=True)

    def test_dense_conversion_guard_and_amplitude_validation(self):
        state = self.simulator.state(quenting.Circuit(3))
        with self.assertRaisesRegex(ValueError, "dense conversion refused"):
            state.to_statevector(max_qubits=2)
        with self.assertRaises(ValueError):
            state.amplitude(8)
        with self.assertRaises(TypeError):
            state.amplitude(True)

    def test_mps_backend_registers_only_when_explicitly_requested(self):
        registry = quenting.create_default_backend_registry(include_mps=True)
        backend = registry.get("mps")
        self.assertEqual(backend.capabilities.simulator_kind, "matrix_product_state")
        result = backend.run(
            quenting.Circuit(2).h(0).cx(0, 1), shots=32, seed=4
        )
        self.assertTrue(set(result.counts).issubset({"00", "11"}))
        circuit = quenting.Circuit(3).h(0).cx(0, 2)
        dense = quenting.StateVectorSimulator().statevector(circuit)
        mps_state = quenting.MPSSimulator().state(circuit)
        for index, amplitude in enumerate(dense):
            self.assertAlmostEqual(
                abs(mps_state.amplitude(index)) ** 2,
                abs(amplitude) ** 2, delta=1e-10
            )
        estimate = backend.estimate_resources(
            quenting.Circuit(2), memory_limit_bytes=1
        )
        self.assertFalse(estimate.within_memory_limit)

    def test_mps_benchmark_reports_tensor_payload_and_exactness(self):
        from scripts.quenting_benchmark import run_benchmarks
        report = run_benchmarks(
            [3], warmups=0, repeats=1, shots=16, seed=19,
            family="bell_chain", include_mps=True,
        )
        rows = [row for row in report["results"] if row["backend"] == "mps"]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["status"], "measured")
        self.assertGreater(row["mps_tensor_elements"], 0)
        self.assertGreater(row["mps_tensor_payload_bytes"], 0)
        self.assertGreaterEqual(row["max_bond_dimension"], 2)
        self.assertEqual(row["truncation_count"], 0)
        self.assertFalse(row["approximate"])
        self.assertEqual(report["schema_version"], 2)

    def test_invalid_constructor_and_circuit_inputs(self):
        with self.assertRaises(ValueError):
            quenting.MPSSimulator(max_qubits=0)
        with self.assertRaises(ValueError):
            quenting.MPSSimulator(max_bond_dimension=0)
        with self.assertRaises(TypeError):
            self.simulator.state("not a circuit")


class QuentingMPSOptionalDependencyTests(unittest.TestCase):
    def test_importing_quenting_does_not_import_numpy(self):
        import subprocess
        import sys
        completed = subprocess.run(
            [sys.executable, "-c",
             "import sys; import idiot.quenting; assert 'numpy' not in sys.modules"],
            capture_output=True, text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    @unittest.skipIf(numpy is not None, "NumPy is installed in this test environment")
    def test_mps_constructor_explains_optional_install(self):
        with self.assertRaisesRegex(ImportError, "purple-idiot"):
            quenting.MPSSimulator()


if __name__ == "__main__":
    unittest.main()
