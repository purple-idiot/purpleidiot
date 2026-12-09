import unittest

from idiot.eda import (
    AssumptionRecord, ConstraintRecord, ConstraintsAssumptionsRegistry,
    DesignRef,
)


class ConstraintsAssumptionsTests(unittest.TestCase):
    def setUp(self):
        self.design = DesignRef("tacto.product", "product-1", "rev-4")

    def constraint(self, **overrides):
        values = {
            "record_id": "constraint-1",
            "project_id": "project-1",
            "design_ref": self.design,
            "title": "Maximum operating temperature",
            "statement": "The enclosure shall remain below the specified limit",
            "source_ref": "customer-spec/rev-2",
            "owner_ref": "thermal-team",
            "recorded_at": "2026-12-09T00:00:00Z",
            "status": "active",
            "constraint_kind": "operating_condition",
            "unit": "degC",
            "details": {"maximum": 60, "condition": "continuous operation"},
            "tags": ("thermal", "safety"),
        }
        values.update(overrides)
        return ConstraintRecord(**values)

    def assumption(self, **overrides):
        values = {
            "record_id": "assumption-1",
            "project_id": "project-1",
            "design_ref": self.design,
            "title": "Ambient environment",
            "statement": "Indoor ambient temperature is assumed",
            "source_ref": "project-brief/rev-1",
            "owner_ref": "systems-team",
            "recorded_at": "2026-12-09T00:00:00Z",
            "status": "proposed",
            "assumption_kind": "environment",
            "rationale": "No outdoor operating requirement has been supplied",
            "confidence": 0.7,
            "details": {"ambient_range": [18, 30], "unit": "degC"},
        }
        values.update(overrides)
        return AssumptionRecord(**values)

    def test_constraint_is_immutable_and_digest_binds_design_revision(self):
        record = self.constraint()
        self.assertEqual(record.domain, "tacto.product")
        self.assertEqual(record.as_dict()["record_type"], "constraint")
        self.assertEqual(len(record.digest()), 64)
        with self.assertRaises(Exception):
            record.status = "waived"

    def test_assumption_preserves_rationale_and_confidence(self):
        record = self.assumption()
        self.assertEqual(record.as_dict()["confidence"], 0.7)
        self.assertEqual(record.as_dict()["rationale"], "No outdoor operating requirement has been supplied")
        self.assertEqual(record.as_dict()["record_type"], "assumption")

    def test_registry_is_append_only_and_scoped_to_exact_revision(self):
        registry = ConstraintsAssumptionsRegistry()
        first = registry.register(self.constraint())
        registry.register(self.assumption())
        self.assertEqual(registry.get("constraint-1"), first)
        self.assertEqual(len(registry.list_for_design(self.design)), 2)
        self.assertEqual(len(registry.list_for_design(
            DesignRef("tacto.product", "product-1", "rev-5")
        )), 0)
        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(self.constraint())

    def test_project_listing_can_filter_domain(self):
        registry = ConstraintsAssumptionsRegistry()
        registry.register(self.constraint())
        registry.register(self.assumption(record_id="assumption-2"))
        registry.register(self.constraint(
            record_id="constraint-3",
            design_ref=DesignRef("quenting.quantum", "chip-1", "rev-1"),
        ))
        self.assertEqual(len(registry.list_for_project("project-1")), 3)
        self.assertEqual(len(registry.list_for_project("project-1", "tacto.product")), 2)

    def test_rejects_invalid_status_confidence_and_details(self):
        with self.assertRaisesRegex(ValueError, "constraint status"):
            self.constraint(status="approved")
        with self.assertRaisesRegex(ValueError, "assumption status"):
            self.assumption(status="active")
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            self.assumption(confidence=1.1)
        with self.assertRaisesRegex(TypeError, "confidence"):
            self.assumption(confidence=True)
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            self.constraint(details={"invalid": float("nan")})

    def test_requirement_binding_requires_identity_and_digest_together(self):
        with self.assertRaisesRegex(ValueError, "supplied together"):
            self.constraint(requirement_ref_id="req-1")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.constraint(requirement_ref_id="req-1", requirement_domain="tacto.product", requirement_digest="bad")
        record = self.constraint(
            requirement_ref_id="req-1", requirement_domain="tacto.product", requirement_digest="a" * 64
        )
        self.assertEqual(record.as_dict()["requirement_ref_id"], "req-1")
        with self.assertRaisesRegex(ValueError, "same domain"):
            self.constraint(requirement_ref_id="req-2", requirement_domain="quenting.quantum", requirement_digest="b" * 64)


if __name__ == "__main__":
    unittest.main()
