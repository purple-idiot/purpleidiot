"""Q6.3 gate decomposition and connectivity-aware compiler tests."""
import math
import unittest

from idiot.quenting import (
    Chip, Circuit, StateVectorSimulator, TargetProfile,
    compile_circuit_for_target, state_fidelity,
)


class TargetTranspilerTests(unittest.TestCase):
    def setUp(self):
        self.simulator = StateVectorSimulator()

    def assert_equivalent(self, original, compiled):
        before = self.simulator.statevector(original)
        after = self.simulator.statevector(compiled)
        self.assertTrue(math.isclose(
            state_fidelity(before, after), 1.0, rel_tol=1e-9, abs_tol=1e-9
        ))

    def test_native_basis_decomposition_preserves_state(self):
        circuit = (
            Circuit(3).h(0).s(0).t(1).y(1).z(2).x(2)
            .rx(0, 0.31).ry(1, -0.72).rz(2, 0.19)
            .cz(0, 1).swap(1, 2)
        )
        target = TargetProfile(
            "rx-rz-cx", 3, ("rx", "rz", "cx"),
            connectivity=((0, 1), (1, 2), (0, 2)),
        )
        result = compile_circuit_for_target(circuit, target)
        self.assert_equivalent(circuit, result.circuit)
        self.assertLessEqual(set(result.circuit.count_ops()), set(target.native_gates))
        self.assertGreater(result.report.decomposed_gate_count, len(circuit.operations))
        self.assertEqual(result.report.final_layout, (0, 1, 2))
        self.assertEqual(result.report.equivalence, "unitary equivalence up to global phase")

    def test_cx_decomposes_to_cz_and_h_basis(self):
        circuit = Circuit(2).h(0).cx(0, 1)
        target = TargetProfile("cz-h", 2, ("cz", "h"), connectivity=((0, 1),))
        result = compile_circuit_for_target(circuit, target)
        self.assert_equivalent(circuit, result.circuit)
        self.assertEqual(set(result.circuit.count_ops()), {"cz", "h"})

    def test_connectivity_routing_restores_layout_and_preserves_state(self):
        circuit = Circuit(3).x(0).cx(0, 2)
        target = TargetProfile(
            "linear-three", 3,
            ("x", "y", "z", "h", "s", "t", "rx", "ry", "rz", "cx", "cz", "swap"),
            connectivity=((0, 1), (1, 2)),
        )
        result = compile_circuit_for_target(circuit, target)
        self.assert_equivalent(circuit, result.circuit)
        self.assertEqual(result.report.routed_gates, 1)
        self.assertEqual(result.report.inserted_swaps, 2)
        self.assertEqual(result.circuit.count_ops()["swap"], 2)
        self.assertEqual(result.report.initial_layout, (0, 1, 2))
        self.assertEqual(result.report.final_layout, (0, 1, 2))
        self.assertTrue(result.report.layout_restored)

    def test_retained_layout_is_reported_and_can_be_restored_by_caller(self):
        circuit = Circuit(3).x(0).cx(0, 2)
        target = TargetProfile(
            "linear-three", 3,
            ("x", "y", "z", "h", "s", "t", "rx", "ry", "rz", "cx", "cz", "swap"),
            connectivity=((0, 1), (1, 2)),
        )
        result = compile_circuit_for_target(circuit, target, restore_layout=False)
        self.assertEqual(result.report.final_layout, (1, 0, 2))
        self.assertFalse(result.report.layout_restored)
        restored = result.circuit.copy().swap(0, 1)
        self.assert_equivalent(circuit, restored)

    def test_initial_logical_to_physical_layout(self):
        circuit = Circuit(2).x(0).cx(0, 1)
        target = TargetProfile(
            "sparse-placement", 3,
            ("x", "y", "z", "h", "s", "t", "rx", "ry", "rz", "cx", "cz", "swap"),
            connectivity=((1, 2),),
        )
        result = compile_circuit_for_target(circuit, target, initial_layout=(2, 1))
        reference = Circuit(3).x(2).cx(2, 1)
        self.assert_equivalent(reference, result.circuit)
        self.assertEqual(result.report.initial_layout, (2, 1))
        self.assertEqual(result.report.final_layout, (2, 1))

    def test_directed_cx_reverse_orientation_uses_valid_h_conjugation(self):
        circuit = Circuit(2).x(0).cx(0, 1)
        target = TargetProfile(
            "reverse-cx", 2, ("cx", "h", "x"),
            connectivity=((0, 1),), directed_connectivity=((1, 0),),
        )
        result = compile_circuit_for_target(circuit, target)
        self.assert_equivalent(circuit, result.circuit)
        self.assertEqual(set(result.circuit.count_ops()), {"cx", "h", "x"})

    def test_disconnected_qubits_fail_closed(self):
        circuit = Circuit(3).cx(0, 2)
        target = TargetProfile("disconnected", 3, ("cx",), connectivity=((0, 1),))
        with self.assertRaisesRegex(ValueError, "no declared connectivity path"):
            compile_circuit_for_target(circuit, target)

    def test_unsupported_decomposition_fails_with_operation_context(self):
        circuit = Circuit(1).h(0)
        target = TargetProfile("cx-only", 1, ("cx",))
        with self.assertRaisesRegex(ValueError, "operation 0 gate 'h'"):
            compile_circuit_for_target(circuit, target)

    def test_invalid_layout_and_no_mutation(self):
        circuit = Circuit(2).h(0).cx(0, 1)
        before = list(circuit.operations)
        target = TargetProfile("two-qubit", 2, ("h", "cx"), connectivity=((0, 1),))
        with self.assertRaises(ValueError):
            compile_circuit_for_target(circuit, target, initial_layout=(0, 0))
        result = compile_circuit_for_target(circuit, target)
        self.assertEqual(circuit.operations, before)
        self.assertEqual(result.report.initial_layout, (0, 1))

    def test_chip_compile_reuses_target_compiler(self):
        chip = Chip(
            "linear-array", platform="superconducting", qubits=3,
            connectivity=((0, 1), (1, 2)),
        )
        circuit = chip.circuit().x(0).cx(0, 2)
        original = chip.simulator().statevector(circuit)
        compiled = chip.compile(circuit)
        routed = chip.simulator().statevector(compiled.circuit)
        self.assertEqual(compiled.report.routed_gates, 1)
        self.assertEqual(compiled.report.inserted_swaps, 2)
        self.assertTrue(math.isclose(
            state_fidelity(original, routed), 1.0, rel_tol=1e-9, abs_tol=1e-9
        ))


if __name__ == "__main__":
    unittest.main()
