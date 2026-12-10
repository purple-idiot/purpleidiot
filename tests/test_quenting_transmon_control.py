"""Transmon control tests cover the shared contract and production solver path."""
import math
import unittest

from idiot.quenting.pulse import PulseSequence, PulseSimulator
from idiot.quenting.transmon_control import calibrate_transmon_drive
from idiot.quenting.transmon_spectrum import TransmonParameters, solve_transmon_spectrum


class _SpectrumFixture:
    schema_version = "1.0"
    eigenenergies_GHz = (0.0, 5.0, 9.7, 14.1)
    transition_frequencies_ghz = (5.0, 4.7, 4.4)
    frequency_unit = "GHz"
    converged = True
    convergence = ({"charge_cutoff": 8},)
    parameters = {"provenance": "deterministic test fixture"}

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "frequency_unit": self.frequency_unit,
            "eigenenergies_GHz": self.eigenenergies_GHz,
            "transition_frequencies_ghz": self.transition_frequencies_ghz,
            "convergence": self.convergence,
            "parameters": self.parameters,
            "converged": self.converged,
        }


class TransmonControlIntegrationTests(unittest.TestCase):
    def test_spectrum_transition_converts_into_existing_pulse_detuning(self):
        calibration = calibrate_transmon_drive(
            _SpectrumFixture(), drive_frequency_ghz=5.001, target=1
        )
        self.assertAlmostEqual(calibration.detuning_rad_per_us, 2 * math.pi, places=11)
        pulse = calibration.make_pulse(
            amplitude_rad_per_us=0.2, duration_us=0.25, phase_rad=0.1
        )
        self.assertEqual(pulse.target, 1)
        self.assertEqual(pulse.detuning_rad_per_us, calibration.detuning_rad_per_us)
        self.assertEqual(calibration.as_dict()["frequency_unit"], "GHz")
        self.assertEqual(
            calibration.as_dict()["spectrum_provenance"],
            _SpectrumFixture().parameters["provenance"],
        )

    def test_selected_higher_transition_and_on_resonance_are_explicit(self):
        calibration = calibrate_transmon_drive(
            _SpectrumFixture().as_dict(), drive_frequency_ghz=4.7, lower_level=1,
        )
        self.assertEqual(calibration.transition_frequency_ghz, 4.7)
        self.assertEqual(calibration.detuning_rad_per_us, 0.0)

    def test_actual_solver_output_flows_through_validation_and_simulation(self):
        spectrum = solve_transmon_spectrum(
            TransmonParameters(
                EJ_GHz=15.0, EC_GHz=0.3, provenance="synthetic end-to-end test",
                charge_cutoff=8,
            ),
            levels=4,
            convergence_tolerance_GHz=1e-8,
            max_charge_cutoff=16,
        )
        self.assertTrue(spectrum.converged)
        transition = spectrum.transition_frequencies_ghz[0]
        calibration = calibrate_transmon_drive(
            spectrum, drive_frequency_ghz=transition, target=0,
        )
        self.assertAlmostEqual(calibration.detuning_rad_per_us, 0.0, places=12)
        pulse = calibration.make_pulse(math.pi, duration_us=1.0)
        result = PulseSimulator().run(PulseSequence(1).add(pulse))
        self.assertAlmostEqual(abs(result.statevector[1]), 1.0, places=10)

    def test_adapter_rejects_tampered_transition_mapping(self):
        payload = _SpectrumFixture().as_dict()
        payload["transition_frequencies_ghz"] = (5.0, 4.8, 4.4)
        with self.assertRaisesRegex(ValueError, "adjacent eigenenergy difference"):
            calibrate_transmon_drive(payload, 5.0)

    def test_adapter_rejects_missing_contract_fields_and_unsupported_schema(self):
        payload = _SpectrumFixture().as_dict()
        for variant in (
            {key: value for key, value in payload.items() if key != "eigenenergies_GHz"},
            {**payload, "schema_version": "transmon-spectrum/1.0"},
            {**payload, "convergence": ()},
        ):
            with self.subTest(variant=variant):
                with self.assertRaises((TypeError, ValueError)):
                    calibrate_transmon_drive(variant, 5.0)

    def test_adapter_pulse_runs_through_existing_pulse_simulator(self):
        calibration = calibrate_transmon_drive(_SpectrumFixture(), drive_frequency_ghz=5.0)
        sequence = PulseSequence(1).add(
            calibration.make_pulse(math.pi, duration_us=1.0)
        )
        result = PulseSimulator().run(sequence)
        self.assertAlmostEqual(abs(result.statevector[1]), 1.0, places=12)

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
                with self.assertRaises(ValueError):
                    calibrate_transmon_drive(payload, 5.0)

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
