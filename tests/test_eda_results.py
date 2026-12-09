import unittest

from idiot.eda import (
    RevisionNodeRef, VerificationCheckRef, VerificationExecutionRecord,
    NormalizedFinding, VerificationMeasurement, VerificationResultSet,
)


class NormalizedVerificationResultTests(unittest.TestCase):
    def setUp(self):
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-7",
            content_digest="a" * 64,
        )
        self.check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:erc",
            tool_ref="kicad", tool_version="9.0",
        )
        self.execution = VerificationExecutionRecord(
            execution_id="exec-1", check_ref=self.check,
            target_revision=self.revision, status="passed",
            recorded_at="2026-12-09T10:10:00+05:30",
            started_at="2026-12-09T10:00:00+05:30",
            completed_at="2026-12-09T10:05:00+05:30",
            evidence_digest="b" * 64,
        )
        self.finding = NormalizedFinding(
            finding_id="finding-1", execution=self.execution,
            code="clearance_violation", severity="high",
            message="Copper clearance below configured minimum",
            source_refs=("report://erc/page/2",),
            native_severity="DRC_ERROR", native_code="clearance",
            native_message="Clearance 0.12 mm < 0.20 mm",
            native_payload={"layer": "F.Cu", "items": ["pad-1", "track-4"]},
        )
        self.measurement = VerificationMeasurement(
            measurement_id="measurement-1", execution=self.execution,
            quantity="minimum_clearance", value=0.12, unit="mm",
            source_refs=("report://erc/page/2/row/8",),
            native_quantity="min_clearance", native_value="0.12",
            native_unit="mm", native_payload={"net": "GND", "rule": "clearance"},
        )

    def test_finding_preserves_native_severity_code_message_and_payload(self):
        data = self.finding.as_dict()
        self.assertEqual(data["severity"], "high")
        self.assertEqual(data["native_severity"], "DRC_ERROR")
        self.assertEqual(data["native_code"], "clearance")
        self.assertEqual(data["native_message"], "Clearance 0.12 mm < 0.20 mm")
        self.assertEqual(data["native_payload"]["layer"], "F.Cu")
        self.assertEqual(data["source_refs"], ["report://erc/page/2"])
        self.assertEqual(len(self.finding.digest()), 64)

    def test_measurement_preserves_value_unit_native_representation_and_source(self):
        data = self.measurement.as_dict()
        self.assertEqual(data["value"], 0.12)
        self.assertEqual(data["unit"], "mm")
        self.assertEqual(data["native_value"], "0.12")
        self.assertEqual(data["native_unit"], "mm")
        self.assertEqual(data["source_refs"], ["report://erc/page/2/row/8"])
        self.assertEqual(len(self.measurement.digest()), 64)

    def test_result_set_is_bound_to_exact_execution_and_has_stable_order(self):
        other = NormalizedFinding(
            finding_id="finding-0", execution=self.execution,
            code="open_net", severity="medium", message="Open net",
            source_refs=("report://erc/page/1",),
        )
        first = VerificationResultSet(
            "set-1", self.execution, (self.finding, other), (self.measurement,),
        )
        second = VerificationResultSet(
            "set-1", self.execution, (other, self.finding), (self.measurement,),
        )
        self.assertEqual(first.digest(), second.digest())
        self.assertEqual([item.finding_id for item in first.findings],
                         ["finding-0", "finding-1"])
        self.assertEqual(first.as_dict()["execution"]["execution_digest"],
                         self.execution.digest())

    def test_rejects_invalid_severity_and_missing_source_reference(self):
        with self.assertRaisesRegex(ValueError, "severity"):
            NormalizedFinding(
                "bad", self.execution, "rule", "urgent", "Invalid",
                ("report://x",),
            )
        with self.assertRaisesRegex(ValueError, "at least one source"):
            NormalizedFinding(
                "bad", self.execution, "rule", "low", "No source", (),
            )

    def test_rejects_non_finite_or_non_numeric_measurements(self):
        for value in (float("nan"), float("inf")):
            with self.assertRaisesRegex(ValueError, "finite"):
                VerificationMeasurement(
                    "bad", self.execution, "voltage", value, "V",
                    ("report://x",),
                )
        with self.assertRaisesRegex(TypeError, "real number"):
            VerificationMeasurement(
                "bad", self.execution, "voltage", True, "V",
                ("report://x",),
            )

    def test_rejects_results_from_another_execution(self):
        other = VerificationExecutionRecord(
            execution_id="exec-2", check_ref=self.check,
            target_revision=self.revision, status="passed",
            recorded_at="2026-12-09T11:10:00+05:30",
            started_at="2026-12-09T11:00:00+05:30",
            completed_at="2026-12-09T11:05:00+05:30",
            evidence_digest="c" * 64,
        )
        with self.assertRaisesRegex(ValueError, "exact same"):
            VerificationResultSet(
                "set-1", self.execution,
                findings=(NormalizedFinding(
                    "foreign", other, "rule", "info", "Foreign execution",
                    ("report://foreign",),
                ),),
            )

    def test_only_executed_verification_records_can_have_results(self):
        planned = VerificationExecutionRecord(
            execution_id="planned", check_ref=self.check,
            target_revision=self.revision, status="planned",
            recorded_at="2026-12-09T10:10:00+05:30",
        )
        with self.assertRaisesRegex(ValueError, "executed verification"):
            NormalizedFinding(
                "planned-finding", planned, "rule", "info", "Not executed",
                ("report://planned",),
            )


if __name__ == "__main__":
    unittest.main()
