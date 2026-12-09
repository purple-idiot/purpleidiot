import unittest

from idiot.eda import DesignRef, PayloadRef, RequirementRef


class RequirementIntakeContractTests(unittest.TestCase):
    def setUp(self):
        self.design = DesignRef("tacto.product", "product-1", "rev-3")
        self.payload = PayloadRef("domain-requirement", "workspace://requirements/r1")
        self.content = b'{"requirement_id":"req-1","statement":"Operate below 60C"}'

    def make_ref(self, **overrides):
        values = {
            "requirement_ref_id": "ueif-req-1",
            "domain_requirement_id": "req-1",
            "design_ref": self.design,
            "source_ref": "customer-brief/rev-2",
            "owner_ref": "engineering/team-a",
            "payload_ref": self.payload,
            "payload_bytes": self.content,
            "recorded_at": "2026-12-09T00:00:00Z",
        }
        values.update(overrides)
        return RequirementRef.from_payload(**values)

    def test_intake_binds_payload_digest_and_domain_design(self):
        ref = self.make_ref()
        self.assertEqual(ref.domain, "tacto.product")
        self.assertEqual(len(ref.payload_digest), 64)
        self.assertEqual(ref.as_dict()["domain_requirement_id"], "req-1")
        self.assertEqual(ref.digest(), ref.digest())

    def test_payload_change_changes_digest(self):
        first = self.make_ref()
        second = self.make_ref(payload_bytes=self.content + b" ")
        self.assertNotEqual(first.payload_digest, second.payload_digest)

    def test_rejects_empty_or_non_bytes_payload(self):
        with self.assertRaisesRegex(TypeError, "non-empty bytes"):
            self.make_ref(payload_bytes=b"")
        with self.assertRaisesRegex(TypeError, "non-empty bytes"):
            self.make_ref(payload_bytes="not bytes")

    def test_rejects_invalid_digest_and_schema(self):
        values = {
            "requirement_ref_id": "r",
            "domain_requirement_id": "domain-r",
            "design_ref": self.design,
            "source_ref": "unknown",
            "owner_ref": "unassigned",
            "payload_ref": self.payload,
            "payload_digest": "bad",
            "recorded_at": "2026-12-09T00:00:00Z",
        }
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            RequirementRef(**values)
        values["payload_digest"] = "a" * 64
        values["schema_version"] = "2.0"
        with self.assertRaisesRegex(ValueError, "schema"):
            RequirementRef(**values)

    def test_domain_is_taken_from_design_identity(self):
        ref = self.make_ref()
        self.assertEqual(ref.as_dict()["domain"], ref.design_ref.domain)

    def test_missing_source_or_owner_must_be_explicit(self):
        with self.assertRaisesRegex(ValueError, "source_ref"):
            self.make_ref(source_ref="")
        with self.assertRaisesRegex(ValueError, "owner_ref"):
            self.make_ref(owner_ref="")


if __name__ == "__main__":
    unittest.main()
