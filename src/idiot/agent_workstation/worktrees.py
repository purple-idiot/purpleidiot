"""Git worktree isolation for specialist worker assignments.

Only Git worktree lifecycle commands are exposed. This is not a general shell
runner and never accepts caller-supplied refs or arbitrary filesystem paths.
"""
import subprocess
from pathlib import Path

from .contracts import _id


class WorktreeError(RuntimeError):
    """Raised when an isolated worker worktree cannot be managed safely."""


class GitWorktreeManager:
    def __init__(self, repository, workspace_root, *, git_executable="git", timeout_seconds=30):
        self.repository = Path(repository).expanduser().resolve()
        self.workspace_root = Path(workspace_root).expanduser().resolve()
        if not self.repository.is_dir():
            raise ValueError("repository must be an existing directory")
        if self.workspace_root == self.repository or self.workspace_root in self.repository.parents or self.repository in self.workspace_root.parents:
            raise ValueError("workspace_root and repository must be separate directory trees")
        if not isinstance(git_executable, str) or not git_executable.strip():
            raise ValueError("git_executable must be a non-empty executable name")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 300:
            raise ValueError("timeout_seconds must be between 1 and 300")
        self.git_executable = git_executable
        self.timeout_seconds = timeout_seconds
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        actual_root = self._run("rev-parse", "--show-toplevel").strip()
        if Path(actual_root).resolve() != self.repository:
            raise ValueError("repository must point to the Git worktree root")

    def _run(self, *arguments):
        try:
            result = subprocess.run(
                [self.git_executable, *arguments],
                cwd=str(self.repository), shell=False, check=False,
                capture_output=True, text=True, timeout=self.timeout_seconds,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise WorktreeError("Git worktree operation could not be completed") from exc
        if result.returncode:
            message = (result.stderr or result.stdout or "Git command failed").strip()
            raise WorktreeError(message[:1000])
        return result.stdout

    def _target(self, worker_id, task_id):
        worker_id = _id(worker_id, "worker_id")
        task_id = _id(task_id, "task_id")
        target = self.workspace_root / worker_id / task_id
        resolved = target.resolve()
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError as exc:
            raise ValueError("worktree path escapes workspace_root") from exc
        return worker_id, task_id, resolved

    def create(self, worker_id, task_id):
        worker_id, task_id, target = self._target(worker_id, task_id)
        branch = "agent/{}/{}".format(worker_id, task_id)
        # Both identifiers have a restrictive character set; Git validates the
        # complete ref as an additional defense-in-depth check.
        self._run("check-ref-format", "--branch", branch)
        exists = subprocess.run(
            [self.git_executable, "show-ref", "--verify", "--quiet", "refs/heads/" + branch],
            cwd=str(self.repository), shell=False, check=False,
            capture_output=True, timeout=self.timeout_seconds,
        )
        if exists.returncode == 0:
            raise WorktreeError("worker branch already exists: {}".format(branch))
        if exists.returncode not in (1,):
            raise WorktreeError("could not inspect worker branch")
        if target.exists():
            raise WorktreeError("worker worktree path already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        self._run("worktree", "add", "-b", branch, str(target), "HEAD")
        return {
            "worker_id": worker_id, "task_id": task_id,
            "branch": branch, "path": str(target),
        }

    def remove(self, worker_id, task_id):
        worker_id, task_id, target = self._target(worker_id, task_id)
        if not target.exists():
            raise WorktreeError("worker worktree does not exist")
        self._run("worktree", "remove", str(target))
        return {"worker_id": worker_id, "task_id": task_id, "removed": True}

    def list(self):
        output = self._run("worktree", "list", "--porcelain")
        records, current = [], {}
        for line in output.splitlines():
            if not line:
                if current:
                    records.append(current)
                    current = {}
                continue
            key, _, value = line.partition(" ")
            if key == "worktree":
                current["path"] = value
            elif key == "HEAD":
                current["head"] = value
            elif key == "branch":
                current["branch"] = value.removeprefix("refs/heads/")
            elif key == "detached":
                current["detached"] = True
        if current:
            records.append(current)
        return tuple(records)


__all__ = ["GitWorktreeManager", "WorktreeError"]
