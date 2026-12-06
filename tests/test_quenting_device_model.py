import unittest

from idiot import quenting


class DeviceDigitalTwinTests(unittest.TestCase):
    def sample_model(self):
        return quenting.DeviceDigitalTwin(
            device_id="simulated-device-01",
            platform="superconducting",
            qubits=2,
            connectivity=((1, 0), (0, 1)),
            parameters=(
                quenting.DeviceParameter(
                    name="t1", value=85.0, unit="us", uncertainty=2.0,
                    source="synthetic fixture", method="analytic fixture",
                    recorded_at="2026-12-06T08:00:00Z", confidence=0.95, qubit=0,
                ),
                quenting.DeviceParameter(
                    name="frequency", value=5.1, unit="GHz",
                    source="published reference dataset",
                ),
            ),
            metadata=(("fixture", "synthetic"),),
        )

    def test_versioned_model_round_trip_preserves_units_and_provenance(self):
        model = self.sample_model()
        payload = model.as_dict()
        restored = quenting.DeviceDigitalTwin.from_dict(payload)
        self.assertEqual(restored.as_dict(), payload)
        self.assertEqual(restored.connectivity, ((0, 1),))
        self.assertEqual(restored.parameters[0].unit, "us")
        self.assertEqual(restored.parameters[0].source, "synthetic fixture")
        self.assertEqual(payload["schema_version"], "1.0")

    def test_parameter_validation_rejects_nonfinite_and_negative_uncertainty(self):
        with self.assertRaises(ValueError):
            quenting.DeviceParameter("t1", float("nan"), "us", "fixture")
        with self.assertRaises(ValueError):
            quenting.DeviceParameter("t1", 10, "us", "fixture", uncertainty=-1)

    def test_parameter_timestamp_requires_timezone(self):
        with self.assertRaises(ValueError):
            quenting.DeviceParameter("t1", 10, "us", "fixture", recorded_at="2026-12-06T08:00:00")

    def test_model_rejects_duplicate_parameter_scope_and_invalid_qubit(self):
        first = quenting.DeviceParameter("t1", 10, "us", "fixture", qubit=0)
        second = quenting.DeviceParameter("t1", 11, "us", "fixture", qubit=0)
        with self.assertRaises(ValueError):
            quenting.DeviceDigitalTwin("d1", "superconducting", 2, (first, second))
        invalid = quenting.DeviceParameter("t2", 10, "us", "fixture", qubit=2)
        with self.assertRaises(ValueError):
            quenting.DeviceDigitalTwin("d1", "superconducting", 2, (invalid,))

    def test_model_rejects_unknown_schema_and_invalid_connectivity(self):
        with self.assertRaises(ValueError):
            quenting.DeviceDigitalTwin("d1", "superconducting", 2, schema_version="99.0")
        with self.assertRaises(ValueError):
            quenting.DeviceDigitalTwin("d1", "superconducting", 2, connectivity=((0, 2),))


if __name__ == "__main__":
    unittest.main()