import unittest

from idiot.eda import (
    RevisionNodeRef, VerificationCheckRef, VerificationInputRequirement,
    VerificationTestProfile, VerificationPlan, WorkflowStep,
    VerificationWorkflowDAG, WorkflowExecutionState,
)


class WorkflowDagTests(unittest.TestCase):
    def setUp(self):
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-7",
            content_digest="a" * 64,
        )
        self.profiles = tuple(
            VerificationTestProfile(
                VerificationCheckRef(
                    check_id=key, domain="tacto.product", method="test",
                    title=key, source_ref="tacto:" + key,
                    tool_ref="kicad", tool_version="9.0",
                ),
                "kicad", "kicad-ipc", "2.1.0", "KiCad", "9.0",
                "design_inspection",
                (VerificationInputRequirement("board", ("application/x-kicad-pcb",)),),
            )
            for key in ("a", "b", "c", "d")
        )
        self.plan = VerificationPlan("plan-1", "tacto.product", self.revision, self.profiles)

    def workflow(self, steps=None, limit=2):
        if steps is None:
            steps = (
                WorkflowStep("prepare", self.profiles[0].profile_id),
                WorkflowStep("parallel-a", self.profiles[1].profile_id, ("prepare",)),
                WorkflowStep("parallel-b", self.profiles[2].profile_id, ("prepare",)),
                WorkflowStep("final", self.profiles[3].profile_id, ("parallel-a", "parallel-b")),
            )
        return VerificationWorkflowDAG("workflow-1", self.plan, steps, limit)

    def test_topological_order_is_deterministic(self):
        first = self.workflow()
        second = self.workflow(tuple(reversed(first.steps)))
        self.assertEqual(first.topological_order, second.topological_order)
        self.assertEqual(first.digest(), second.digest())
        self.assertEqual(first.topological_order, ("prepare", "parallel-a", "parallel-b", "final"))

    def test_workflow_step_definition_is_immutable(self):
        step = WorkflowStep("prepare", self.profiles[0].profile_id)
        with self.assertRaisesRegex(AttributeError, "immutable"):
            step.step_id = "changed"

    def test_dag_contract_is_immutable_and_dependency_order_is_canonical(self):
        base = self.workflow()
        alternate = self.workflow((
            WorkflowStep("prepare", self.profiles[0].profile_id),
            WorkflowStep("parallel-a", self.profiles[1].profile_id, ("prepare",)),
            WorkflowStep("parallel-b", self.profiles[2].profile_id, ("prepare",)),
            WorkflowStep("final", self.profiles[3].profile_id, ("parallel-b", "parallel-a")),
        ))
        self.assertEqual(base.digest(), alternate.digest())
        with self.assertRaisesRegex(AttributeError, "immutable"):
            base.max_concurrency = 99

    def test_rejects_missing_dependencies_cycles_duplicate_ids_and_unknown_profiles(self):
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            self.workflow((WorkflowStep("a", self.profiles[0].profile_id, ("missing",)),))
        with self.assertRaisesRegex(ValueError, "cycle"):
            self.workflow((
                WorkflowStep("a", self.profiles[0].profile_id, ("b",)),
                WorkflowStep("b", self.profiles[1].profile_id, ("a",)),
                WorkflowStep("c", self.profiles[2].profile_id),
                WorkflowStep("d", self.profiles[3].profile_id),
            ))
        with self.assertRaisesRegex(ValueError, "unique"):
            self.workflow((
                WorkflowStep("same", self.profiles[0].profile_id),
                WorkflowStep("same", self.profiles[1].profile_id),
                WorkflowStep("c", self.profiles[2].profile_id),
                WorkflowStep("d", self.profiles[3].profile_id),
            ))
        with self.assertRaisesRegex(ValueError, "absent from its plan"):
            self.workflow((
                WorkflowStep("a", "unknown"),
                WorkflowStep("b", self.profiles[1].profile_id),
                WorkflowStep("c", self.profiles[2].profile_id),
                WorkflowStep("d", self.profiles[3].profile_id),
            ))

    def test_requires_complete_plan_profile_coverage_and_positive_limit(self):
        with self.assertRaisesRegex(ValueError, "every profile"):
            self.workflow((WorkflowStep("only", self.profiles[0].profile_id),))
        with self.assertRaisesRegex(ValueError, "positive"):
            self.workflow(limit=0)

    def test_dispatch_is_bounded_and_deterministic(self):
        state = WorkflowExecutionState(self.workflow(limit=2))
        self.assertEqual(state.dispatch_ready(), ("prepare",))
        self.assertEqual(state.dispatch_ready(), ())
        state.complete("prepare", "passed")
        self.assertEqual(state.dispatch_ready(), ("parallel-a", "parallel-b"))
        self.assertEqual(state.dispatch_ready(), ())
        state.complete("parallel-b", "passed")
        state.complete("parallel-a", "passed")
        self.assertEqual(state.dispatch_ready(), ("final",))
        state.complete("final", "passed")
        self.assertEqual(state.status, "passed")

    def test_failure_blocks_transitive_dependents_but_not_independent_work(self):
        steps = (
            WorkflowStep("root-a", self.profiles[0].profile_id),
            WorkflowStep("root-b", self.profiles[1].profile_id),
            WorkflowStep("child", self.profiles[2].profile_id, ("root-a",)),
            WorkflowStep("grandchild", self.profiles[3].profile_id, ("child",)),
        )
        state = WorkflowExecutionState(self.workflow(steps, limit=2))
        self.assertEqual(state.dispatch_ready(), ("root-a", "root-b"))
        state.complete("root-a", "failed", "provider returned non-zero status")
        self.assertEqual(state.state_of("child"), "blocked")
        self.assertEqual(state.state_of("grandchild"), "blocked")
        self.assertEqual(state.state_of("root-b"), "running")
        state.complete("root-b", "passed")
        self.assertEqual(state.status, "failed")

    def test_failed_completion_requires_rationale_without_mutating_state(self):
        state = WorkflowExecutionState(self.workflow())
        state.dispatch_ready()
        with self.assertRaisesRegex(ValueError, "require a rationale"):
            state.complete("prepare", "failed")
        self.assertEqual(state.state_of("prepare"), "running")
        with self.assertRaisesRegex(ValueError, "only running"):
            state.complete("parallel-a", "passed")


if __name__ == "__main__":
    unittest.main()
