"""Independent numerical checks for the transmon charge-basis solver.

The oracle below uses Sturm-count bisection for a symmetric tridiagonal
Hamiltonian. It intentionally does not call the production eigensolver.
"""
import unittest

from idiot.quenting.transmon_spectrum import (
    TransmonParameters,
    solve_transmon_spectrum,
)


def _sturm_count_below(diagonal, off_diagonal, value):
    """Count eigenvalues below value via LDL pivots of H - value*I."""
    tiny = 1e-30
    pivot = diagonal[0] - value
    count = int(pivot < 0)
    if abs(pivot) < tiny:
        pivot = -tiny if pivot < 0 else tiny
    for index in range(1, len(diagonal)):
        pivot = diagonal[index] - value - off_diagonal ** 2 / pivot
        count += int(pivot < 0)
        if abs(pivot) < tiny:
            pivot = -tiny if pivot < 0 else tiny
    return count


def _independent_transmon_levels(EJ_GHz, EC_GHz, offset_charge_e,
                                 cutoff, levels):
    """Find low eigenvalues using Sturm bisection, independent of Jacobi."""
    charges = tuple(range(-cutoff, cutoff + 1))
    diagonal = tuple(4.0 * EC_GHz * (n - offset_charge_e) ** 2
                     for n in charges)
    off_diagonal = -EJ_GHz / 2.0
    # Gershgorin bounds count both neighboring off-diagonal entries.
    lower = min(diagonal) - 2.0 * abs(off_diagonal) - 1.0
    upper = max(diagonal) + 2.0 * abs(off_diagonal) + 1.0
    values = []
    for target in range(levels):
        lo, hi = lower, upper
        for _ in range(100):
            middle = (lo + hi) / 2.0
            if _sturm_count_below(diagonal, off_diagonal, middle) <= target:
                lo = middle
            else:
                hi = middle
        values.append((lo + hi) / 2.0)
    return tuple(values)


class TransmonIndependentVerificationTests(unittest.TestCase):
    def test_zero_josephson_energy_matches_exact_charge_parabola(self):
        params = TransmonParameters(
            EJ_GHz=0.0, EC_GHz=1.0, offset_charge_e=0.25,
            provenance="analytic-test-fixture", charge_cutoff=4,
        )
        result = solve_transmon_spectrum(
            params, levels=4, convergence_tolerance_GHz=1e-12,
            max_charge_cutoff=5,
        )
        self.assertEqual(result.eigenenergies_GHz, (0.25, 2.25, 6.25, 12.25))
        self.assertTrue(result.converged)
        self.assertEqual(result.frequency_unit, "GHz")
        self.assertEqual(result.parameters.provenance, "analytic-test-fixture")

    def test_spectrum_matches_independent_sturm_reference(self):
        params = TransmonParameters(
            EJ_GHz=15.0, EC_GHz=0.35, offset_charge_e=0.17,
            provenance="independent-sturm-fixture", charge_cutoff=8,
        )
        result = solve_transmon_spectrum(
            params, levels=5, convergence_tolerance_GHz=1e-9,
            max_charge_cutoff=16,
        )
        reference = _independent_transmon_levels(
            params.EJ_GHz, params.EC_GHz, params.offset_charge_e,
            result.convergence[-1].charge_cutoff, 5,
        )
        for actual, expected in zip(result.eigenenergies_GHz, reference):
            self.assertAlmostEqual(actual, expected, delta=2e-8)
        expected_transitions = tuple(reference[i + 1] - reference[i]
                                     for i in range(4))
        for actual, expected in zip(result.transition_frequencies_ghz,
                                    expected_transitions):
            self.assertAlmostEqual(actual, expected, delta=3e-8)

    def test_cutoff_convergence_is_explicit_and_within_tolerance(self):
        tolerance = 1e-8
        result = solve_transmon_spectrum(
            TransmonParameters(20.0, 0.3, provenance="convergence-fixture",
                              charge_cutoff=4),
            levels=4, convergence_tolerance_GHz=tolerance,
            max_charge_cutoff=18,
        )
        self.assertTrue(result.converged)
        self.assertGreaterEqual(len(result.convergence), 2)
        self.assertLessEqual(result.convergence[-1].max_level_change_GHz,
                             tolerance)
        self.assertLessEqual(result.convergence[-1].max_off_diagonal_GHz,
                             result.eigensolver_tolerance_GHz)
        cutoffs = [item.charge_cutoff for item in result.convergence]
        self.assertEqual(cutoffs, sorted(set(cutoffs)))

    def test_unconverged_cutoff_does_not_claim_convergence(self):
        result = solve_transmon_spectrum(
            TransmonParameters(25.0, 0.25, provenance="bounded-fixture",
                              charge_cutoff=2),
            levels=3, convergence_tolerance_GHz=1e-14,
            max_charge_cutoff=2,
        )
        self.assertFalse(result.converged)
        self.assertIsNone(result.convergence[0].max_level_change_GHz)

    def test_invalid_parameters_and_solver_limits_are_rejected(self):
        for args in (
                (float("nan"), 0.3, 0.0, "source", 4),
                (1.0, 0.0, 0.0, "source", 4),
                (1.0, 0.3, float("inf"), "source", 4),
                (1.0, 0.3, 0.0, "", 4),
                (1.0, 0.3, 0.0, "source", True)):
            with self.subTest(args=args):
                with self.assertRaises((TypeError, ValueError)):
                    TransmonParameters(*args)
        params = TransmonParameters(10.0, 0.4, provenance="validation",
                                    charge_cutoff=3)
        for kwargs in ({"levels": 1}, {"levels": 8},
                       {"max_charge_cutoff": 2},
                       {"convergence_tolerance_GHz": 0.0},
                       {"eigensolver_tolerance_GHz": float("nan")}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    solve_transmon_spectrum(params, **kwargs)

    def test_serialized_result_retains_explicit_units_and_convergence(self):
        result = solve_transmon_spectrum(
            TransmonParameters(12.0, 0.4, provenance="serialization-fixture"),
            levels=3,
        )
        payload = result.as_dict()
        self.assertEqual(payload["energy_unit"], "GHz (E/h)")
        self.assertEqual(payload["frequency_unit"], "GHz")
        self.assertEqual(payload["parameters"]["provenance"],
                         "serialization-fixture")
        self.assertIn("convergence", payload)
        self.assertEqual(len(payload["transition_frequencies_ghz"]), 2)


if __name__ == "__main__":
    unittest.main()
