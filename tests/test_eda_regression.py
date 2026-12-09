import unittest

from idiot.eda import (
    RevisionNodeRef, VerificationCheckRef, VerificationExecutionRecord,
    NormalizedFinding, VerificationMeasurement, VerificationResultSet,
    VerificationBaseline, compare_verification_results,
)


class RegressionComparisonTests(unittest.TestCase):
    def setUp(self):
        self.revision_a = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-1",
            content_digest="a" * 64,
        )
        self.revision_b = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-2",
            content_digest="b" * 64,
        )
        self.check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:erc",
            tool_ref="kicad", tool_version="9.0",
        )

    def result_set(self, revision, suffix, finding=True, measurement=True, unit="mm"):
        execution = VerificationExecutionRecord(
            execution_id="exec-" + suffix, check_ref=self.check,
            target_revision=revision, status="passed",
            recorded_at="2026-12-09T10:10:00+05:30",
            started_at="2026-12-09T10:00:00+05:30",
            completed_at="2026-12-09T10:05:00+05:30",
            evidence_digest=("c" if suffix == "a" else "d") * 64,
        )
        findings = ()
        measurements = ()
        if finding:
            findings = (NormalizedFinding(
                finding_id="f-1", execution=execution, code="clearance",
                severity="high" if suffix == "a" else "low",
                message="Clearance issue", source_refs=("report://erc/1",),
            ),)
        if measurement:
            measurements = (VerificationMeasurement(
                measurement_id="m-1", execution=execution,
                quantity="minimum_clearance", value=0.12 if suffix == "a" else 0.2,
                unit=unit, source_refs=("report://erc/2",),
            ),)
        return VerificationResultSet("set-" + suffix, execution, findings, measurements)

    def test_compares_findings_and_measurements_deterministically(self):
        baseline = VerificationBaseline("base-1", "Release 1", self.result_set(self.revision_a, "a"))
        candidate = self.result_set(self.revision_b, "b")
        result = compare_verification_results("comparison-1", baseline, candidate)
        self.assertEqual(result.findings[0]["status"], "changed")
        self.assertEqual(result.findings[0]["baseline_severity"], "high")
        self.assertEqual(result.findings[0]["candidate_severity"], "low")
        self.assertAlmostEqual(result.measurements[0]["delta"], 0.08)
        self.assertEqual(len(result.digest()), 64)

    def test_marks_missing_findings_resolved_and_new_findings_added(self):
        old = self.result_set(self.revision_a, "a")
        new = self.result_set(self.revision_b, "b", finding=False, measurement=False)
        result = compare_verification_results(
            "comparison-2", VerificationBaseline("base-1", "Release 1", old), new,
        )
        self.assertEqual(result.findings[0]["status"], "resolved")
        added = self.result_set(self.revision_b, "b")
        empty = self.result_set(self.revision_a, "a", finding=False, measurement=False)
        result = compare_verification_results(
            "comparison-3", VerificationBaseline("base-2", "Empty baseline", empty), added,
        )
        self.assertEqual(result.findings[0]["status"], "added")

    def test_never_converts_incompatible_units(self):
        old = self.result_set(self.revision_a, "a")
        new = self.result_set(self.revision_b, "b", unit="um")
        result = compare_verification_results(
            "comparison-4", VerificationBaseline("base-1", "Release 1", old), new,
        )
        self.assertEqual(result.measurements[0]["status"], "incomparable")
        self.assertIsNone(result.measurements[0]["delta"])

    def test_rejects_different_checks_and_design_objects(self):
        baseline = VerificationBaseline("base-1", "Release 1", self.result_set(self.revision_a, "a"))
        other_check = VerificationCheckRef(
            check_id="drc-1", domain="tacto.product", method="test",
            title="Design rule check", source_ref="tacto:drc",
            tool_ref="kicad", tool_version="9.0",
        )
        execution = VerificationExecutionRecord(
            execution_id="exec-c", check_ref=other_check,
            target_revision=self.revision_b, status="passed",
            recorded_at="2026-12-09T10:10:00+05:30",
            started_at="2026-12-09T10:00:00+05:30",
            completed_at="2026-12-09T10:05:00+05:30",
            evidence_digest="e" * 64,
        )
        foreign = VerificationResultSet("set-c", execution)
        with self.assertRaisesRegex(ValueError, "same verification check"):
            compare_verification_results("comparison-5", baseline, foreign)

    def test_rejects_same_revision(self):
        same = self.result_set(self.revision_a, "b")
        baseline = VerificationBaseline("base-1", "Release 1", self.result_set(self.revision_a, "a"))
        with self.assertRaisesRegex(ValueError, "distinct immutable"):
            compare_verification_results("comparison-6", baseline, same)


if __name__ == "__main__":
    unittest.main()
