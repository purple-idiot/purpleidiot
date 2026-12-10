import unittest

from idiot.quenting.transmon_physics import transmon_spectrum


class TransmonSpectrumTests(unittest.TestCase):
    def test_transmon_has_positive_transition_and_negative_anharmonicity(self):
        result = transmon_spectrum(15.0, 0.25, charge_cutoff=12)
        self.assertGreater(result.transition_frequencies_GHz[0], 0.0)
        self.assertLess(result.anharmonicity_GHz, 0.0)
        self.assertTrue(result.converged)
        self.assertAlmostEqual(result.anharmonicity_GHz * 1000.0,
                               result.as_dict()["anharmonicity_MHz"])

    def test_charge_offset_is_explicit_and_changes_spectrum(self):
        zero = transmon_spectrum(8.0, 0.8, charge_offset=0.0, charge_cutoff=12)
        half = transmon_spectrum(8.0, 0.8, charge_offset=0.5, charge_cutoff=12)
        self.assertNotAlmostEqual(
            zero.transition_frequencies_GHz[0],
            half.transition_frequencies_GHz[0],
            places=7,
        )

    def test_result_is_deterministic(self):
        first = transmon_spectrum(18.0, 0.3, charge_cutoff=14)
        second = transmon_spectrum(18.0, 0.3, charge_cutoff=14)
        self.assertEqual(first.as_dict(), second.as_dict())

    def test_rejects_invalid_energy_and_cutoff(self):
        with self.assertRaisesRegex(ValueError, "EJ_GHz"):
            transmon_spectrum(0.0, 0.25)
        with self.assertRaisesRegex(ValueError, "EC_GHz"):
            transmon_spectrum(10.0, -0.1)
        with self.assertRaisesRegex(ValueError, "charge_cutoff"):
            transmon_spectrum(10.0, 0.25, charge_cutoff=2)

    def test_rejects_nonfinite_charge_offset(self):
        with self.assertRaisesRegex(ValueError, "charge_offset"):
            transmon_spectrum(10.0, 0.25, charge_offset=float("nan"))


if __name__ == "__main__":
    unittest.main()
