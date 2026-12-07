import unittest

from idiot.quenting import (
    Circuit, TargetProfile, validate_circuit_for_target,
)


class QuentingTargetProfileTests(unittest.TestCase):
    def test_compatible_native_circuit(self):
        target = TargetProfile(
            "linear-demo", 3, ("h", "rz", "cx"),
            connectivity=((0, 1), (1, 2)),
            directed_connectivity=((0, 1), (1, 2)),
        )
        report = validate_circuit_for_target(
            Circuit(3).h(0).rz(1, 0.25).cx(1, 2), target
        )
        self.assertTrue(report.compatible)
        self.assertEqual(report.issues, ())
        self.assertEqual(report.as_dict()["target_id"], "linear-demo")

    def test_reports_non_native_gate_missing_coupler_and_direction(self):
        target = TargetProfile(
            "directed-line", 3, ("h", "cx"),
            connectivity=((0, 1), (1, 2)),
            directed_connectivity=((0, 1),),
        )
        report = validate_circuit_for_target(
            Circuit(3).rz(0, 0.5).cx(2, 1).cx(0, 2), target
        )
        self.assertFalse(report.compatible)
        self.assertEqual(
            [issue.code for issue in report.issues],
            ["non_native_gate", "unsupported_direction", "missing_coupler"],
        )

    def test_capacity_is_reported_without_short_circuiting(self):
        target = TargetProfile("two-qubit", 2, ("h",))
        report = validate_circuit_for_target(Circuit(3).x(0), target)
        self.assertEqual(report.issues[0].code, "qubit_capacity")
        self.assertEqual(report.issues[1].code, "non_native_gate")

    def test_profile_validation_rejects_bad_declarations(self):
        with self.assertRaises(ValueError):
            TargetProfile("bad", 2, ("h", "not-a-gate"))
        with self.assertRaises(ValueError):
            TargetProfile("bad", 2, ("h",), connectivity=((0, 2),))
        with self.assertRaises(ValueError):
            TargetProfile("bad", 2, ("h",), connectivity=((0, 1),),
                          directed_connectivity=((1, 0), (1, 0)))
        with self.assertRaises(ValueError):
            TargetProfile("bad", 2, ("h",), directed_connectivity=((0, 1),))

    def test_validation_does_not_mutate_circuit_or_profile(self):
        circuit = Circuit(2).h(0).cx(0, 1)
        original = list(circuit.operations)
        target = TargetProfile("pair", 2, ("h", "cx"), connectivity=((0, 1),))
        validate_circuit_for_target(circuit, target)
        self.assertEqual(circuit.operations, original)
        self.assertEqual(target.native_gates, ("h", "cx"))

    def test_invalid_call_types_fail_closed(self):
        target = TargetProfile("pair", 2, ("h",))
        with self.assertRaises(TypeError):
            validate_circuit_for_target(object(), target)
        with self.assertRaises(TypeError):
            validate_circuit_for_target(Circuit(1), object())


if __name__ == "__main__":
    unittest.main()
