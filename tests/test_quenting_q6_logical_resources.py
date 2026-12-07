import unittest

from idiot.quenting import (
    LOGICAL_RESOURCE_SCHEMA_VERSION,
    estimate_logical_resources,
)


class LogicalResourceEstimationTests(unittest.TestCase):
    def estimate(self, **overrides):
        values = {
            "logical_qubits": 10,
            "physical_error_rate": 0.001,
            "target_block_error_rate": 0.001,
            "code_family": "rotated_surface_code",
            "threshold_error_rate": 0.01,
            "logical_error_prefactor": 0.1,
            "area_coefficient": 2.0,
            "linear_coefficient": 1.0,
            "constant_overhead": 4.0,
            "min_distance": 3,
            "max_distance": 51,
            "model_provenance": "synthetic Q6.6 acceptance fixture v1",
        }
        values.update(overrides)
        return estimate_logical_resources(**values)

    def test_selects_smallest_odd_distance_meeting_block_target(self):
        result = self.estimate()
        self.assertTrue(result.target_met)
        self.assertGreaterEqual(result.code_distance, 3)
        self.assertEqual(result.code_distance % 2, 1)
        self.assertLessEqual(result.estimated_block_error_rate,
                             result.target_block_error_rate)
        self.assertAlmostEqual(
            result.estimated_block_error_rate,
            1.0 - (1.0 - result.estimated_logical_error_per_qubit) ** 10,
        )
        if result.code_distance > 3:
            prior_error = 0.1 * (0.001 / 0.01) ** ((result.code_distance - 1) / 2.0)
            prior_block = 1.0 - (1.0 - prior_error) ** 10
            self.assertGreater(prior_block, result.target_block_error_rate)

    def test_physical_overhead_and_serialization(self):
        result = self.estimate()
        expected_per_patch = int(__import__("math").ceil(
            2.0 * result.code_distance ** 2 + result.code_distance + 4.0
        ))
        self.assertEqual(result.physical_qubits_per_logical_qubit, expected_per_patch)
        self.assertEqual(result.total_physical_qubits, 10 * expected_per_patch)
        self.assertEqual(result.as_dict()["schema_version"], LOGICAL_RESOURCE_SCHEMA_VERSION)
        self.assertEqual(result.model_provenance, "synthetic Q6.6 acceptance fixture v1")

    def test_more_demanding_target_never_reduces_distance_or_resources(self):
        relaxed = self.estimate(target_block_error_rate=0.01)
        strict = self.estimate(target_block_error_rate=0.00001)
        self.assertGreaterEqual(strict.code_distance, relaxed.code_distance)
        self.assertGreaterEqual(strict.total_physical_qubits, relaxed.total_physical_qubits)

    def test_higher_physical_error_never_reduces_distance(self):
        low = self.estimate(physical_error_rate=0.0005)
        high = self.estimate(physical_error_rate=0.002)
        self.assertGreaterEqual(high.code_distance, low.code_distance)

    def test_reports_unmet_target_at_max_distance_without_false_success(self):
        result = self.estimate(
            physical_error_rate=0.009,
            max_distance=5,
            target_block_error_rate=1e-12,
        )
        self.assertFalse(result.target_met)
        self.assertEqual(result.code_distance, 5)
        self.assertGreater(result.estimated_block_error_rate,
                           result.target_block_error_rate)

    def test_zero_physical_error_uses_minimum_distance(self):
        result = self.estimate(physical_error_rate=0.0)
        self.assertEqual(result.code_distance, 3)
        self.assertEqual(result.estimated_logical_error_per_qubit, 0.0)
        self.assertEqual(result.estimated_block_error_rate, 0.0)

    def test_invalid_inputs_fail_closed(self):
        cases = [
            {"logical_qubits": 0},
            {"logical_qubits": True},
            {"physical_error_rate": 0.01},
            {"physical_error_rate": -0.1},
            {"target_block_error_rate": 1.0},
            {"threshold_error_rate": 0.0},
            {"code_family": "surface-code"},
            {"code_family": None},
            {"logical_error_prefactor": 0.0},
            {"area_coefficient": -1.0},
            {"linear_coefficient": -1.0},
            {"min_distance": 4},
            {"max_distance": 4},
            {"min_distance": 7, "max_distance": 5},
            {"model_provenance": ""},
        ]
        for override in cases:
            with self.subTest(override=override):
                with self.assertRaises(ValueError):
                    self.estimate(**override)


if __name__ == "__main__":
    unittest.main()
