import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from idiot.agent_workstation import (
    TaskSpec, TaskStatus, WorkerRuntime, WorkerSpec, WorkerStatus, WorkstationStore,
)
from idiot.agent_workstation.worktrees import GitWorktreeManager


class FakeBackend:
    def execute(self, task, workspace_path, worker_id):
        self.seen = (task.task_id, workspace_path, worker_id)
        return "Implementation and checks completed."


class WorkerRuntimeTests(unittest.TestCase):
    def test_runtime_claims_approved_task_creates_worktree_and_completes(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"],
                           cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Worker Runtime Test"],
                           cwd=repo, check=True)
            (repo / "README.md").write_text("baseline\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-m", "baseline"], cwd=repo,
                           check=True, capture_output=True)

            store = WorkstationStore(root / "data" / "workstation.sqlite3")
            try:
                worker = WorkerSpec(
                    "core", "core_developer", "Core Developer",
                    status=WorkerStatus.OFFLINE,
                    capabilities=("read_repository", "write_worktree", "run_tests"),
                )
                manager = GitWorktreeManager(repo, root / "workspaces")
                backend = FakeBackend()
                runtime = WorkerRuntime(worker, store, manager, backend)
                store.submit_tasks((TaskSpec(
                    "task-runtime", "Runtime test", "Complete a test assignment.",
                    required_capabilities=("write_worktree",), requires_approval=True,
                ),))
                store.decide_approval("task-runtime", "approved",
                                      decided_by="director", rationale="Test assignment approved")
                result = runtime.run_once()
                self.assertEqual(result.status, TaskStatus.SUCCEEDED)
                self.assertEqual(backend.seen[0], "task-runtime")
                workspace = store.get_workspace("task-runtime")
                self.assertTrue(Path(workspace["path"]).is_dir())
                self.assertEqual(workspace["branch"], "agent/core/task-runtime")
                self.assertEqual(store.list_workers()[0]["status"], "idle")
                self.assertEqual(store.list_workers()[0]["process_id"], os.getpid())
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
