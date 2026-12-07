"""Q10.1 manufacturing genealogy and traceability tests."""
import unittest

from idiot.quenting import (
    GenealogyEvent, ManufacturingEntity, ManufacturingTraceabilityGraph,
    TraceabilityReport,
)


class ManufacturingGenealogyTests(unittest.TestCase):
    def setUp(self):
        self.graph = ManufacturingTraceabilityGraph()
        self.lot = self.graph.add_entity(ManufacturingEntity.create(
            "LOT-001", "lot", "Pilot lot 001", created_at_utc="2026-12-07T08:00:00Z",
            created_by="operator-a", attributes={"supplier_lot": "SUP-77"},
            source_reference="receiving-record-77", evidence_classification="user_measurement",
        ))
        self.wafer = self.graph.add_entity(ManufacturingEntity.create(
            "WAFER-01", "wafer", "Wafer 01", ("LOT-001",),
            "2026-12-07T09:00:00Z", "operator-a", {"diameter_mm": 200},
        ))
        self.die_a = self.graph.add_entity(ManufacturingEntity.create(
            "DIE-001", "die", "Die 001", ("WAFER-01",),
            "2026-12-07T10:00:00Z", "operator-b", {"x": 0, "y": 0},
        ))
        self.package = self.graph.add_entity(ManufacturingEntity.create(
            "PKG-001", "package", "Package 001", ("DIE-001",),
            "2026-12-07T11:00:00Z", "operator-c", {"package_type": "ceramic"},
        ))
        self.graph.add_event(GenealogyEvent.create(
            "EVT-RECEIVE", "material_receipt", "2026-12-07T08:00:00Z",
            "operator-a", (), ("LOT-001",), "receiving-record-77",
            "user_measurement", {"supplier": "supplier-a"},
        ))
        self.graph.add_event(GenealogyEvent.create(
            "EVT-WAFER", "wafer_start", "2026-12-07T09:00:00Z",
            "operator-a", ("LOT-001",), ("WAFER-01",),
            "traveler-step-001", "user_measurement",
        ))
        self.graph.add_event(GenealogyEvent.create(
            "EVT-DIE", "singulation", "2026-12-07T10:00:00Z",
            "operator-b", ("WAFER-01",), ("DIE-001",),
            "traveler-step-014", "user_measurement",
        ))
        self.graph.add_event(GenealogyEvent.create(
            "EVT-PACK", "packaging", "2026-12-07T11:00:00Z",
            "operator-c", ("DIE-001",), ("PKG-001",),
            "traveler-step-021", "user_measurement",
        ))

    def test_lot_to_package_ancestors_and_descendants(self):
        self.assertEqual(
            [item.entity_id for item in self.graph.ancestors("PKG-001")],
            ["DIE-001", "LOT-001", "WAFER-01"],
        )
        self.assertEqual(
            [item.entity_id for item in self.graph.descendants("LOT-001")],
            ["DIE-001", "PKG-001", "WAFER-01"],
        )
        self.assertEqual(len(self.graph.events_for_entity("DIE-001")), 2)

    def test_round_trip_and_content_digest(self):
        restored = ManufacturingTraceabilityGraph.from_json(self.graph.to_json())
        self.assertEqual(restored.as_dict(), self.graph.as_dict())
        self.assertEqual(restored.content_digest, self.graph.content_digest)
        self.assertTrue(restored.validate().valid)

    def test_tampering_is_rejected(self):
        payload = self.graph.as_dict()
        payload["entities"][0]["name"] = "tampered"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            ManufacturingTraceabilityGraph.from_dict(payload)

    def test_parent_must_exist_before_child(self):
        with self.assertRaisesRegex(ValueError, "parent entities must exist"):
            self.graph.add_entity(ManufacturingEntity.create(
                "DIE-X", "die", "Orphan die", ("MISSING-WAFER",),
                "2026-12-07T12:00:00Z", "operator",
            ))

    def test_entity_and_event_ids_are_append_only(self):
        with self.assertRaisesRegex(ValueError, "append-only"):
            self.graph.add_entity(self.lot)
        with self.assertRaisesRegex(ValueError, "append-only"):
            self.graph.add_event(self.graph.events()[0])

    def test_event_references_and_parentage_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "unknown entities"):
            self.graph.add_event(GenealogyEvent.create(
                "EVT-BAD", "test", "2026-12-07T12:00:00Z", "operator",
                ("MISSING",), ("PKG-001",),
            ))
        with self.assertRaisesRegex(ValueError, "descend from"):
            self.graph.add_event(GenealogyEvent.create(
                "EVT-BAD2", "test", "2026-12-07T12:00:00Z", "operator",
                ("LOT-001",), ("PKG-001",),
            ))

    def test_ambiguous_or_invalid_timestamps_and_attributes_fail_closed(self):
        with self.assertRaises(ValueError):
            ManufacturingEntity.create(
                "BAD", "die", "Bad", created_at_utc="2026-12-07T12:00:00",
                created_by="operator",
            )
        with self.assertRaises(ValueError):
            ManufacturingEntity.create(
                "BAD2", "die", "Bad", created_at_utc="2026-12-07T12:00:00Z",
                created_by="operator", attributes={"measurement": float("nan")},
            )
        with self.assertRaises(ValueError):
            GenealogyEvent.create(
                "BAD-EVENT", "inspection", "2026-12-07T12:00:00",
                "operator", (), ("LOT-001",),
            )

    def test_report_counts_entities_events_and_root_entities(self):
        report = self.graph.validate()
        self.assertIsInstance(report, TraceabilityReport)
        self.assertTrue(report.valid)
        self.assertEqual(report.entity_count, 4)
        self.assertEqual(report.event_count, 4)
        self.assertEqual(report.unreferenced_entities, ("LOT-001",))


if __name__ == "__main__":
    unittest.main()
