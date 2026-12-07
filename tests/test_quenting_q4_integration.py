import math
import unittest

from idiot import quenting


class QuentingQ4IntegrationReleaseGateTests(unittest.TestCase):
    def test_q4_integrated_distortion_constraints_interchange_and_schedule_simulation(self):
        # Q4.7 filtering feeds Q4.1 sampled envelopes without mutating the source.
        source = quenting.PulseEnvelope((1.0, 0.5, 0.0))
        filtered = quenting.PulseDistortionModel((0.8, 0.2)).apply(source)
        self.assertEqual(filtered.samples, (0.8, 0.6000000000000001, 0.1))
        self.assertEqual(source.samples, (1.0, 0.5, 0.0))

        # Q4.2/Q4.8 overlapping schedules, Q4.10 crosstalk and Q4.11 idle frame.
        schedule = (
            quenting.PulseSchedule(3, combine_same_qubit_drives=True)
            .add(quenting.Pulse(0, 1.0, 0.9, envelope=filtered), 0.0)
            .add(quenting.Pulse(0, 0.25, 0.6, phase_rad=math.pi / 2.0), 0.3)
            .add(quenting.Pulse(1, 0.5, 0.6), 0.3)
        )
        constraints = quenting.PulseConstraints(
            max_abs_amplitude_rad_per_us=1.0,
            min_duration_us=0.5,
            max_duration_us=1.0,
            max_schedule_duration_us=1.0,
            max_concurrent_drives=3,
            allowed_targets=(0, 1),
        )
        report = quenting.validate_pulse_schedule(schedule, constraints)
        self.assertTrue(report.valid, report.issues)
        self.assertEqual(report.peak_concurrent_drives, 3)

        encoded = schedule.to_json()
        restored = quenting.PulseSchedule.from_json(encoded)
        self.assertEqual(restored.to_json(), encoded)
        self.assertTrue(restored.combine_same_qubit_drives)

        initial = tuple(1.0 / math.sqrt(8.0) for _ in range(8))
        simulator = quenting.PulseSimulator()
        crosstalk = quenting.PulseCrosstalkModel((
            (0.0, 0.0, 0.15),
            (0.0, 0.0, 0.0),
            (0.0, 0.0, 0.0),
        ))
        result = simulator.run_schedule(
            restored,
            initial_state=initial,
            crosstalk_model=crosstalk,
            idle_detunings_rad_per_us=(0.0, 0.0, 0.2),
        )
        self.assertEqual(result.pulse_count, 3)
        self.assertTrue(math.isclose(result.duration_us, 0.9, abs_tol=1e-12))
        self.assertTrue(math.isclose(result.norm, 1.0, abs_tol=1e-10))

        round_trip = simulator.run_schedule(
            schedule,
            initial_state=initial,
            crosstalk_model=crosstalk,
            idle_detunings_rad_per_us=(0.0, 0.0, 0.2),
        )
        self.assertTrue(math.isclose(
            quenting.state_fidelity(result.statevector, round_trip.statevector),
            1.0, abs_tol=1e-12,
        ))

    def test_q4_optimizer_preserves_reference_evolution_and_calibration_scenarios(self):
        sequence = (
            quenting.PulseSequence(1)
            .add(quenting.Pulse(0, 0.8, 0.4, phase_rad=0.2, detuning_rad_per_us=0.1))
            .add(quenting.Pulse(0, 0.8, 0.6, phase_rad=0.2, detuning_rad_per_us=0.1))
        )
        optimized = quenting.optimize_pulse_sequence(sequence)
        simulator = quenting.PulseSimulator()
        original_result = simulator.run(sequence)
        optimized_result = simulator.run(optimized.sequence)
        self.assertEqual(optimized.optimized_pulse_count, 1)
        self.assertTrue(math.isclose(
            quenting.state_fidelity(original_result.statevector, optimized_result.statevector),
            1.0, abs_tol=1e-10,
        ))

        analysis = quenting.analyze_pulse_calibration_scenarios(
            sequence,
            (quenting.PulseCalibrationScenario(
                "explicit-amplitude-offset", (0.9, 0.9), (0.0, 0.0)
            ),),
        )
        self.assertEqual(len(analysis.scenarios), 1)
        self.assertLess(analysis.scenarios[0].fidelity_to_nominal, 1.0)

    def test_q4_timing_sensitivity_remains_explicit_and_schedule_compatible(self):
        schedule = (
            quenting.PulseSchedule(1, combine_same_qubit_drives=True)
            .add(quenting.Pulse(0, math.pi, 1.0), 0.0)
            .add(quenting.Pulse(0, math.pi, 1.0, phase_rad=math.pi / 2.0), 1.0)
        )
        analysis = quenting.analyze_pulse_timing_scenarios(
            schedule,
            (quenting.PulseTimingScenario(
                "explicit-overlap-offset", (0.0, -0.25), (1.0, 1.0)
            ),),
        )
        self.assertEqual(len(analysis.scenarios), 1)
        self.assertLess(analysis.scenarios[0].fidelity_to_nominal, 1.0)
        self.assertTrue(math.isclose(analysis.nominal_result.norm, 1.0, abs_tol=1e-10))


if __name__ == "__main__":
    unittest.main()
