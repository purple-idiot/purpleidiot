import hashlib
import unittest

from idiot.eda import DesignRef, PayloadRef, RequirementRef
from idiot.eda.traceability import DesignObjectRef, RequirementTraceLink


class RequirementDesignTraceabilityTests(unittest.TestCase):
    def setUp(self):
        self.requirement = RequirementRef.from_payload(
            requirement_ref_id="ueif-req-1",
            domain_requirement_id="req-1",
            design_ref=DesignRef("tacto.product", "product-1", "rev-3"),
            source_ref="brief/rev-2",
            owner_ref="engineering",
            payload_ref=PayloadRef("requirement", "workspace://req/1"),
            payload_bytes=b'{"statement":"stay below 60 C"}',
            recorded_at="2026-12-09T00:00:00Z",
        )
        self.target = DesignObjectRef(
            "tacto.product", "thermal-enclosure", "rev-8", "mechanical_component",
            hashlib.sha256(b"enclosure-rev-8").hexdigest(),
        )

    def make_link(self, **overrides):
        values = {
            "requirement_ref": self.requirement,
            "design_object_ref": self.target,
            "relationship": "implements",
            "coverage_state": "covered",
            "recorded_at": "2026-12-09T00:01:00Z",
            "trace_link_id": "trace-1",
        }
        values.update(overrides)
        return RequirementTraceLink.from_requirement(**values)

    def test_link_binds_exact_requirement_and_design_revision(self):
        link = self.make_link()
        self.assertEqual(link.requirement_ref_id, self.requirement.requirement_ref_id)
        self.assertEqual(link.requirement_digest, self.requirement.digest())
        self.assertEqual(link.design_object_ref.revision, "rev-8")
        self.assertEqual(link.as_dict()["domain"], "tacto.product")
        self.assertEqual(len(link.digest()), 64)

    def test_link_changes_when_requirement_revision_changes(self):
        first = self.make_link()
        changed = RequirementRef.from_payload(
            requirement_ref_id="ueif-req-1",
            domain_requirement_id="req-1",
            design_ref=DesignRef("tacto.product", "product-1", "rev-4"),
            source_ref="brief/rev-2",
            owner_ref="engineering",
            payload_ref=PayloadRef("requirement", "workspace://req/1"),
            payload_bytes=b'{"statement":"stay below 55 C"}',
            recorded_at="2026-12-09T00:00:00Z",
        )
        second = self.make_link(requirement_ref=changed)
        self.assertNotEqual(first.requirement_digest, second.requirement_digest)
        self.assertNotEqual(first.digest(), second.digest())

    def test_rejects_cross_domain_trace(self):
        target = DesignObjectRef("quenting.quantum", "qubit-1", "rev-2", "qubit")
        with self.assertRaisesRegex(ValueError, "same domain"):
            self.make_link(design_object_ref=target)

    def test_explicit_noncovered_states_require_rationale(self):
        for state in ("partial", "uncovered", "unknown", "not_applicable"):
            with self.subTest(state=state):
                with self.assertRaisesRegex(ValueError, "explicit rationale"):
                    self.make_link(coverage_state=state)
                link = self.make_link(
                    coverage_state=state, rationale="Awaiting domain design review"
                )
                self.assertEqual(link.coverage_state, state)

    def test_rejects_invalid_revision_digest_relationship_and_schema(self):
        with self.assertRaisesRegex(ValueError, "content_digest"):
            DesignObjectRef("tacto.product", "obj", "rev-1", "part", "bad")
        with self.assertRaisesRegex(ValueError, "relationship"):
            self.make_link(relationship="verifies")
        link = self.make_link()
        values = link.__dict__.copy()
        values["schema_version"] = "2.0"
        with self.assertRaisesRegex(ValueError, "schema"):
            RequirementTraceLink(**values)


if __name__ == "__main__":
    unittest.main()
