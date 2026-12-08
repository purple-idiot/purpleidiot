import unittest

from idiot.ai.engineering import (
    EngineeringActionRegistry, EngineeringOperationPolicy,
)
from idiot.ai.engineering_loop import (
    EngineeringAssessment,
    EngineeringFinding,
    EngineeringLoopCoordinator,
    EngineeringLoopPolicy,
    MemoryEngineeringLoopStore,
)
from idiot.eda import (
    AdapterRegistry, ArtifactRef, DesignRef, EDARequest, EDAResult,
    EDAService, MemoryJobStore, ToolCapabilities,
)


SHA = "c" * 64
OPTIONS_SCHEMA = {
    "type": "object",
    "properties": {"strict": {"type": "boolean"}},
    "required": ["strict"],
    "additionalProperties": False,
}


class FakeAdapter:
    def __init__(self):
        self._capabilities = ToolCapabilities(
            "adapter.test", "1.0", "Test EDA", "1.0",
            ("drc",), ("application/json",), ("text/plain",),
        )
        self.submissions = []
        self.provider_state = "queued"
        self.submit_failure = False
        self.validate_failure = False

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, request):
        if self.validate_failure:
            raise RuntimeError("simulated UEIF validation failure")

    def submit(self, request):
        if self.submit_failure:
            raise RuntimeError("simulated dispatch failure")
        self.submissions.append(request)
        return "provider-job-{}".format(len(self.submissions))

    def status(self, job_id):
        return self.provider_state

    def cancel(self, job_id):
        return True


def make_request(revision="rev-1", content_digest="a" * 64, request_id="request-1"):
    artifact = ArtifactRef(
        "input-" + revision, "input", "application/json",
        "workspace://input-" + revision, SHA, 20,
    )
    return EDARequest(
        request_id, "project-1",
        DesignRef("tacto.electronics", "design-1", revision, content_digest),
        "drc", (artifact,), options={"strict": True},
    )


def make_coordinator(policy=None, approval_required=True):
    adapter = FakeAdapter()
    adapters = AdapterRegistry()
    adapters.register(adapter)
    actions = EngineeringActionRegistry(
        adapters,
        clock=lambda: "2026-12-08T10:00:00+00:00",
        approval_authorizer=lambda proposal, actor: actor == "reviewer",
    )
    actions.register_policy(EngineeringOperationPolicy(
        "adapter.test", "drc", OPTIONS_SCHEMA,
        allowed_domains=("tacto.electronics",),
        accepted_input_media_types=("application/json",),
        allowed_location_schemes=("workspace", "artifact"),
        approval_required=approval_required,
    ))
    service = EDAService(adapters, MemoryJobStore())
    clock_values = iter(
        "2026-12-08T10:00:{:02d}+00:00".format(i) for i in range(60)
    )
    coordinator = EngineeringLoopCoordinator(
        actions, service, MemoryEngineeringLoopStore(),
        policy=policy or EngineeringLoopPolicy(),
        clock=lambda: next(clock_values),
    )
    return adapter, actions, service, coordinator


def successful_result(request):
    return EDAResult(
        request.digest(), "adapter.test", "1.0", "Test EDA", "1.0",
        "succeeded", "DRC completed",
    )


class EngineeringLoopTests(unittest.TestCase):
    def _complete_provider_job(self, adapter, coordinator, service, run_id):
        run = coordinator.approve(run_id, "reviewer")
        self.assertEqual(run.state, "approved")
        run = coordinator.execute(run_id)
        self.assertEqual(run.state, "running")
        adapter.provider_state = "succeeded"
        run = coordinator.refresh(run_id)
        self.assertEqual(run.state, "awaiting_assessment")
        return run

    def test_start_is_proposal_only_and_requires_human_approval(self):
        adapter, _, _, coordinator = make_coordinator()
        run = coordinator.start("run-1", make_request(), "adapter.test")
        self.assertEqual(run.state, "pending_approval")
        self.assertEqual(run.current_step.state, "pending_approval")
        self.assertEqual(adapter.submissions, [])
        self.assertEqual(run.current_step.request_digest, make_request().digest())

    def test_approval_dispatch_assessment_and_pass_complete_the_loop(self):
        adapter, _, service, coordinator = make_coordinator()
        request = make_request()
        coordinator.start("run-1", request, "adapter.test")
        run = self._complete_provider_job(adapter, coordinator, service, "run-1")
        result = successful_result(request)
        assessment = EngineeringAssessment(
            "assessment-1", request.digest(), result.digest(), "pass",
            "All configured checks passed.",
            (EngineeringFinding(
                "finding-pass", "review.coverage", "info", "Evidence attached.",
                (request.input_artifacts[0].artifact_id,),
            ),),
        )
        completed = coordinator.assess("run-1", result, assessment)
        self.assertEqual(completed.state, "completed")
        self.assertEqual(completed.current_step.assessment_outcome, "pass")
        self.assertEqual(completed.current_step.result_digest, result.digest())
        self.assertEqual(len(adapter.submissions), 1)
        package = coordinator.build_review_package("run-1", {1: result})
        self.assertEqual(package["package"]["steps"][0]["assessment"]["assessment_id"], "assessment-1")
        self.assertEqual(
            package["package"]["steps"][0]["artifacts"][0]["sha256"],
            request.input_artifacts[0].sha256,
        )
        self.assertEqual(len(package["package_digest"]), 64)

    def test_needs_correction_requires_new_immutable_revision_and_approval(self):
        adapter, _, service, coordinator = make_coordinator()
        first = make_request()
        coordinator.start("run-2", first, "adapter.test")
        self._complete_provider_job(adapter, coordinator, service, "run-2")
        result = successful_result(first)
        assessment = EngineeringAssessment(
            "assessment-2", first.digest(), result.digest(), "needs_correction",
            "One clearance violation remains.",
            (EngineeringFinding("finding-1", "drc.clearance", "error", "Clearance below configured rule."),),
        )
        waiting = coordinator.assess("run-2", result, assessment)
        self.assertEqual(waiting.state, "awaiting_correction")
        second = make_request("rev-2", "b" * 64, "request-2")
        proposed = coordinator.propose_correction("run-2", second, "adapter.test")
        self.assertEqual(proposed.state, "pending_approval")
        self.assertEqual(len(proposed.steps), 2)
        self.assertEqual(proposed.current_step.request.design_ref.revision, "rev-2")
        self.assertEqual(len(adapter.submissions), 1)  # only the first approved iteration ran

    def test_correction_cannot_reuse_revision_or_content_digest(self):
        _, _, _, coordinator = make_coordinator()
        first = make_request()
        coordinator.start("run-3", first, "adapter.test")
        run = coordinator.get("run-3")
        # Move the run into the correction gate with a valid assessed step.
        from dataclasses import replace
        assessment = EngineeringAssessment(
            "manual-assessment", run.current_step.request_digest, "e" * 64,
            "needs_correction", "Correction required.",
            (EngineeringFinding("manual-finding", "drc.width", "error", "Width violation."),),
        )
        step = replace(
            run.current_step, state="assessed",
            assessment_outcome="needs_correction",
            assessment_digest=assessment.digest(),
            result_digest="e" * 64,
            assessment=assessment,
        )
        coordinator.store.update(replace(run, steps=(step,), state="awaiting_correction"))
        with self.assertRaisesRegex(ValueError, "new revision"):
            coordinator.propose_correction("run-3", make_request(), "adapter.test")

    def test_assessment_must_match_exact_request_and_result_digest(self):
        adapter, _, service, coordinator = make_coordinator()
        request = make_request()
        coordinator.start("run-4", request, "adapter.test")
        self._complete_provider_job(adapter, coordinator, service, "run-4")
        result = successful_result(request)
        wrong = EngineeringAssessment(
            "assessment-4", "f" * 64, result.digest(), "pass", "Looks good.",
        )
        with self.assertRaisesRegex(ValueError, "request digest"):
            coordinator.assess("run-4", result, wrong)

    def test_findings_cannot_reference_unrelated_evidence(self):
        adapter, _, service, coordinator = make_coordinator()
        request = make_request()
        coordinator.start("run-5", request, "adapter.test")
        self._complete_provider_job(adapter, coordinator, service, "run-5")
        result = successful_result(request)
        assessment = EngineeringAssessment(
            "assessment-5", request.digest(), result.digest(), "pass",
            "No issues.", (EngineeringFinding(
                "finding-5", "review.note", "info", "Evidence linked.",
                ("not-in-this-result",),
            ),),
        )
        with self.assertRaisesRegex(ValueError, "outside this request"):
            coordinator.assess("run-5", result, assessment)

    def test_dispatch_failure_stops_loop_without_retrying_an_unapproved_proposal(self):
        adapter, _, _, coordinator = make_coordinator()
        coordinator.start("run-dispatch", make_request(), "adapter.test")
        coordinator.approve("run-dispatch", "reviewer")
        adapter.validate_failure = True
        stopped = coordinator.execute("run-dispatch")
        self.assertEqual(stopped.state, "stopped")
        self.assertIn("dispatch failed", stopped.stop_reason)
        self.assertEqual(adapter.submissions, [])

    def test_approved_proposal_is_rehydrated_after_host_restart(self):
        adapter, actions, service, coordinator = make_coordinator()
        request = make_request()
        coordinator.start("run-restart", request, "adapter.test")
        coordinator.approve("run-restart", "reviewer")

        # A fresh action registry models a Studio process restart. The durable
        # loop record carries the approved actor and exact request identity.
        restored_actions = EngineeringActionRegistry(
            actions.adapter_registry,
            clock=lambda: "2026-12-08T10:00:00+00:00",
            approval_authorizer=lambda proposal, actor: actor == "reviewer",
        )
        for policy in actions.list_policies():
            restored_actions.register_policy(policy)
        restored = EngineeringLoopCoordinator(
            restored_actions, service, coordinator.store,
            policy=coordinator.policy,
            clock=lambda: "2026-12-08T10:00:02+00:00",
        )
        executing = restored.execute("run-restart")
        self.assertEqual(executing.state, "running")
        self.assertEqual(executing.current_step.approved_by, "reviewer")
        self.assertEqual(len(adapter.submissions), 1)

    def test_restart_rejects_changed_trusted_action_policy(self):
        adapter, actions, service, coordinator = make_coordinator()
        coordinator.start("run-policy-change", make_request(), "adapter.test")
        coordinator.approve("run-policy-change", "reviewer")
        from dataclasses import replace
        changed_policy = replace(
            actions.list_policies()[0], max_input_artifacts=15,
        )
        changed_actions = EngineeringActionRegistry(
            actions.adapter_registry,
            approval_authorizer=lambda proposal, actor: actor == "reviewer",
        )
        changed_actions.register_policy(changed_policy)
        restored = EngineeringLoopCoordinator(
            changed_actions, service, coordinator.store,
            policy=coordinator.policy,
        )
        with self.assertRaisesRegex(ValueError, "policy changed"):
            restored.execute("run-policy-change")
        self.assertEqual(adapter.submissions, [])

    def test_approval_fails_closed_without_host_authorizer(self):
        adapter, actions, _, _ = make_coordinator()
        untrusted_host = EngineeringActionRegistry(actions.adapter_registry)
        untrusted_host.register_policy(actions.list_policies()[0])
        proposal = untrusted_host.propose(
            make_request(), "adapter.test", "proposal-no-auth",
        )
        self.assertEqual(proposal.state, "pending_approval")
        with self.assertRaisesRegex(PermissionError, "trusted host"):
            untrusted_host.approve("proposal-no-auth", "reviewer")
        self.assertEqual(adapter.submissions, [])

    def test_provider_failure_stops_without_ai_assessment(self):
        adapter, _, _, coordinator = make_coordinator()
        coordinator.start("run-6", make_request(), "adapter.test")
        coordinator.approve("run-6", "reviewer")
        coordinator.execute("run-6")
        adapter.provider_state = "failed"
        stopped = coordinator.refresh("run-6")
        self.assertEqual(stopped.state, "stopped")
        self.assertIn("failed", stopped.stop_reason)

    def test_rejection_stops_the_loop_without_provider_side_effects(self):
        adapter, _, _, coordinator = make_coordinator()
        coordinator.start("run-7", make_request(), "adapter.test")
        rejected = coordinator.reject("run-7", "reviewer")
        self.assertEqual(rejected.state, "rejected")
        self.assertEqual(adapter.submissions, [])

    def test_loop_requires_content_digest_and_approval_policy(self):
        _, _, _, coordinator = make_coordinator()
        with self.assertRaisesRegex(ValueError, "immutable content digest"):
            coordinator.start(
                "run-8", make_request(content_digest=""), "adapter.test"
            )
        _, _, _, no_approval = make_coordinator(approval_required=False)
        with self.assertRaisesRegex(ValueError, "human approval policy"):
            no_approval.start("run-9", make_request(), "adapter.test")
        with self.assertRaisesRegex(ValueError, "cannot be disabled"):
            EngineeringLoopPolicy(require_immutable_revision_digest=False)

    def test_iteration_budget_stops_before_another_correction(self):
        adapter, _, service, coordinator = make_coordinator(
            policy=EngineeringLoopPolicy(max_iterations=1, max_jobs=1)
        )
        first = make_request()
        coordinator.start("run-10", first, "adapter.test")
        self._complete_provider_job(adapter, coordinator, service, "run-10")
        result = successful_result(first)
        assessment = EngineeringAssessment(
            "assessment-10", first.digest(), result.digest(), "needs_correction",
            "Correction needed.",
            (EngineeringFinding("finding-10", "drc.width", "error", "Width violation."),),
        )
        stopped = coordinator.assess("run-10", result, assessment)
        self.assertEqual(stopped.state, "stopped")
        self.assertIn("budget exhausted", stopped.stop_reason)
        with self.assertRaisesRegex(ValueError, "not awaiting a correction"):
            coordinator.propose_correction(
                "run-10", make_request("rev-2", "b" * 64, "request-2"),
                "adapter.test",
            )

    def test_correction_cannot_cross_project_domain_or_design_identity(self):
        adapter, _, service, coordinator = make_coordinator()
        first = make_request()
        coordinator.start("run-11", first, "adapter.test")
        self._complete_provider_job(adapter, coordinator, service, "run-11")
        result = successful_result(first)
        assessment = EngineeringAssessment(
            "assessment-11", first.digest(), result.digest(), "needs_correction",
            "Correction needed.",
            (EngineeringFinding("finding-11", "drc.width", "error", "Width violation."),),
        )
        coordinator.assess("run-11", result, assessment)
        from idiot.eda import DesignRef
        cross_domain = EDARequest(
            "request-2", "project-1",
            DesignRef("quenting.ic", "design-1", "rev-2", "b" * 64),
            "drc", first.input_artifacts, options={"strict": True},
        )
        with self.assertRaisesRegex(ValueError, "same domain"):
            coordinator.propose_correction("run-11", cross_domain, "adapter.test")

    def test_correction_can_use_new_immutable_project_snapshot_for_same_design(self):
        adapter, _, service, coordinator = make_coordinator()
        first = make_request()
        coordinator.start("run-snapshot", first, "adapter.test")
        self._complete_provider_job(adapter, coordinator, service, "run-snapshot")
        result = successful_result(first)
        assessment = EngineeringAssessment(
            "assessment-snapshot", first.digest(), result.digest(),
            "needs_correction", "One rule violation remains.",
            (EngineeringFinding("finding-snapshot", "drc.width", "error", "Width violation."),),
        )
        coordinator.assess("run-snapshot", result, assessment)
        second = EDARequest(
            "request-rev-2", "project-snapshot-rev-2",
            DesignRef("tacto.electronics", "design-1", "rev-2", "d" * 64),
            "drc", first.input_artifacts, options={"strict": True},
        )
        proposed = coordinator.propose_correction(
            "run-snapshot", second, "adapter.test",
        )
        self.assertEqual(proposed.project_id, "project-1")
        self.assertEqual(proposed.current_step.request.project_id, "project-snapshot-rev-2")
        self.assertEqual(proposed.current_step.request.design_ref.design_id, "design-1")
        self.assertEqual(proposed.state, "pending_approval")


if __name__ == "__main__":
    unittest.main()
