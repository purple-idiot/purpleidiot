import tempfile
import unittest
from pathlib import Path

from idiot.agent_workstation import TaskSpec, TaskStatus, WorkerSpec, WorkerStatus, WorkstationStore


class WorkstationSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = WorkstationStore(Path(self.temp.name) / "workstation.sqlite3")
        self.store.register_worker(WorkerSpec(
            "worker-core", "core_developer", "Core Developer",
            status=WorkerStatus.IDLE,
            capabilities=("read_repository", "write_worktree", "run_tests"),
        ))

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_claims_highest_priority_compatible_task(self):
        self.store.submit_tasks((
            TaskSpec("task-low", "Low", "Lower priority", priority=50),
            TaskSpec("task-high", "High", "Higher priority", priority=1),
        ))
        task = self.store.claim_next("worker-core")
        self.assertEqual(task.spec.task_id, "task-high")
        self.assertEqual(task.status, TaskStatus.ASSIGNED)
        self.assertIsNone(self.store.claim_next("worker-core"))

    def test_dependencies_gate_downstream_work(self):
        self.store.submit_tasks((
            TaskSpec("task-a", "A", "First stage"),
            TaskSpec("task-b", "B", "Second stage", depends_on=("task-a",)),
        ))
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

    def test_persistence_survives_reopen(self):
        self.store.submit_tasks((TaskSpec("task-a", "A", "Persist me"),))
        self.store.close()
        self.store = WorkstationStore(Path(self.temp.name) / "workstation.sqlite3")
        self.assertEqual(self.store.get_task("task-a").status, TaskStatus.QUEUED)


if __name__ == "__main__":
    unittest.main()
