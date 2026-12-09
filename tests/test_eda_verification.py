import unittest

from idiot.eda import (
    RequirementRef, VerificationCheckRef, RequirementVerificationLink,
    VerificationExecutionRecord, VerificationMappingRegistry,
    RevisionNodeRef, DesignRef, PayloadRef,
)


class VerificationMappingTests(unittest.TestCase):
    def setUp(self):
        self.design = DesignRef(
            project_id="project-1", domain="tacto.product",
            design_id="board-1", revision="rev-3",
        )
        self.requirement = RequirementRef.from_payload(
            requirement_ref_id="req-1", domain_requirement_id="TACTO-REQ-1",
            design_ref=self.design, source_ref="product-spec",
            owner_ref="tacto", payload_ref=PayloadRef(
                payload_id="payload-1", media_type="application/json",
                size_bytes=2,
            ), payload_bytes=b"{}", recorded_at="2026-12-09T10:00:00+05:30",
        )
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-3",
            content_digest="a" * 64,
        )
        self.check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:verification:erc",
            tool_ref="kicad", tool_version="9.0",
            configuration_digest="b" * 64,
        )

    def mapping(self, **overrides):
        values = dict(
            mapping_id="map-1", requirement_ref_id=self.requirement.requirement_ref_id,
            requirement_domain=self.requirement.domain,
            requirement_digest=self.requirement.digest(),
            target_revision=self.revision, check_ref=self.check,
            recorded_at="2026-12-09T10:01:00+05:30",
        )
        values.update(overrides)
        return RequirementVerificationLink(**values)

    def test_check_ref_is_immutable_and_digest_bound(self):
        self.assertEqual(len(self.check.digest()), 64)
        with self.assertRaises(Exception):
            self.check.title = "changed"

    def test_requirement_factory_binds_exact_digest_and_revision(self):
        mapping = RequirementVerificationLink.from_requirement(
            self.requirement, self.revision, "map-1",
            "2026-12-09T10:01:00+05:30", check_ref=self.check,
        )
        self.assertEqual(mapping.requirement_digest, self.requirement.digest())
        self.assertEqual(mapping.mapping_state, "mapped")

    def test_exception_requires_reason_and_no_check(self):
        with self.assertRaisesRegex(ValueError, "requires a rationale"):
            self.mapping(check_ref=None, exception_state="waived", rationale="")
        exception = self.mapping(
            check_ref=None, exception_state="not_applicable",
            rationale="No electrical netlist exists for this mechanical-only revision",
        )
        self.assertEqual(exception.mapping_state, "not_applicable")

    def test_cross_domain_requirement_check_and_revision_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "same domain"):
            self.mapping(requirement_domain="quenting.quantum")
        other = VerificationCheckRef(
            check_id="q-check", domain="quenting.quantum", method="simulation",
            title="Quantum simulation", source_ref="quenting:check",
        )
        with self.assertRaisesRegex(ValueError, "same domain"):
            self.mapping(check_ref=other)

    def test_registry_requires_registered_check_and_exact_revision_mapping(self):
        registry = VerificationMappingRegistry()
        registry.register_check(self.check)
        mapping = registry.add_mapping(self.mapping())
        self.assertEqual(registry.list_for_requirement("req-1"), (mapping,))
        unregistered = VerificationCheckRef(
            check_id="other", domain="tacto.product", method="inspection",
            title="Visual inspection", source_ref="tacto:check",
        )
        with self.assertRaisesRegex(KeyError, "other"):
            registry.add_mapping(self.mapping(mapping_id="map-2", check_ref=unregistered))

    def test_execution_cannot_claim_pass_without_evidence_and_timestamps(self):
        with self.assertRaisesRegex(ValueError, "require timestamps and evidence_digest"):
            VerificationExecutionRecord(
                execution_id="run-1", check_ref=self.check,
                target_revision=self.revision, status="passed",
                recorded_at="2026-12-09T11:00:00+05:30",
            )

    def test_execution_requires_exact_check_revision_mapping(self):
        registry = VerificationMappingRegistry()
        registry.register_check(self.check)
        registry.add_mapping(self.mapping())
        execution = VerificationExecutionRecord(
            execution_id="run-1", check_ref=self.check,
            target_revision=self.revision, status="passed",
            recorded_at="2026-12-09T11:00:00+05:30",
            started_at="2026-12-09T10:50:00+05:30",
            completed_at="2026-12-09T10:55:00+05:30",
            evidence_digest="c" * 64,
        )
        registry.add_execution(execution)
        self.assertEqual(registry.list_executions(self.check, self.revision), (execution,))
        with self.assertRaisesRegex(ValueError, "same check and exact revision"):
            registry.add_execution(VerificationExecutionRecord(
                execution_id="run-2", check_ref=self.check,
                target_revision=RevisionNodeRef(
                    project_id="project-1", domain="tacto.product",
                    object_kind="design", object_id="board-1", revision="rev-4",
                ), status="planned", recorded_at="2026-12-09T11:00:00+05:30",
            ))

    def test_blocked_requires_rationale_and_planned_cannot_claim_execution(self):
        with self.assertRaisesRegex(ValueError, "requires a rationale"):
            VerificationExecutionRecord(
                execution_id="run-1", check_ref=self.check,
                target_revision=self.revision, status="blocked",
                recorded_at="2026-12-09T11:00:00+05:30",
            )
        with self.assertRaisesRegex(ValueError, "cannot claim execution evidence"):
            VerificationExecutionRecord(
                execution_id="run-2", check_ref=self.check,
                target_revision=self.revision, status="planned",
                recorded_at="2026-12-09T11:00:00+05:30",
                started_at="2026-12-09T10:50:00+05:30",
            )


if __name__ == "__main__":
    unittest.main()
