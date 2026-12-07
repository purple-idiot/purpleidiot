"""Q3.10 calibration record persistence and provenance tests."""
import unittest

from idiot.quenting.characterization import (
    CALIBRATION_SET_SCHEMA_VERSION,
    CalibrationRecord,
    CalibrationSet,
)


class CalibrationRecordTests(unittest.TestCase):
    def make_record(self, timestamp="2026-12-06T08:00:00Z", value=85.0):
        return CalibrationRecord(
            parameter="t1", value=value, unit="us", uncertainty=2.0,
            method="exponential_decay_fit", source="measured fixture",
            timestamp_utc=timestamp,
        )

    def test_record_round_trip_preserves_value_units_uncertainty_and_provenance(self):
        record = self.make_record()
        self.assertEqual(CalibrationRecord.from_dict(record.as_dict()), record)

    def test_record_rejects_missing_or_extra_fields(self):
        payload = self.make_record().as_dict()
        del payload["source"]
        with self.assertRaisesRegex(ValueError, "fields do not match"):
            CalibrationRecord.from_dict(payload)
        payload = self.make_record().as_dict()
        payload["unreviewed"] = True
        with self.assertRaisesRegex(ValueError, "fields do not match"):
            CalibrationRecord.from_dict(payload)

    def test_record_requires_timezone_aware_timestamp(self):
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            self.make_record(timestamp="2026-12-06T08:00:00")

    def test_calibration_set_round_trip_preserves_append_order_and_history(self):
        older = self.make_record()
        newer = self.make_record("2026-12-06T09:00:00+00:00", value=91.0)
        calibration = CalibrationSet().add(older).add(newer)
        payload = calibration.as_dict()
        self.assertEqual(payload["schema_version"], CALIBRATION_SET_SCHEMA_VERSION)
        restored = CalibrationSet.from_dict(payload)
        self.assertEqual(restored.records(), (older, newer))
        self.assertEqual(restored.latest("t1"), newer)

    def test_calibration_set_rejects_unknown_version_and_malformed_payload(self):
        with self.assertRaisesRegex(ValueError, "unsupported"):
            CalibrationSet.from_dict({"schema_version": "2.0", "records": []})
        with self.assertRaisesRegex(TypeError, "must be a list"):
            CalibrationSet.from_dict({
                "schema_version": CALIBRATION_SET_SCHEMA_VERSION,
                "records": {},
            })

    def test_calibration_set_does_not_accept_untyped_records(self):
        with self.assertRaises(TypeError):
            CalibrationSet().add({"parameter": "t1"})


if __name__ == "__main__":
    unittest.main()
