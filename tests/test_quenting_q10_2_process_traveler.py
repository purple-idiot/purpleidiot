import unittest

from idiot.quenting.manufacturing_traveler import (
    OperatorEvidence,
    ProcessRouteRevision,
    ProcessStepDefinition,
    ProcessStepExecution,
    ProcessTravelerLedger,
)


class ProcessTravelerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = ProcessTravelerLedger()
        self.route1 = self.ledger.add_route_revision(ProcessRouteRevision.create(
            "ROUTE-A", 1, "2026-12-07T08:00:00Z", "process-engineer",
            [
                ProcessStepDefinition.create("ETCH", "Etch", 1, ["recipe", "inspection"], True, True),
                ProcessStepDefinition.create("CLEAN", "Clean", 2, ["inspection"]),
            ],
            "route-source-v1", "user_measurement", {"line": "A"},
        ))
        self.ledger.add_evidence(OperatorEvidence.create(
            "EV-RECIPE", "recipe", "doc://recipe/etch-v1", "published_reference",
            "2026-12-07T08:01:00Z", "process-engineer", "a" * 64,
        ))
        self.ledger.add_evidence(OperatorEvidence.create(
            "EV-INSP", "inspection", "record://inspection/001", "measured",
            "2026-12-07T09:00:00Z", "operator-7",
        ))

    def execution(self, execution_id="EX-1", status="completed", **kwargs):
        values = dict(
            execution_id=execution_id, route_id="ROUTE-A", route_revision=1,
            step_id="ETCH", entity_id="LOT-001", status=status,
            started_at_utc="2026-12-07T08:10:00Z",
            completed_at_utc="2026-12-07T09:10:00Z", operator_id="operator-7",
            evidence_ids=("EV-RECIPE", "EV-INSP"), approval_reference="approval-42",
            source_reference="traveler-record-1", evidence_classification="measured",
        )
        values.update(kwargs)
        return ProcessStepExecution.create(**values)

    def test_route_revision_and_step_contract(self):
        self.assertEqual(self.route1.step("ETCH").required_evidence_types, ("recipe", "inspection"))
        route2 = ProcessRouteRevision.create(
            "ROUTE-A", 2, "2026-12-08T08:00:00Z", "engineer",
            [ProcessStepDefinition.create("ETCH", "Etch revised", 1)],
        )
        self.ledger.add_route_revision(route2)
        self.assertEqual([r.revision for r in self.ledger.route_revisions("ROUTE-A")], [1, 2])

    def test_route_revisions_are_append_only_and_sequential(self):
        with self.assertRaisesRegex(ValueError, "append-only"):
            self.ledger.add_route_revision(self.route1)
        with self.assertRaisesRegex(ValueError, "sequentially"):
            self.ledger.add_route_revision(ProcessRouteRevision.create(
                "ROUTE-A", 3, "2026-12-09T08:00:00Z", "engineer",
                [ProcessStepDefinition.create("ETCH", "Etch", 1)],
            ))

    def test_completed_execution_requires_operator_approval_and_evidence(self):
        self.ledger.add_execution(self.execution())
        report = self.ledger.validate()
        self.assertTrue(report.valid)
        self.assertEqual(report.execution_count, 1)
        with self.assertRaisesRegex(ValueError, "operator reference"):
            self.ledger.add_execution(self.execution("EX-NO-OP", operator_id=None))
        with self.assertRaisesRegex(ValueError, "approval reference"):
            self.ledger.add_execution(self.execution("EX-NO-APP", approval_reference=None))
        with self.assertRaisesRegex(ValueError, "missing required evidence"):
            self.ledger.add_execution(self.execution("EX-NO-EV", evidence_ids=("EV-RECIPE",)))

    def test_execution_must_reference_known_route_step_and_evidence(self):
        with self.assertRaisesRegex(KeyError, "unknown process route revision"):
            self.ledger.add_execution(self.execution("EX-ROUTE", route_revision=9))
        with self.assertRaisesRegex(KeyError, "unknown process step"):
            self.ledger.add_execution(self.execution("EX-STEP", step_id="MISSING"))
        with self.assertRaisesRegex(ValueError, "unknown evidence"):
            self.ledger.add_execution(self.execution("EX-EVID", evidence_ids=("MISSING",)))

    def test_deviation_requires_reference_and_rework_links_failed_execution(self):
        with self.assertRaisesRegex(ValueError, "deviation_reference"):
            ProcessStepExecution.create(
                "EX-BAD", "ROUTE-A", 1, "ETCH", "LOT-001", "deviation",
                "2026-12-07T08:10:00Z",
            )
        failed = self.ledger.add_execution(self.execution(
            "EX-FAILED", status="failed", completed_at_utc="2026-12-07T09:10:00Z",
            evidence_ids=(), approval_reference=None,
        ))
        rework = self.execution(
            "EX-REWORK", status="rework", rework_of_execution_id=failed.execution_id,
            started_at_utc="2026-12-07T10:00:00Z",
            completed_at_utc="2026-12-07T11:00:00Z",
        )
        self.ledger.add_execution(rework)
        self.assertEqual(self.ledger.executions_for_entity("LOT-001"), (failed, rework))

    def test_rework_must_reference_prior_failed_matching_step(self):
        completed = self.ledger.add_execution(self.execution())
        with self.assertRaisesRegex(ValueError, "failed, deviation or skipped"):
            self.ledger.add_execution(self.execution(
                "EX-REWORK-BAD", status="rework",
                rework_of_execution_id=completed.execution_id,
            ))

    def test_round_trip_preserves_append_order_for_rework_links(self):
        failed = self.ledger.add_execution(self.execution(
            "Z-FAILED", status="failed", evidence_ids=(), approval_reference=None,
        ))
        self.ledger.add_execution(self.execution(
            "A-REWORK", status="rework", rework_of_execution_id=failed.execution_id,
            started_at_utc="2026-12-07T10:00:00Z",
            completed_at_utc="2026-12-07T11:00:00Z",
        ))
        restored = ProcessTravelerLedger.from_json(self.ledger.to_json())
        self.assertEqual(
            [item.execution_id for item in restored.executions()],
            ["Z-FAILED", "A-REWORK"],
        )

    def test_rework_cannot_cross_route_step_or_entity(self):
        failed = self.ledger.add_execution(self.execution(
            "EX-FAILED", status="failed", evidence_ids=(), approval_reference=None,
        ))
        with self.assertRaisesRegex(ValueError, "same route revision"):
            self.ledger.add_execution(self.execution(
                "EX-WRONG-ENTITY", status="rework",
                rework_of_execution_id=failed.execution_id, entity_id="LOT-002",
            ))

    def test_timestamps_require_timezone_and_monotonic_order(self):
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            OperatorEvidence.create(
                "EV-BAD", "photo", "photo://1", "measured",
                "2026-12-07T08:00:00", "operator",
            )
        with self.assertRaisesRegex(ValueError, "cannot precede"):
            self.execution(
                "EX-TIME", started_at_utc="2026-12-07T09:00:00Z",
                completed_at_utc="2026-12-07T08:00:00Z",
            )

    def test_duplicate_ids_and_invalid_digest_are_rejected(self):
        evidence = self.ledger.evidence()[0]
        with self.assertRaisesRegex(ValueError, "append-only"):
            self.ledger.add_evidence(evidence)
        with self.assertRaisesRegex(ValueError, "64-character"):
            OperatorEvidence.create(
                "EV-HASH", "photo", "photo://1", "measured",
                "2026-12-07T08:00:00Z", "operator", "bad",
            )

    def test_route_steps_require_unique_contiguous_sequences(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            ProcessRouteRevision.create(
                "BAD", 1, "2026-12-07T08:00:00Z", "engineer",
                [ProcessStepDefinition.create("S", "One", 1),
                 ProcessStepDefinition.create("S", "Two", 2)],
            )
        with self.assertRaisesRegex(ValueError, "contiguous"):
            ProcessRouteRevision.create(
                "BAD", 1, "2026-12-07T08:00:00Z", "engineer",
                [ProcessStepDefinition.create("S1", "One", 1),
                 ProcessStepDefinition.create("S2", "Two", 3)],
            )

    def test_canonical_round_trip_and_digest_tamper_detection(self):
        self.ledger.add_execution(self.execution())
        restored = ProcessTravelerLedger.from_json(self.ledger.to_json())
        self.assertEqual(restored.as_dict(), self.ledger.as_dict())
        self.assertEqual(restored.content_digest, self.ledger.content_digest)
        payload = self.ledger.as_dict()
        payload["evidence"][0]["captured_by"] = "tampered"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            ProcessTravelerLedger.from_dict(payload)

    def test_invalid_evidence_classification_and_non_json_attributes(self):
        with self.assertRaisesRegex(ValueError, "unsupported evidence classification"):
            OperatorEvidence.create(
                "EV-BAD-CLASS", "photo", "photo://1", "guessed",
                "2026-12-07T08:00:00Z", "operator",
            )
        with self.assertRaisesRegex(ValueError, "JSON-compatible"):
            ProcessRouteRevision.create(
                "BAD", 1, "2026-12-07T08:00:00Z", "engineer",
                [ProcessStepDefinition.create("S", "Step", 1)],
                metadata={"bad": float("nan")},
            )

    def test_queries_are_deterministic(self):
        self.ledger.add_execution(self.execution("EX-2"))
        self.ledger.add_execution(self.execution("EX-1"))
        self.assertEqual(
            [item.execution_id for item in self.ledger.executions_for_step("ROUTE-A", 1, "ETCH")],
            ["EX-1", "EX-2"],
        )
        self.assertEqual(self.ledger.validate().execution_count, 2)


if __name__ == "__main__":
    unittest.main()
