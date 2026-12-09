import unittest

from idiot.eda import (
    FailureTriageCase, FailureTriageLink, FailureTriageWorkspace,
    NormalizedFinding, RevisionNodeRef, VerificationCheckRef,
    VerificationExecutionRecord, VerificationResultSet,
)


class FailureTriageWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-1",
            content_digest="a" * 64,
        )
        check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:erc",
            tool_ref="kicad", tool_version="9.0",
        )
        execution = VerificationExecutionRecord(
            execution_id="exec-1", check_ref=check,
            target_revision=self.revision, status="failed",
            recorded_at="2026-12-09T10:10:00+05:30",
            started_at="2026-12-09T10:00:00+05:30",
            completed_at="2026-12-09T10:05:00+05:30",
            evidence_digest="b" * 64,
        )
        finding = NormalizedFinding(
            finding_id="finding-1", execution=execution, code="clearance",
            severity="high", message="Insufficient clearance",
            source_refs=("report://erc/1",),
        )
        self.result_set = VerificationResultSet(
            "result-set-1", execution, (finding,), (),
        )
        self.case = FailureTriageCase(
            case_id="case-1", title="Investigate clearance finding",
            result_set=self.result_set, finding_id="finding-1",
            created_at="2026-12-09T10:20:00+05:30", created_by="engineer:1",
        )

    def link(self, **overrides):
        values = {
            "link_id": "link-1", "target_kind": "constraint",
            "target_id": "constraint-1", "target_digest": "c" * 64,
            "target_revision_digest": self.revision.digest(),
            "relationship": "constrains", "actor_ref": "engineer:1",
            "recorded_at": "2026-12-09T10:30:00+05:30",
            "rationale": "The clearance requirement governs this finding.",
        }
        values.update(overrides)
        return FailureTriageLink(**values)

    def test_case_binds_exact_finding_execution_and_revision(self):
        data = self.case.as_dict()
        self.assertEqual(data["source"]["finding_id"], "finding-1")
        self.assertEqual(data["source"]["execution_digest"], self.result_set.execution.digest())
        self.assertEqual(data["source"]["revision_digest"], self.revision.digest())
        self.assertEqual(len(self.case.digest()), 64)

    def test_rejects_unknown_finding_and_wrong_revision_link(self):
        with self.assertRaisesRegex(ValueError, "exact source result set"):
            FailureTriageCase(
                case_id="bad", title="Bad", result_set=self.result_set,
                finding_id="missing", created_at="2026-12-09T10:20:00+05:30",
                created_by="engineer:1",
            )
        with self.assertRaisesRegex(ValueError, "exact design revision"):
            self.case.with_link(self.link(target_revision_digest="d" * 64))

    def test_link_kind_relationship_and_digest_are_validated(self):
        with self.assertRaisesRegex(ValueError, "not valid"):
            self.link(target_kind="artifact", relationship="constrains")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.link(target_digest="bad")

    def test_workspace_keeps_append_only_snapshots(self):
        workspace = FailureTriageWorkspace()
        workspace.create_case(self.case)
        linked = workspace.add_link("case-1", self.link())
        closed = workspace.transition(
            "case-1", "closed", "engineer:2",
            "2026-12-09T11:00:00+05:30", "Reviewed and dispositioned by domain owner.",
        )
        self.assertEqual(len(workspace.history("case-1")), 3)
        self.assertEqual(len(workspace.history("case-1")[0].links), 0)
        self.assertEqual(len(linked.links), 1)
        self.assertEqual(closed.status, "closed")
        self.assertEqual(len(workspace.list_for_revision(self.revision)), 1)

    def test_rejects_invalid_state_transitions_and_requires_rationale(self):
        with self.assertRaisesRegex(ValueError, "requires a rationale"):
            self.case.transition(
                "closed", "engineer:2", "2026-12-09T11:00:00+05:30", "",
            )
        closed = self.case.transition(
            "closed", "engineer:2", "2026-12-09T11:00:00+05:30", "Reviewed.",
        )
        with self.assertRaisesRegex(ValueError, "invalid triage case transition"):
            closed.transition(
                "investigating", "engineer:2",
                "2026-12-09T11:10:00+05:30", "Reopen.",
            )

    def test_deterministic_link_and_case_digests(self):
        first = self.link()
        second = self.link()
        self.assertEqual(first.digest(), second.digest())
        self.assertEqual(self.case.with_link(first).digest(), self.case.with_link(second).digest())


if __name__ == "__main__":
    unittest.main()
