"""Focused contract tests use deterministic spectrum fixtures, not a simulator."""
import math
import unittest

from idiot.quenting.pulse import PulseSequence, PulseSimulator
from idiot.quenting.transmon_control import calibrate_transmon_drive


class _SpectrumFixture:
    schema_version = "transmon-spectrum/1.0"

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "frequency_unit": "GHz",
            "transition_frequencies_ghz": (5.0, 4.7, 4.4),
            "provenance": {"source": "deterministic test fixture", "EJ_GHz": 15.0},
            "converged": True,
        }


class TransmonControlIntegrationTests(unittest.TestCase):
    def test_spectrum_transition_converts_into_existing_pulse_detuning(self):
        calibration = calibrate_transmon_drive(
            _SpectrumFixture(), drive_frequency_ghz=5.001, target=1
        )
        self.assertAlmostEqual(
            calibration.detuning_rad_per_us,
            2 * math.pi,
            places=11,
        )
        pulse = calibration.make_pulse(
            amplitude_rad_per_us=0.2, duration_us=0.25, phase_rad=0.1
        )
        self.assertEqual(pulse.target, 1)
        self.assertEqual(pulse.detuning_rad_per_us, calibration.detuning_rad_per_us)
        self.assertEqual(calibration.as_dict()["frequency_unit"], "GHz")
        self.assertEqual(
            calibration.as_dict()["spectrum_provenance"],
            _SpectrumFixture().as_dict()["provenance"],
        )

    def test_selected_higher_transition_and_on_resonance_are_explicit(self):
        calibration = calibrate_transmon_drive(
            _SpectrumFixture().as_dict(), drive_frequency_ghz=4.7,
            lower_level=1,
        )
        self.assertEqual(calibration.transition_frequency_ghz, 4.7)
        self.assertEqual(calibration.detuning_rad_per_us, 0.0)

    def test_adapter_pulse_runs_through_existing_pulse_simulator(self):
        calibration = calibrate_transmon_drive(
            _SpectrumFixture(), drive_frequency_ghz=5.0
        )
        sequence = PulseSequence(1).add(
            calibration.make_pulse(math.pi, duration_us=1.0)
        )
        result = PulseSimulator().run(sequence)
        self.assertAlmostEqual(abs(result.statevector[1]), 1.0, places=12)

    def test_invalid_or_untraceable_spectrum_is_rejected(self):
        base = _SpectrumFixture().as_dict()
        variants = [
            ({**base, "frequency_unit": "MHz"}, 0, ValueError),
            ({**base, "transition_frequencies_ghz": ()}, 0, ValueError),
            ({**base, "provenance": None}, 0, ValueError),
            ({**base, "schema_version": None}, 0, ValueError),
            (base, 3, ValueError),
            ({**base, "transition_frequencies_ghz": (float("nan"),)}, 0, ValueError),
        ]
        for payload, level, error in variants:
            with self.subTest(payload=payload, level=level):
                with self.assertRaises(error):
                    calibrate_transmon_drive(payload, 5.0, lower_level=level)

    def test_unconverged_or_missing_convergence_cannot_create_pulse(self):
        base = _SpectrumFixture().as_dict()
        variants = (
            {**base, "converged": False},
            {key: value for key, value in base.items() if key != "converged"},
            {**base, "converged": None},
            {**base, "converged": 1},
        )
        for payload in variants:
            with self.subTest(converged=payload.get("converged", "missing")):
                with self.assertRaisesRegex(ValueError, "numerical convergence"):
                    calibration = calibrate_transmon_drive(payload, 5.0)
                    calibration.make_pulse(math.pi, duration_us=1.0)

    def test_frequency_and_target_validation(self):
        for drive in (0.0, float("inf"), True):
            with self.subTest(drive=drive):
                with self.assertRaises(ValueError):
                    calibrate_transmon_drive(_SpectrumFixture(), drive)
        with self.assertRaises(ValueError):
            calibrate_transmon_drive(_SpectrumFixture(), 5.0, target=-1)
        with self.assertRaises(ValueError):
            calibrate_transmon_drive(_SpectrumFixture(), 5.0, lower_level=True)


if __name__ == "__main__":
    unittest.main()
