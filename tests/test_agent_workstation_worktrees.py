import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from idiot.agent_workstation.worktrees import GitWorktreeManager, WorktreeError


class GitWorktreeManagerTests(unittest.TestCase):
    def test_workspace_cannot_overlap_repository(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / "repo"
            repo.mkdir()
            with patch.object(GitWorktreeManager, "_run", return_value=str(repo)):
                with self.assertRaises(ValueError):
                    GitWorktreeManager(repo, repo / ".workspaces")

    def test_branch_names_are_derived_from_validated_ids(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / "repo"
            workspace = Path(root) / "workspaces"
            repo.mkdir()
            with patch.object(GitWorktreeManager, "_run", return_value=str(repo)):
                manager = GitWorktreeManager(repo, workspace)
            self.assertEqual(
                manager._target("frontend", "task-12")[2],
                (workspace / "frontend" / "task-12").resolve(),
            )
            with self.assertRaises(ValueError):
                manager._target("../outside", "task-12")

    def test_git_commands_are_not_shell_interpreted(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / "repo"
            repo.mkdir()
            with patch.object(GitWorktreeManager, "_run", return_value=str(repo)):
                manager = GitWorktreeManager(repo, Path(root) / "workspaces")
            with patch.object(manager, "_run", return_value="") as git_run:
                with patch("idiot.agent_workstation.worktrees.subprocess.run") as run:
                    run.return_value.returncode = 1
                    manager.create("worker", "task")
                    self.assertTrue(run.call_args.kwargs["shell"] is False)
                    self.assertIn("show-ref", run.call_args.args[0])
                    git_run.assert_any_call("worktree", "add", "-b",
                                            "agent/worker/task",
                                            str((Path(root) / "workspaces" / "worker" / "task").resolve()),
                                            "HEAD")

    def test_git_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / "repo"
            repo.mkdir()
            with patch.object(GitWorktreeManager, "_run", return_value=str(repo)):
                manager = GitWorktreeManager(repo, Path(root) / "workspaces")
            with patch("idiot.agent_workstation.worktrees.subprocess.run") as run:
                run.return_value.returncode = 128
                with self.assertRaises(WorktreeError):
                    manager.create("worker", "task")


if __name__ == "__main__":
    unittest.main()
