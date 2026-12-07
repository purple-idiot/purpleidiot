import json
import unittest

from idiot.quenting import (
    ContainmentAction,
    CorrectiveActionReference,
    DefectAnalysisLedger,
    DefectCategory,
    FailureAnalysisObservation,
    NonconformanceRecord,
)


class DefectAnalysisLedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = DefectAnalysisLedger()
        self.ledger.add_category(DefectCategory.create(
            "CAT-ELECTRICAL", "ELEC-001", "Electrical anomaly",
            "Electrical performance outside specification", "major",
        ))
        self.ledger.add_category(DefectCategory.create(
            "CAT-LEAKAGE", "ELEC-LEAK", "Leakage current",
            "Leakage current exceeds the caller-defined limit", "critical",
            parent_category_id="CAT-ELECTRICAL",
        ))

    def make_nc(self, nc_id="NC-001"):
        return NonconformanceRecord.create(
            nc_id, "CAT-LEAKAGE", "lot:LOT-42/wafer:W03/die:D17",
            "Measured leakage exceeds the supplied acceptance limit",
            "2026-12-07T10:00:00Z", "quality-engineer",
            "inspection:INS-991", "user_measurement",
            process_execution_reference="traveler-execution:EXEC-77",
            metadata={"limit_unit": "nA", "limit": 10.0},
        )

    def test_taxonomy_parent_and_unique_codes(self):
        with self.assertRaises(ValueError):
            self.ledger.add_category(DefectCategory.create(
                "CAT-ORPHAN", "ORPHAN", "Orphan", "Missing parent", "minor",
                parent_category_id="MISSING",
            ))
        with self.assertRaises(ValueError):
            self.ledger.add_category(DefectCategory.create(
                "CAT-DUP", "ELEC-001", "Duplicate", "Duplicate code", "minor",
            ))
        self.assertEqual(self.ledger.categories()[1].parent_category_id, "CAT-ELECTRICAL")

    def test_nonconformance_requires_registered_category_and_unique_id(self):
        with self.assertRaises(ValueError):
            self.ledger.record_nonconformance(NonconformanceRecord.create(
                "NC-X", "UNKNOWN", "die:D1", "bad", "2026-12-07T10:00:00Z",
                "operator", "source",
            ))
        self.ledger.record_nonconformance(self.make_nc())
        with self.assertRaises(ValueError):
            self.ledger.record_nonconformance(self.make_nc())

    def test_failure_observation_and_evidence_references(self):
        self.ledger.record_nonconformance(self.make_nc())
        observation = FailureAnalysisObservation.create(
            "OBS-1", "NC-001", "electrical",
            "Leakage localizes to the edge termination",
            "2026-12-07T10:30:00+00:00", "failure-analyst",
            "lab-report:FA-12", "measured",
            evidence_references=("image:IMG-1", "curve:CURVE-4"),
        )
        self.ledger.add_observation(observation)
        self.assertEqual(self.ledger.observations("NC-001"), (observation,))
        with self.assertRaises(ValueError):
            self.ledger.add_observation(observation)
        with self.assertRaises(ValueError):
            FailureAnalysisObservation.create(
                "OBS-BAD", "NC-001", "unknown-method", "finding",
                "2026-12-07T10:30:00Z", "analyst", "source",
            )

    def test_containment_and_corrective_action_references(self):
        self.ledger.record_nonconformance(self.make_nc())
        containment = ContainmentAction.create(
            "CON-1", "NC-001", "Quarantine affected wafer pending review",
            "quality-owner", "2026-12-07T10:45:00Z", "hold-record:H-1",
            affected_subject_references=("wafer:W03", "die:D17"),
        )
        self.ledger.add_containment(containment)
        action = CorrectiveActionReference.create(
            "CAR-1", "NC-001", "corrective", "CAPA:CAPA-2026-17",
            "Review edge termination process window", "process-owner",
            "2026-12-07T11:00:00Z", "quality-system:QMS-88",
        )
        self.ledger.add_corrective_action(action)
        self.assertEqual(len(self.ledger.containments("NC-001")), 1)
        self.assertEqual(len(self.ledger.corrective_actions("NC-001")), 1)
        with self.assertRaises(ValueError):
            ContainmentAction.create(
                "CON-BAD", "NC-001", "invalid chronology", "owner",
                "2026-12-07T12:00:00Z", "source",
                completed_at_utc="2026-12-07T11:00:00Z",
            )
        with self.assertRaises(ValueError):
            CorrectiveActionReference.create(
                "CAR-BAD", "NC-001", "disposition", "REF", "desc",
                "owner", "2026-12-07T11:00:00Z", "source",
            )

    def test_unknown_nonconformance_references_rejected(self):
        with self.assertRaises(ValueError):
            self.ledger.add_observation(FailureAnalysisObservation.create(
                "OBS-X", "NC-MISSING", "visual", "finding",
                "2026-12-07T10:30:00Z", "analyst", "source",
            ))
        with self.assertRaises(ValueError):
            self.ledger.add_containment(ContainmentAction.create(
                "CON-X", "NC-MISSING", "hold", "owner",
                "2026-12-07T10:30:00Z", "source",
            ))
        with self.assertRaises(ValueError):
            self.ledger.add_corrective_action(CorrectiveActionReference.create(
                "CAR-X", "NC-MISSING", "preventive", "CAPA-1", "desc",
                "owner", "2026-12-07T10:30:00Z", "source",
            ))

    def test_timezone_and_finite_metadata_validation(self):
        with self.assertRaises(ValueError):
            NonconformanceRecord.create(
                "NC-BAD", "CAT-LEAKAGE", "die:D1", "bad",
                "2026-12-07T10:00:00", "operator", "source",
            )
        with self.assertRaises(ValueError):
            NonconformanceRecord.create(
                "NC-BAD", "CAT-LEAKAGE", "die:D1", "bad",
                "2026-12-07T10:00:00Z", "operator", "source",
                metadata={"invalid": float("nan")},
            )

    def test_canonical_round_trip_and_tamper_detection(self):
        self.ledger.record_nonconformance(self.make_nc())
        self.ledger.add_observation(FailureAnalysisObservation.create(
            "OBS-1", "NC-001", "microscopy", "Void at edge termination",
            "2026-12-07T10:30:00Z", "analyst", "image-set:IMG-5", "measured",
        ))
        self.ledger.add_containment(ContainmentAction.create(
            "CON-1", "NC-001", "Hold wafer", "owner",
            "2026-12-07T10:40:00Z", "hold:H-1",
        ))
        self.ledger.add_corrective_action(CorrectiveActionReference.create(
            "CAR-1", "NC-001", "preventive", "CAPA-17",
            "Update process review checklist", "owner",
            "2026-12-07T11:00:00Z", "qms:Q-1",
        ))
        serialized = self.ledger.export_json()
        restored = DefectAnalysisLedger.restore_json(serialized)
        self.assertEqual(restored.export_json(), serialized)
        self.assertTrue(restored.validate().valid)
        self.assertEqual(restored.validate().nonconformance_count, 1)
        envelope = json.loads(serialized)
        envelope["payload"]["nonconformances"][0]["description"] = "tampered"
        with self.assertRaises(ValueError):
            DefectAnalysisLedger.restore_json(json.dumps(envelope))

    def test_validation_report_counts_records(self):
        self.ledger.record_nonconformance(self.make_nc())
        report = self.ledger.validate()
        self.assertTrue(report.valid)
        self.assertEqual(report.category_count, 2)
        self.assertEqual(report.nonconformance_count, 1)
        self.assertEqual(report.observation_count, 0)


if __name__ == "__main__":
    unittest.main()
