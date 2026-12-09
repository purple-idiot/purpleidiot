import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from idiot.agent_workstation import TaskSpec, TaskStatus, WorkerMessage, WorkerSpec, WorkerStatus, WorkstationStore


class WorkstationSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = WorkstationStore(Path(self.temp.name) / "workstation.sqlite3")
        self.store.register_worker(WorkerSpec(
            "worker-core", "core_developer", "Core Developer",
            status=WorkerStatus.IDLE,
            capabilities=("read_repository", "write_worktree", "run_tests"),
        ))
        self.store.register_worker(WorkerSpec(
            "worker-qa", "qa_engineer", "QA Engineer",
            status=WorkerStatus.IDLE, capabilities=("read_repository", "run_tests"),
        ))

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_claims_highest_priority_compatible_task(self):
        self.store.submit_tasks((
            TaskSpec("task-low", "Low", "Lower priority", priority=50),
            TaskSpec("task-high", "High", "Higher priority", priority=1),
        ))
        self.store.decide_approval("task-high", "approved", decided_by="director", rationale="Approved for execution")
        self.store.decide_approval("task-low", "approved", decided_by="director", rationale="Approved for execution")
        task = self.store.claim_next("worker-core")
        self.assertEqual(task.spec.task_id, "task-high")
        self.assertEqual(task.status, TaskStatus.ASSIGNED)
        self.assertIsNone(self.store.claim_next("worker-core"))

    def test_dependencies_gate_downstream_work(self):
        self.store.submit_tasks((
            TaskSpec("task-a", "A", "First stage"),
            TaskSpec("task-b", "B", "Second stage", depends_on=("task-a",)),
        ))
        self.store.decide_approval("task-a", "approved", decided_by="director", rationale="Start first stage")
        self.store.decide_approval("task-b", "approved", decided_by="director", rationale="Approve dependent stage")
        self.assertEqual(self.store.claim_next("worker-core").spec.task_id, "task-a")
        self.assertIsNone(self.store.claim_next("worker-core"))
        self.store.transition_task("task-a", TaskStatus.RUNNING)
        self.store.transition_task("task-a", TaskStatus.SUCCEEDED, result_summary="done")
        self.assertEqual(self.store.claim_next("worker-core").spec.task_id, "task-b")

    def test_invalid_dependency_graph_is_rejected_without_partial_insert(self):
        with self.assertRaises(ValueError):
            self.store.submit_tasks((
                TaskSpec("task-a", "A", "A", depends_on=("task-b",)),
                TaskSpec("task-b", "B", "B", depends_on=("task-a",)),
            ))
        self.assertEqual(self.store.list_tasks(), ())

    def test_unknown_dependency_is_rejected(self):
        with self.assertRaises(ValueError):
            self.store.submit_tasks((TaskSpec("task-a", "A", "A", depends_on=("missing",)),))


    def test_tasks_requiring_approval_cannot_be_claimed_until_approved(self):
        self.store.submit_tasks((TaskSpec("task-approval", "Approved task", "Needs human approval"),))
        self.assertIsNone(self.store.claim_next("worker-core"))
        pending = self.store.list_approvals(pending_only=True)
        self.assertEqual(pending[0]["task_id"], "task-approval")
        self.store.decide_approval("task-approval", "approved",
                                   decided_by="director", rationale="Scope reviewed")
        self.assertEqual(self.store.claim_next("worker-core").spec.task_id, "task-approval")

    def test_rejected_task_remains_unclaimable(self):
        self.store.submit_tasks((TaskSpec("task-reject", "Rejected", "Do not run"),))
        self.store.decide_approval("task-reject", "rejected",
                                   decided_by="director", rationale="Out of scope")
        self.assertIsNone(self.store.claim_next("worker-core"))


    def test_inter_agent_messages_are_persisted_and_scoped_to_tasks(self):
        self.store.submit_tasks((TaskSpec("task-msg", "Message", "Message exchange"),))
        message = WorkerMessage(
            "message-1", "worker-core", "worker-qa", "task-msg", "handoff",
            {"acceptance": ["tests pass"]},
        )
        self.store.send_message(message)
        messages = self.store.list_messages(task_id="task-msg")
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["recipient_id"], "worker-qa")
        self.assertEqual(messages[0]["payload"]["acceptance"], ["tests pass"])


    def test_stale_worker_requeues_only_tasks_that_never_started(self):
        self.store.submit_tasks((TaskSpec("task-stale", "Assigned", "Not yet started"),))
        self.store.decide_approval("task-stale", "approved",
                                   decided_by="director", rationale="Approved")
        self.store.claim_next("worker-core")
        old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
        self.store._db.execute(
            "UPDATE workers SET heartbeat_at=? WHERE worker_id=?", (old, "worker-core")
        )
        result = self.store.reconcile_stale_workers(stale_after_seconds=5)
        self.assertEqual(result["requeued_unstarted_tasks"], ("task-stale",))
        task = self.store.get_task("task-stale")
        self.assertEqual(task.status, TaskStatus.QUEUED)
        self.assertIsNone(task.assigned_worker_id)
        worker = next(w for w in self.store.list_workers() if w["worker_id"] == "worker-core")
        self.assertEqual(worker["status"], "offline")

    def test_stale_running_task_is_failed_not_replayed(self):
        self.store.submit_tasks((TaskSpec("task-running", "Running", "May have side effects"),))
        self.store.decide_approval("task-running", "approved",
                                   decided_by="director", rationale="Approved")
        self.store.claim_next("worker-core")
        self.store.transition_task("task-running", TaskStatus.RUNNING)
        old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
        self.store._db.execute(
            "UPDATE workers SET heartbeat_at=? WHERE worker_id=?", (old, "worker-core")
        )
        result = self.store.reconcile_stale_workers(stale_after_seconds=5)
        self.assertEqual(result["failed_running_tasks"], ("task-running",))
        task = self.store.get_task("task-running")
        self.assertEqual(task.status, TaskStatus.FAILED)
        self.assertEqual(task.error_code, "worker_lost")

    def test_persistence_survives_reopen(self):
        self.store.submit_tasks((TaskSpec("task-a", "A", "Persist me"),))
        self.store.close()
        self.store = WorkstationStore(Path(self.temp.name) / "workstation.sqlite3")
        self.assertEqual(self.store.get_task("task-a").status, TaskStatus.QUEUED)


if __name__ == "__main__":
    unittest.main()
