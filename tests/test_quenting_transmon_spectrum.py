import math
import unittest

from idiot.quenting.transmon_spectrum import (
    TransmonParameters,
    solve_transmon_spectrum,
)


class TransmonSpectrumTests(unittest.TestCase):
    def test_charge_basis_matches_exact_zero_josephson_limit(self):
        parameters = TransmonParameters(
            EJ_GHz=0.0, EC_GHz=0.25, offset_charge_e=0.0,
            provenance="analytic zero-EJ regression fixture", charge_cutoff=2,
        )
        result = solve_transmon_spectrum(parameters, levels=4, max_charge_cutoff=2)
        self.assertEqual(result.eigenenergies_GHz, (0.0, 1.0, 1.0, 4.0))
        self.assertEqual(result.transition_frequencies_ghz, (1.0, 0.0, 3.0))
        self.assertFalse(result.converged)  # only one truncation was evaluated
        self.assertEqual(result.convergence[0].max_off_diagonal_GHz, 0.0)

    def test_transmon_spectrum_converges_and_agrees_with_leading_order_check(self):
        parameters = TransmonParameters(
            EJ_GHz=20.0, EC_GHz=0.25, offset_charge_e=0.0,
            provenance="synthetic numerical test fixture", charge_cutoff=4,
        )
        result = solve_transmon_spectrum(
            parameters, levels=4, convergence_tolerance_GHz=1e-9, max_charge_cutoff=12,
        )
        self.assertTrue(result.converged)
        self.assertGreaterEqual(len(result.convergence), 2)
        self.assertLessEqual(result.convergence[-1].max_level_change_GHz, 1e-9)
        self.assertLessEqual(result.convergence[-1].max_off_diagonal_GHz, 1e-12)
        # sqrt(8 EJ EC)-EC is used here only as a high-EJ/EC sanity check,
        # not as the solver or as a physical reference measurement.
        leading_order_f01 = math.sqrt(8 * 20.0 * 0.25) - 0.25
        self.assertAlmostEqual(result.transition_frequencies_ghz[0], leading_order_f01, delta=0.08)
        self.assertAlmostEqual(result.anharmonicity_GHz, -0.25, delta=0.04)
        self.assertEqual(result.frequency_unit, "GHz")
        self.assertEqual(result.as_dict()["parameters"]["provenance"], parameters.provenance)
        self.assertEqual(result.as_dict()["frequency_unit"], "GHz")
        self.assertEqual(result.schema_version, "1.0")
        self.assertEqual(result.as_dict()["schema_version"], "1.0")

    def test_charge_spectrum_respects_offset_charge_periodicity(self):
        params0 = TransmonParameters(15.0, 0.3, 0.17, "periodicity fixture", 9)
        params1 = TransmonParameters(15.0, 0.3, 1.17, "periodicity fixture", 10)
        first = solve_transmon_spectrum(params0, levels=3, max_charge_cutoff=14)
        second = solve_transmon_spectrum(params1, levels=3, max_charge_cutoff=15)
        self.assertTrue(first.converged)
        self.assertTrue(second.converged)
        for left, right in zip(first.eigenenergies_GHz, second.eigenenergies_GHz):
            self.assertAlmostEqual(left, right, places=8)

    def test_reflection_symmetry_about_half_offset_charge(self):
        positive = TransmonParameters(12.0, 0.35, 0.23, "reflection fixture", 10)
        reflected = TransmonParameters(12.0, 0.35, 0.77, "reflection fixture", 10)
        left = solve_transmon_spectrum(positive, levels=3, max_charge_cutoff=14)
        right = solve_transmon_spectrum(reflected, levels=3, max_charge_cutoff=14)
        for a, b in zip(left.eigenenergies_GHz, right.eigenenergies_GHz):
            self.assertAlmostEqual(a, b, places=9)

    def test_invalid_parameters_and_requests_are_rejected(self):
        for kwargs in (
            {"EJ_GHz": float("nan"), "EC_GHz": 1.0, "provenance": "x"},
            {"EJ_GHz": 1.0, "EC_GHz": 0.0, "provenance": "x"},
            {"EJ_GHz": 1.0, "EC_GHz": 1.0, "offset_charge_e": float("inf"), "provenance": "x"},
            {"EJ_GHz": 1.0, "EC_GHz": 1.0, "provenance": " "},
            {"EJ_GHz": 1.0, "EC_GHz": 1.0, "provenance": "x", "charge_cutoff": True},
        ):
            with self.assertRaises(ValueError):
                TransmonParameters(**kwargs)
        good = TransmonParameters(10.0, 0.3, provenance="validation fixture")
        self.assertEqual(TransmonParameters(10.0, 0.3, -0.2, "signed offset fixture").offset_charge_e, -0.2)
        for kwargs in (
            {"levels": 1},
            {"levels": True},
            {"convergence_tolerance_GHz": 0},
            {"max_charge_cutoff": 7},
        ):
            with self.assertRaises(ValueError):
                solve_transmon_spectrum(good, **kwargs)


if __name__ == "__main__":
    unittest.main()
