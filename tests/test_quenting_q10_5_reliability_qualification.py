import json
import unittest

from idiot.quenting import (
    AdapterCapabilities,
    AdapterRequest,
    AdapterResult,
    QualificationEvidence,
    QualificationPlan,
    QualificationRequirement,
    ReliabilityExposure,
    ReliabilityQualificationLedger,
    ReliabilityTestPlan,
    validate_adapter_exchange,
)


class ReliabilityQualificationTests(unittest.TestCase):
    def setUp(self):
        self.ledger = ReliabilityQualificationLedger()
        self.plan = ReliabilityTestPlan.create(
            "REL-1", 1, "CHIP-A", "rev-3", "HTOL", "hours",
            ["S-1", "S-2", "S-3"],
            {"temperature_c": 125, "bias": "nominal"},
            {"maximum_failures": 0, "duration_hours": 1000},
            "test-plan:HTOL-1", "user_measurement",
            "2026-12-07T09:00:00Z", "engineer:1",
        )
        self.ledger.add_reliability_plan(self.plan)

    def add_exposures(self):
        self.ledger.add_exposure(ReliabilityExposure.create(
            "E-1", "REL-1", "S-1", 1000, "hours", False,
            "2026-12-07T10:00:00Z", "lab-run:1", "hardware_observation",
        ))
        self.ledger.add_exposure(ReliabilityExposure.create(
            "E-2", "REL-1", "S-2", 750, "hours", True,
            "2026-12-07T10:00:00Z", "lab-run:2", "hardware_observation",
            failure_mode="open_circuit",
        ))

    def test_reliability_summary_includes_censored_samples_and_modes(self):
        self.add_exposures()
        report = self.ledger.reliability_summary("REL-1")
        self.assertEqual(report.sample_count, 2)
        self.assertEqual(report.total_exposure, 1750)
        self.assertEqual(report.failures, 1)
        self.assertEqual(report.censored_samples, 1)
        self.assertAlmostEqual(report.observed_failure_rate, 1 / 1750)
        self.assertEqual(report.failure_modes, {"open_circuit": 1})

    def test_reliability_records_are_bound_to_plan_samples_and_units(self):
        with self.assertRaises(ValueError):
            self.ledger.add_exposure(ReliabilityExposure.create(
                "E-X", "REL-1", "UNKNOWN", 100, "hours", False,
                "2026-12-07T10:00:00Z", "source", "measured",
            ))
        with self.assertRaises(ValueError):
            self.ledger.add_exposure(ReliabilityExposure.create(
                "E-X", "REL-1", "S-1", 100, "cycles", False,
                "2026-12-07T10:00:00Z", "source", "measured",
            ))

    def test_failed_exposure_requires_failure_mode(self):
        with self.assertRaises(ValueError):
            ReliabilityExposure.create(
                "E-X", "REL-1", "S-1", 100, "hours", True,
                "2026-12-07T10:00:00Z", "source", "measured",
            )

    def make_qualification(self):
        plan = QualificationPlan.create(
            "QUAL-1", "CHIP-A", "rev-3", ["STD-HTOL-2024"],
            [QualificationRequirement.create(
                "REQ-HTOL", "High-temperature operating life",
                ["test_report"], requires_independent_review=True,
            )],
            "qualification-plan:1", "2026-12-07T09:00:00Z", "quality:1",
        )
        self.ledger.add_qualification_plan(plan)
        return plan

    def test_qualification_gate_passes_only_matching_passing_reviewed_evidence(self):
        self.make_qualification()
        self.ledger.add_qualification_evidence(QualificationEvidence.create(
            "QE-1", "QUAL-1", "REQ-HTOL", "test_report", "passed",
            "CHIP-A", "rev-3", "lab-report:HTOL", "2026-12-07T10:00:00Z",
            "hardware_observation", independent_review=True,
        ))
        report = self.ledger.evaluate_qualification("QUAL-1")
        self.assertTrue(report.accepted)
        self.assertTrue(report.passed)
        self.assertEqual(report.missing_requirements, ())

    def test_qualification_gate_fails_closed_on_missing_review_and_wrong_revision(self):
        self.make_qualification()
        self.ledger.add_qualification_evidence(QualificationEvidence.create(
            "QE-1", "QUAL-1", "REQ-HTOL", "test_report", "passed",
            "CHIP-A", "rev-2", "lab-report:HTOL", "2026-12-07T10:00:00Z",
            "hardware_observation", independent_review=False,
        ))
        report = self.ledger.evaluate_qualification("QUAL-1")
        self.assertFalse(report.passed)
        self.assertIn("QE-1", report.identity_mismatch_ids)
        self.assertIn("REQ-HTOL", report.review_missing_requirement_ids)

    def test_failed_evidence_prevents_gate_acceptance(self):
        self.make_qualification()
        self.ledger.add_qualification_evidence(QualificationEvidence.create(
            "QE-FAIL", "QUAL-1", "REQ-HTOL", "test_report", "failed",
            "CHIP-A", "rev-3", "lab-report:HTOL", "2026-12-07T10:00:00Z",
            "measured", independent_review=True,
        ))
        report = self.ledger.evaluate_qualification("QUAL-1")
        self.assertFalse(report.accepted)
        self.assertIn("QE-FAIL", report.failed_evidence_ids)

    def test_append_only_identifiers(self):
        self.add_exposures()
        with self.assertRaises(ValueError):
            self.ledger.add_exposure(ReliabilityExposure.create(
                "E-1", "REL-1", "S-3", 50, "hours", False,
                "2026-12-07T10:00:00Z", "source", "measured",
            ))

    def test_export_restore_and_tamper_detection(self):
        self.add_exposures()
        self.make_qualification()
        serialized = self.ledger.export_json()
        restored = ReliabilityQualificationLedger.restore_json(serialized)
        self.assertEqual(restored.export_json(), serialized)
        self.assertTrue(restored.validate()["valid"])
        envelope = json.loads(serialized)
        envelope["payload"]["exposures"][0]["exposure"] = 9999
        with self.assertRaises(ValueError):
            ReliabilityQualificationLedger.restore_json(json.dumps(envelope))

    def test_adapter_contract_validation_is_explicit_and_local(self):
        capabilities = AdapterCapabilities.create(
            "mes-adapter-1", "mes", "1.0", ["submit_lot_evidence"],
            ["1.0"], external_io=True,
        )
        request = AdapterRequest.create(
            "REQ-1", "mes-adapter-1", "submit_lot_evidence", "1.0",
            "idem-1", "approval:123", "a" * 64, "2026-12-07T10:00:00Z",
        )
        result = AdapterResult.create(
            "REQ-1", "mes-adapter-1", "submit_lot_evidence", "accepted",
            "mes:record:42", "b" * 64, "2026-12-07T10:01:00Z",
            "mes-response:42", "hardware_observation",
        )
        report = validate_adapter_exchange(capabilities, request, result)
        self.assertTrue(report.valid)

    def test_adapter_contract_rejects_mismatched_result_and_unsupported_operation(self):
        capabilities = AdapterCapabilities.create(
            "foundry-adapter-1", "foundry", "1.0", ["validate_handoff"],
            ["1.0"], external_io=True,
        )
        request = AdapterRequest.create(
            "REQ-2", "foundry-adapter-1", "submit_mask_order", "2.0",
            "idem-2", "approval:456", "c" * 64, "2026-12-07T10:00:00Z",
        )
        result = AdapterResult.create(
            "OTHER-REQ", "wrong-adapter", "different_operation", "pending",
            "foundry:pending:1", "d" * 64, "2026-12-07T10:01:00Z",
            "foundry-response:1", "unspecified",
        )
        report = validate_adapter_exchange(capabilities, request, result)
        self.assertFalse(report.valid)
        self.assertIn("unsupported_operation", report.issues)
        self.assertIn("unsupported_schema_version", report.issues)
        self.assertIn("result_request_mismatch", report.issues)

    def test_adapter_contract_rejects_invalid_status_and_digest(self):
        with self.assertRaises(ValueError):
            AdapterResult.create(
                "REQ", "adapter", "op", "complete", "external:1", "bad",
                "2026-12-07T10:00:00Z", "source", "measured",
            )


if __name__ == "__main__":
    unittest.main()
