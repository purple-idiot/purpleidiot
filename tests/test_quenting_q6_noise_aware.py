import unittest

from idiot.quenting import Circuit, compare_compilation_noise


class NoiseAwareCompilationTests(unittest.TestCase):
    def test_candidate_comparison_uses_explicit_gate_error_model(self):
        source = Circuit(1).h(0).h(0)
        candidate = Circuit(1).x(0)
        report = compare_compilation_noise(
            source, candidate, {"h": 0.02, "x": 0.005},
            {"h": 0.001, "x": 0.0005},
            {"h": 3.0, "x": 1.0},
            provenance="synthetic acceptance fixture v1",
        )
        self.assertAlmostEqual(report.source_expected_success, 0.98 ** 2)
        self.assertAlmostEqual(report.candidate_expected_success, 0.995)
        self.assertAlmostEqual(report.expected_success_delta, 0.995 - 0.98 ** 2)
        self.assertEqual(report.source_gate_count, 2)
        self.assertEqual(report.candidate_gate_count, 1)
        self.assertEqual(report.provenance, "synthetic acceptance fixture v1")
        self.assertEqual(report.as_dict()["schema_version"], "1.0")

    def test_identical_circuits_have_zero_delta(self):
        circuit = Circuit(1).rx(0, 0.2).rz(0, 0.1)
        report = compare_compilation_noise(circuit, circuit.copy(),
                                           {"rx": 0.01, "rz": 0.02})
        self.assertAlmostEqual(report.expected_success_delta, 0.0)
        self.assertAlmostEqual(report.expected_error_delta, 0.0)

    def test_missing_gate_model_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "missing explicit error rates"):
            compare_compilation_noise(Circuit(1).h(0), Circuit(1).x(0), {"h": 0.01})

    def test_invalid_probability_and_uncertainty_rejected(self):
        circuit = Circuit(1).x(0)
        with self.assertRaises(ValueError):
            compare_compilation_noise(circuit, circuit, {"x": 1.0})
        with self.assertRaises(ValueError):
            compare_compilation_noise(circuit, circuit, {"x": 0.1}, {"x": 0.2})

    def test_cost_metadata_is_explicit_and_validated(self):
        circuit = Circuit(1).x(0)
        report = compare_compilation_noise(circuit, circuit, {"x": 0.01},
                                           gate_costs={"x": 2.5})
        self.assertEqual(report.gate_costs[0].gate, "x")
        with self.assertRaises(ValueError):
            compare_compilation_noise(circuit, circuit, {"x": 0.01},
                                       gate_costs={"x": -1})


if __name__ == "__main__":
    unittest.main()
