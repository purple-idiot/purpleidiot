import json
import unittest

from idiot.quenting import (
    DieYieldObservation,
    ManufacturingProcessAnalytics,
    ProcessMeasurement,
)


class ManufacturingProcessAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.analytics = ManufacturingProcessAnalytics()

    def add_measurements(self, values, metric="etch_depth", unit="nm"):
        for index, value in enumerate(values):
            self.analytics.add_measurement(ProcessMeasurement.create(
                "M-{}".format(index + 1), metric, value, unit,
                "2026-12-07T10:{:02d}:00Z".format(index),
                "metrology:RUN-{}".format(index + 1), "user_measurement",
                lot_reference="LOT-42", wafer_reference="W-03",
                process_step_reference="STEP-ETCH",
                metadata={"tool": "METRO-1"},
            ))

    def test_measurement_validation_and_append_only_ids(self):
        measurement = ProcessMeasurement.create(
            "M-1", "etch_depth", 10.0, "nm", "2026-12-07T10:00:00Z",
            "metrology:1", "measured",
        )
        self.analytics.add_measurement(measurement)
        with self.assertRaises(ValueError):
            self.analytics.add_measurement(measurement)
        with self.assertRaises(ValueError):
            ProcessMeasurement.create(
                "M-BAD", "etch_depth", float("nan"), "nm",
                "2026-12-07T10:00:00Z", "source",
            )
        with self.assertRaises(ValueError):
            ProcessMeasurement.create(
                "M-BAD", "etch_depth", 1, "nm", "2026-12-07T10:00:00",
                "source",
            )
        with self.assertRaises(ValueError):
            ProcessMeasurement.create(
                "M-BAD", "etch_depth", 1, "nm", "2026-12-07T10:00:00Z",
                "source", metadata={"bad": float("inf")},
            )

    def test_control_chart_limits_and_explicit_rules(self):
        self.add_measurements([1, 2, 3, 4, 5, 6, 7, 8, 9])
        report = self.analytics.control_chart(
            rules=("point_beyond_3sigma", "six_trending")
        )
        self.assertEqual(report.metric, "etch_depth")
        self.assertEqual(report.unit, "nm")
        self.assertEqual(len(report.measurement_ids), 9)
        self.assertAlmostEqual(report.center_line, 5.0)
        self.assertGreater(report.upper_control_limit, report.center_line)
        self.assertIn("six_trending", {item.rule for item in report.signals})
        self.assertIn("point_beyond_3sigma", {item.rule for item in report.signals})
        self.assertEqual(report.evidence_classifications, ("user_measurement",))

    def test_control_chart_rejects_mixed_units_and_unknown_rules(self):
        self.add_measurements([1, 2, 3])
        self.analytics.add_measurement(ProcessMeasurement.create(
            "M-4", "etch_depth", 4, "um", "2026-12-07T11:00:00Z", "source",
        ))
        with self.assertRaises(ValueError):
            self.analytics.control_chart()
        with self.assertRaises(ValueError):
            self.analytics.control_chart(measurement_ids=("M-1", "M-2"), rules=("invented",))

    def test_capability_requires_limits_and_reports_overall_sigma_method(self):
        self.add_measurements([9.8, 10.0, 10.1, 9.9, 10.2])
        report = self.analytics.capability(9.0, 11.0)
        self.assertAlmostEqual(report.mean, 10.0)
        self.assertGreater(report.cp, 0.0)
        self.assertGreater(report.cpk, 0.0)
        self.assertEqual(report.sigma_method, "overall_sample_standard_deviation")
        with self.assertRaises(ValueError):
            self.analytics.capability(11.0, 9.0)
        with self.assertRaises(ValueError):
            self.analytics.capability(9.0, 11.0, measurement_ids=("M-1",))

    def test_yield_counts_and_wilson_confidence_interval(self):
        outcomes = ["pass"] * 8 + ["fail", "scrap"]
        for index, outcome in enumerate(outcomes):
            self.analytics.add_yield_observation(DieYieldObservation.create(
                "Y-{}".format(index), "die:D{}".format(index), "LOT-42",
                outcome, "2026-12-07T12:{:02d}:00Z".format(index),
                "final-test:{}".format(index), "hardware_observation",
            ))
        report = self.analytics.yield_summary("LOT-42", 0.95)
        self.assertEqual(report.total_units, 10)
        self.assertEqual(report.pass_count, 8)
        self.assertEqual(report.fail_count, 1)
        self.assertEqual(report.scrap_count, 1)
        self.assertAlmostEqual(report.yield_fraction, 0.8)
        self.assertLess(report.confidence_interval[0], 0.8)
        self.assertGreater(report.confidence_interval[1], 0.8)

    def test_yield_observations_are_unique_per_subject(self):
        item = DieYieldObservation.create(
            "Y-1", "die:D1", "LOT-1", "pass",
            "2026-12-07T12:00:00Z", "test:1", "measured",
        )
        self.analytics.add_yield_observation(item)
        with self.assertRaises(ValueError):
            self.analytics.add_yield_observation(DieYieldObservation.create(
                "Y-2", "die:D1", "LOT-2", "fail",
                "2026-12-07T12:01:00Z", "test:2", "measured",
            ))

    def test_canonical_round_trip_and_tamper_detection(self):
        self.add_measurements([1.0, 1.2, 0.9])
        self.analytics.add_yield_observation(DieYieldObservation.create(
            "Y-1", "die:D1", "LOT-42", "pass",
            "2026-12-07T12:00:00Z", "test:1", "user_measurement",
        ))
        serialized = self.analytics.export_json()
        restored = ManufacturingProcessAnalytics.restore_json(serialized)
        self.assertEqual(restored.export_json(), serialized)
        self.assertTrue(restored.validate()["valid"])
        envelope = json.loads(serialized)
        envelope["payload"]["measurements"][0]["value"] = 999
        with self.assertRaises(ValueError):
            ManufacturingProcessAnalytics.restore_json(json.dumps(envelope))

    def test_confidence_level_validation(self):
        self.analytics.add_yield_observation(DieYieldObservation.create(
            "Y-1", "die:D1", "LOT-1", "pass",
            "2026-12-07T12:00:00Z", "test:1", "measured",
        ))
        with self.assertRaises(ValueError):
            self.analytics.yield_summary(confidence_level=1.0)


if __name__ == "__main__":
    unittest.main()
