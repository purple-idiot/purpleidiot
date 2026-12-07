"""Q9.3 immutable calibration lifecycle, approval, rollback and drift tests."""
import unittest

from idiot.quenting import (
    CalibrationLifecycle, CalibrationRecord, CalibrationSet,
)


class CalibrationLifecycleTests(unittest.TestCase):
    def make_set(self, value=85.0, unit="us", timestamp="2026-12-07T08:00:00Z"):
        return CalibrationSet().add(CalibrationRecord(
            parameter="t1", value=value, unit=unit, uncertainty=2.0,
            method="exponential_decay_fit", source="synthetic fixture",
            timestamp_utc=timestamp))

    def setUp(self):
        self.lifecycle = CalibrationLifecycle()
        self.first = self.lifecycle.create_revision(
            self.make_set(), "operator-a", "initial measured baseline",
            "2026-12-07T08:00:00Z")
        self.lifecycle.approve(self.first.revision_id, "reviewer-a",
                               "2026-12-07T08:10:00Z")
        self.lifecycle.activate(self.first.revision_id)
        self.second = self.lifecycle.create_revision(
            self.make_set(100.0, timestamp="2026-12-07T09:00:00Z"),
            "operator-b", "updated measured calibration",
            "2026-12-07T09:00:00Z")

    def test_revision_is_content_addressed_and_immutable_in_history(self):
        self.assertEqual(len(self.lifecycle.revisions()), 2)
        self.assertEqual(self.first.parent_revision_id, None)
        self.assertEqual(self.second.parent_revision_id, self.first.revision_id)
        self.assertEqual(self.first.as_dict()["calibration_set"]["records"][0]["value"], 85.0)
        with self.assertRaisesRegex(TypeError, "immutable"):
            self.first.calibration_set["records"][0]["value"] = 1.0
        with self.assertRaisesRegex(TypeError, "immutable"):
            self.first.calibration_set["records"].append({})
        self.assertEqual(len(self.first.revision_id), 64)

    def test_revision_rejects_tampered_content(self):
        payload = self.first.as_dict()
        payload["reason"] = "tampered"
        from idiot.quenting.calibration_lifecycle import CalibrationRevision
        with self.assertRaisesRegex(ValueError, "does not match"):
            CalibrationRevision(**payload)

    def test_activation_requires_latest_approval(self):
        with self.assertRaisesRegex(ValueError, "requires a latest approved"):
            self.lifecycle.activate(self.second.revision_id)
        self.lifecycle.reject(self.second.revision_id, "reviewer-b",
                              "2026-12-07T09:10:00Z", "needs review")
        with self.assertRaisesRegex(ValueError, "requires a latest approved"):
            self.lifecycle.activate(self.second.revision_id)
        self.lifecycle.approve(self.second.revision_id, "reviewer-c",
                                "2026-12-07T09:20:00Z", "accepted")
        self.lifecycle.activate(self.second.revision_id)
        self.assertEqual(self.lifecycle.active_revision_id, self.second.revision_id)

    def test_compare_reports_value_and_uncertainty_deltas(self):
        result = self.lifecycle.compare(self.first.revision_id, self.second.revision_id)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].parameter, "t1")
        self.assertEqual(result[0].value_delta, 15.0)
        self.assertEqual(result[0].uncertainty_delta, 0.0)

    def test_compare_skips_incompatible_units(self):
        other = self.lifecycle.create_revision(
            self.make_set(100.0, unit="ms", timestamp="2026-12-07T10:00:00Z"),
            "operator-c", "unit changed", "2026-12-07T10:00:00Z")
        self.assertEqual(self.lifecycle.compare(self.first.revision_id, other.revision_id), ())

    def test_drift_alerts_use_explicit_thresholds(self):
        alerts = self.lifecycle.drift_alerts(
            self.first.revision_id, self.second.revision_id, {"t1": 10.0})
        self.assertEqual(len(alerts), 1)
        self.assertAlmostEqual(alerts[0].drift_percent, (15.0 / 85.0) * 100.0)
        self.assertEqual(alerts[0].threshold_percent, 10.0)
        self.assertEqual(self.lifecycle.drift_alerts(
            self.first.revision_id, self.second.revision_id, {"t1": 20.0}), ())

    def test_drift_alerts_reject_invalid_thresholds(self):
        for thresholds in ({}, {"t1": -1}, {"t1": float("nan")}, {"t1": True}):
            with self.subTest(thresholds=thresholds):
                with self.assertRaises(ValueError):
                    self.lifecycle.drift_alerts(
                        self.first.revision_id, self.second.revision_id, thresholds)

    def test_rollback_creates_new_revision_and_requires_approval(self):
        self.lifecycle.approve(self.second.revision_id, "reviewer-b",
                                "2026-12-07T09:10:00Z")
        self.lifecycle.activate(self.second.revision_id)
        rollback = self.lifecycle.rollback(
            self.first.revision_id, "operator-a", "restore approved baseline",
            "2026-12-07T10:00:00Z")
        self.assertEqual(rollback.rollback_of_revision_id, self.first.revision_id)
        self.assertEqual(rollback.parent_revision_id, self.second.revision_id)
        self.assertEqual(rollback.calibration_set, self.first.calibration_set)
        self.assertNotEqual(rollback.revision_id, self.first.revision_id)
        with self.assertRaisesRegex(ValueError, "requires a latest approved"):
            self.lifecycle.activate(rollback.revision_id)
        self.lifecycle.approve(rollback.revision_id, "reviewer-c",
                               "2026-12-07T10:10:00Z")
        self.lifecycle.activate(rollback.revision_id)
        self.assertEqual(self.lifecycle.active_revision_id, rollback.revision_id)

    def test_rollback_rejects_unapproved_target(self):
        with self.assertRaisesRegex(ValueError, "must have a latest approved"):
            self.lifecycle.rollback(
                self.second.revision_id, "operator-a", "rollback",
                "2026-12-07T10:00:00Z")

    def test_unknown_revision_and_bad_inputs_fail_closed(self):
        with self.assertRaises(KeyError):
            self.lifecycle.get_revision("unknown")
        with self.assertRaises(TypeError):
            self.lifecycle.create_revision([], "operator", "reason",
                                           "2026-12-07T08:00:00Z")


if __name__ == "__main__":
    unittest.main()
