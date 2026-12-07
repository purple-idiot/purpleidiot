"""Q9.2 weighted fit, confidence interval and diagnostics tests."""
import math
import unittest

from idiot.quenting.characterization import DecaySample
from idiot.quenting.statistical_analysis import (
    StatisticalCharacterizationAnalyzer,
    _student_t_critical,
)


class StatisticalCharacterizationTests(unittest.TestCase):
    def setUp(self):
        self.analyzer = StatisticalCharacterizationAnalyzer()

    def test_student_t_critical_values_match_reference_values(self):
        self.assertAlmostEqual(_student_t_critical(0.95, 1), 12.706204736, places=6)
        self.assertAlmostEqual(_student_t_critical(0.95, 10), 2.228138852, places=6)
        self.assertAlmostEqual(_student_t_critical(0.99, 30), 2.749995654, places=6)

    def test_unweighted_linear_fit_recovers_line_and_uncertainty(self):
        result = self.analyzer.fit_weighted_linear(
            (0, 1, 2, 3, 4), (3, 5, 7, 9, 11)
        )
        self.assertAlmostEqual(result.slope, 2.0)
        self.assertAlmostEqual(result.intercept, 3.0)
        self.assertAlmostEqual(result.r_squared, 1.0)
        self.assertEqual(result.sample_count, 5)
        self.assertEqual(result.degrees_of_freedom, 3)
        self.assertEqual(result.weighting, "unweighted")
        self.assertEqual(result.slope_confidence_interval[0], 2.0)
        self.assertEqual(result.slope_confidence_interval[1], 2.0)

    def test_weighted_linear_fit_uses_supplied_measurement_uncertainties(self):
        result = self.analyzer.fit_weighted_linear(
            (0, 1, 2, 3, 4), (1.0, 3.1, 4.9, 7.2, 8.8),
            sigma_y=(0.1, 0.2, 0.2, 0.5, 0.5),
        )
        self.assertEqual(result.weighting, "known_standard_deviation")
        self.assertGreater(result.slope_standard_error, 0.0)
        self.assertLess(result.slope_confidence_interval[0], result.slope)
        self.assertGreater(result.slope_confidence_interval[1], result.slope)
        self.assertGreaterEqual(result.max_abs_standardized_residual, 0.0)
        self.assertGreaterEqual(result.chi_square, 0.0)

    def test_weighted_exponential_fit_recovers_time_constant_and_interval(self):
        tau = 42.0
        samples = tuple(
            DecaySample(time, 1.7 * math.exp(-time / tau))
            for time in (0, 5, 10, 20, 30, 45, 60)
        )
        fit = self.analyzer.fit_exponential_decay(samples)
        self.assertAlmostEqual(fit.time_constant_us, tau, places=8)
        self.assertAlmostEqual(fit.amplitude, 1.7, places=8)
        self.assertEqual(fit.sample_count, 7)
        self.assertEqual(fit.weighting, "unweighted")
        self.assertLessEqual(fit.time_constant_confidence_interval_us[0], tau)
        self.assertGreaterEqual(fit.time_constant_confidence_interval_us[1], tau)
        self.assertAlmostEqual(fit.r_squared, 1.0)

    def test_exponential_fit_propagates_known_signal_uncertainties(self):
        samples = tuple(
            DecaySample(time, 2.0 * math.exp(-time / 30.0) * (1.0 + offset))
            for time, offset in zip((0, 5, 10, 15, 20), (0.0, 0.01, -0.01, 0.015, -0.005))
        )
        uncertainties = tuple(item.signal * relative for item, relative in zip(
            samples, (0.02, 0.03, 0.03, 0.05, 0.08)
        ))
        fit = self.analyzer.fit_exponential_decay(samples, uncertainties)
        self.assertEqual(fit.weighting, "known_standard_deviation")
        self.assertGreater(fit.time_constant_standard_error_us, 0.0)
        self.assertGreater(fit.reduced_chi_square, 0.0)

    def test_aicc_model_selection_identifies_trend_and_constant_data(self):
        trend = self.analyzer.compare_constant_and_linear(
            (0, 1, 2, 3, 4, 5), (1, 3, 5, 7, 9, 11)
        )
        self.assertEqual(trend.selected_model, "linear")
        constant = self.analyzer.compare_constant_and_linear(
            (0, 1, 2, 3, 4, 5), (4.0, 4.1, 3.9, 4.0, 4.05, 3.95)
        )
        self.assertEqual(constant.selected_model, "constant")
        self.assertGreaterEqual(trend.delta_aicc, 0.0)

    def test_aicc_model_selection_requires_sufficient_data_and_valid_weights(self):
        with self.assertRaisesRegex(ValueError, "at least five"):
            self.analyzer.compare_constant_and_linear((0, 1, 2, 3), (1, 2, 3, 4))
        with self.assertRaisesRegex(ValueError, "positive"):
            self.analyzer.compare_constant_and_linear(
                (0, 1, 2, 3, 4), (1, 2, 3, 4, 5), (1, 1, 0, 1, 1)
            )

    def test_invalid_data_and_model_diagnostics_fail_clearly(self):
        with self.assertRaisesRegex(ValueError, "at least three"):
            self.analyzer.fit_weighted_linear((1, 2), (3, 4))
        with self.assertRaisesRegex(ValueError, "identical"):
            self.analyzer.fit_weighted_linear((1, 1, 1), (1, 2, 3))
        with self.assertRaisesRegex(ValueError, "equal lengths"):
            self.analyzer.fit_weighted_linear((1, 2, 3), (1, 2))
        with self.assertRaisesRegex(ValueError, "positive"):
            self.analyzer.fit_weighted_linear((1, 2, 3), (1, 2, 3), (1, 0, 1))
        with self.assertRaisesRegex(ValueError, "decaying"):
            self.analyzer.fit_exponential_decay((
                DecaySample(0, 1), DecaySample(1, 2), DecaySample(2, 3)
            ))

    def test_confidence_level_validation_and_json_serialization(self):
        for confidence in (0, 1, float("nan")):
            with self.subTest(confidence=confidence):
                with self.assertRaises(ValueError):
                    self.analyzer.fit_weighted_linear((0, 1, 2), (1, 2, 3),
                                                      confidence_level=confidence)
        fit = self.analyzer.fit_weighted_linear((0, 1, 2), (1, 2.1, 2.9))
        payload = fit.as_dict()
        self.assertEqual(payload["sample_count"], 3)
        self.assertEqual(payload["confidence_level"], 0.95)


if __name__ == "__main__":
    unittest.main()
