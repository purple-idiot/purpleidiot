import unittest

from idiot.eda import (
    ArtifactRef, AssumptionRecord, ConstraintRecord, DesignObjectRef, DesignRef,
    NativeArtifactRecord, PayloadRef, RequirementRef, RequirementTraceLink,
    RevisionNodeRef, ReviewDecisionLedger, ReviewDecisionRecord,
    VerificationCheckRef, RequirementVerificationLink,
    VerificationExecutionRecord, RevisionImpactEdge, RevisionImpactGraph,
    build_engineering_readiness_report,
)


class EngineeringReadinessTests(unittest.TestCase):
    def setUp(self):
        self.design = DesignRef(
            domain="tacto.product", design_id="board-1", revision="rev-3",
            content_digest="a" * 64,
        )
        self.target = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-3",
            content_digest="a" * 64,
        )
        self.requirement = RequirementRef.from_payload(
            requirement_ref_id="req-1", domain_requirement_id="TACTO-REQ-1",
            design_ref=self.design, source_ref="product-spec", owner_ref="tacto",
            payload_ref=PayloadRef(kind="requirement", uri="memory://req-1"),
            payload_bytes=b'{"voltage":5}', recorded_at="2026-12-09T10:00:00+05:30",
        )
        self.trace = RequirementTraceLink.from_requirement(
            self.requirement,
            DesignObjectRef(
                domain="tacto.product", object_id="board-1", revision="rev-3",
                object_kind="design", content_digest="a" * 64,
            ),
            "implements", "covered", "2026-12-09T10:01:00+05:30", "trace-1",
        )
        self.artifact = NativeArtifactRecord(
            artifact_ref=ArtifactRef(
                artifact_id="artifact-1", role="output", media_type="application/kicad",
                location="host://artifacts/board.kicad_pcb", sha256="b" * 64,
                size_bytes=10,
            ),
            project_id="project-1", design_ref=self.design,
            source_tool="kicad", source_tool_version="9.0",
            format_name="kicad_pcb", format_version="9",
            recorded_at="2026-12-09T10:02:00+05:30",
        )
        self.constraint = ConstraintRecord(
            record_id="constraint-1", project_id="project-1",
            design_ref=self.design, title="Board envelope",
            statement="Must fit the enclosure", source_ref="mechanical-spec",
            owner_ref="tacto", recorded_at="2026-12-09T10:03:00+05:30",
            status="retired",
        )
        self.assumption = AssumptionRecord(
            record_id="assumption-1", project_id="project-1",
            design_ref=self.design, title="Ambient condition",
            statement="Indoor ambient", source_ref="environment-spec",
            owner_ref="tacto", recorded_at="2026-12-09T10:03:00+05:30",
            status="accepted", rationale="Confirmed by product owner",
        )
        self.check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:check:erc",
            tool_ref="kicad", tool_version="9.0",
        )
        self.mapping = RequirementVerificationLink.from_requirement(
            self.requirement, self.target, "mapping-1",
            "2026-12-09T10:04:00+05:30", check_ref=self.check,
        )
        self.execution = VerificationExecutionRecord(
            execution_id="execution-1", check_ref=self.check,
            target_revision=self.target, status="passed",
            recorded_at="2026-12-09T10:06:00+05:30",
            started_at="2026-12-09T10:05:00+05:30",
            completed_at="2026-12-09T10:05:30+05:30",
            evidence_digest="c" * 64,
        )
        self.reviews = ReviewDecisionLedger()
        self.reviews.record_decision(ReviewDecisionRecord(
            decision_id="review-1", target=self.target,
            reviewer_ref="user:reviewer", decision="approved",
            decided_at="2026-12-09T10:07:00+05:30",
            rationale="Reviewed submitted evidence",
        ))

    def report(self, **overrides):
        values = dict(
            report_id="readiness-1", target_revision=self.target,
            as_of="2026-12-09T10:08:00+05:30",
            requirements=(self.requirement,), trace_links=(self.trace,),
            artifacts=(self.artifact,), constraints=(self.constraint,),
            assumptions=(self.assumption,), verification_mappings=(self.mapping,),
            verification_executions=(self.execution,), review_ledger=self.reviews,
            max_evidence_age_seconds=3600,
        )
        values.update(overrides)
        return build_engineering_readiness_report(**values)

    def test_complete_evidence_is_not_called_domain_ready(self):
        report = self.report()
        self.assertEqual(report.status, "evidence_complete_pending_domain_acceptance")
        self.assertEqual(report.counts["blockers"], 0)
        self.assertEqual(report.counts["requirements"], 1)
        self.assertEqual(len(report.digest()), 64)

    def test_missing_trace_and_verification_are_blockers(self):
        report = self.report(trace_links=(), verification_mappings=(), verification_executions=())
        codes = {finding.code for finding in report.findings}
        self.assertEqual(report.status, "blocked")
        self.assertIn("requirement_trace_missing", codes)
        self.assertIn("verification_mapping_missing", codes)

    def test_execution_must_pass_for_exact_revision(self):
        failed = VerificationExecutionRecord(
            execution_id="execution-failed", check_ref=self.check,
            target_revision=self.target, status="failed",
            recorded_at="2026-12-09T10:06:00+05:30",
            started_at="2026-12-09T10:05:00+05:30",
            completed_at="2026-12-09T10:05:30+05:30",
            evidence_digest="d" * 64,
        )
        report = self.report(verification_executions=(failed,))
        self.assertIn("verification_failed", {item.code for item in report.findings})

    def test_pending_converted_artifact_is_blocking(self):
        converted = NativeArtifactRecord(
            artifact_ref=ArtifactRef(
                artifact_id="converted-1", role="output", media_type="application/oasis",
                location="host://converted/out.oas", sha256="e" * 64,
            ),
            project_id="project-1", design_ref=self.design,
            source_tool="converter", source_tool_version="1",
            format_name="oasis", format_version="1", recorded_at="2026-12-09T10:02:00+05:30",
            origin_kind="converted", conversion_id="conversion-1",
        )
        from idiot.eda import ArtifactConversionRecord
        conversion = ArtifactConversionRecord(
            conversion_id="conversion-1", source_artifact_id="artifact-1",
            output_artifact_id="converted-1", conversion_tool="converter",
            conversion_tool_version="1", operation="export",
            review_status="pending",
        )
        report = self.report(artifacts=(self.artifact, converted), conversions=(conversion,))
        self.assertIn("conversion_review_pending", {item.code for item in report.findings})

    def test_impact_graph_is_reported_as_candidate_not_stale_fact(self):
        other = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="layout", object_id="layout-2", revision="rev-1",
        )
        graph = RevisionImpactGraph()
        graph.register_node(self.target)
        graph.register_node(other)
        graph.add_edge(RevisionImpactEdge(
            edge_id="edge-1", source=self.target, target=other,
            relationship="generated_from", recorded_at="2026-12-09T10:00:00+05:30",
        ))
        report = self.report(impact_graph=graph)
        self.assertEqual(len(report.impact_candidates), 1)
        self.assertIn("declared_impact_candidate", {item.code for item in report.findings})

    def test_stale_evidence_uses_explicit_host_threshold(self):
        report = self.report(max_evidence_age_seconds=10)
        self.assertIn("verification_evidence_stale", {item.code for item in report.findings})

    def test_omitted_snapshot_sections_are_not_treated_as_empty_success(self):
        report = build_engineering_readiness_report(
            report_id="missing-snapshot", target_revision=self.target,
            as_of="2026-12-09T10:08:00+05:30",
        )
        self.assertEqual(report.status, "blocked")
        missing = {
            item.subject_ref for item in report.findings
            if item.code == "snapshot_section_unavailable"
        }
        self.assertIn("requirements", missing)
        self.assertIn("verification_executions", missing)

    def test_naive_as_of_timestamp_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            self.report(as_of="2026-12-09T10:08:00")

    def test_cross_domain_requirement_is_rejected(self):
        foreign = RequirementRef.from_payload(
            requirement_ref_id="q-req", domain_requirement_id="Q-1",
            design_ref=DesignRef(domain="quenting.quantum", design_id="q", revision="r1"),
            source_ref="q-spec", owner_ref="quenting",
            payload_ref=PayloadRef(kind="requirement", uri="memory://q"),
            payload_bytes=b"q", recorded_at="2026-12-09T10:00:00+05:30",
        )
        with self.assertRaisesRegex(ValueError, "target revision domain"):
            self.report(requirements=(foreign,))


if __name__ == "__main__":
    unittest.main()
