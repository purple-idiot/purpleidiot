import unittest

from idiot.agent_workstation import (
    ApprovalRequest, AuditEvent, DEFAULT_WORKER_ROLES, TaskSnapshot, TaskSpec,
    TaskStatus, WorkerMessage, WorkerSpec, WorkerStatus,
)


class WorkstationContractsTests(unittest.TestCase):
    def test_five_specialist_roles_are_provider_neutral(self):
        self.assertEqual(len(DEFAULT_WORKER_ROLES), 5)
        self.assertEqual(
            [role.role_id for role in DEFAULT_WORKER_ROLES],
            [
                "quantum_device_physics", "physical_cad_layout",
                "simulation_engineering_analysis", "pdk_drc_lvs_foundry",
                "tapeout_manufacturing",
            ],
        )

    def test_worker_capacity_and_status_validation(self):
        worker = WorkerSpec("worker-core", "core_developer", "Core Developer",
                            status=WorkerStatus.IDLE, capabilities=("read_repository",))
        self.assertEqual(worker.status, WorkerStatus.IDLE)
        with self.assertRaises(ValueError):
            WorkerSpec("worker-core", "core_developer", "Core", max_concurrent_tasks=0)

    def test_task_rejects_self_dependency_and_duplicate_capabilities(self):
        with self.assertRaises(ValueError):
            TaskSpec("task-a", "Task", "Description", depends_on=("task-a",))
        with self.assertRaises(ValueError):
            TaskSpec("task-b", "Task", "Description",
                     required_capabilities=("run_tests", "run_tests"))

    def test_state_machine_allows_only_declared_transitions(self):
        task = TaskSnapshot(TaskSpec("task-1", "Implement", "Implement a bounded change"))
        assigned = task.transition(TaskStatus.ASSIGNED, worker_id="worker-core")
        running = assigned.transition(TaskStatus.RUNNING)
        waiting = running.transition(TaskStatus.AWAITING_APPROVAL)
        complete = waiting.transition(TaskStatus.SUCCEEDED, result_summary="Reviewed")
        self.assertEqual(running.attempt, 1)
        with self.assertRaises(ValueError):
            complete.transition(TaskStatus.RUNNING)

    def test_assignment_requires_worker_id(self):
        task = TaskSnapshot(TaskSpec("task-1", "Implement", "Description"))
        with self.assertRaises(ValueError):
            task.transition(TaskStatus.ASSIGNED)

    def test_messages_are_json_structured_and_immutable(self):
        message = WorkerMessage("message-1", "architect", "core_developer", "task-1",
                                "handoff", {"acceptance": ["tests pass"]})
        with self.assertRaises(TypeError):
            message.payload["x"] = "y"
        with self.assertRaises(ValueError):
            WorkerMessage("message-2", "architect", "architect", "task-1", "handoff", {})
        with self.assertRaises(ValueError):
            WorkerMessage("message-3", "architect", "qa_engineer", "task-1",
                          "handoff", {"bad": object()})

    def test_approval_requires_attributed_decision_and_rationale(self):
        pending = ApprovalRequest("approval-1", "task-1", "git_commit",
                                  "Commit reviewed changes", "core_developer")
        self.assertIsNone(pending.decision)
        with self.assertRaises(ValueError):
            ApprovalRequest("approval-2", "task-1", "git_push", "Push branch",
                            "systems_devops", decision="approved")
        approved = ApprovalRequest("approval-3", "task-1", "git_commit",
                                    "Commit reviewed changes", "core_developer",
                                    decision="approved", decided_by="director",
                                    rationale="Tests and review passed")
        self.assertEqual(approved.decision, "approved")

    def test_audit_event_validates_hash_chain_pointer(self):
        event = AuditEvent("event-1", "task_created", "director", "task-1",
                           {"priority": 10})
        self.assertEqual(len(event.previous_hash), 64)
        with self.assertRaises(ValueError):
            AuditEvent("event-2", "task_created", "director", "task-1",
                       {}, previous_hash="not-a-hash")


    def test_worker_message_payload_is_size_bounded(self):
        with self.assertRaises(ValueError):
            WorkerMessage("message-large", "architect", "qa_engineer", "task-1",
                          "handoff", {"content": "x" * 70000})

    def test_timestamp_requires_timezone(self):
        with self.assertRaises(ValueError):
            WorkerMessage("message-1", "architect", "qa_engineer", "task-1",
                          "handoff", {}, created_at="2026-12-09T10:00:00")


if __name__ == "__main__":
    unittest.main()
