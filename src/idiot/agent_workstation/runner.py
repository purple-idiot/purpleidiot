"""Allowlisted local command execution with bounded output and process lifetime.

This supervisor is a policy boundary, not a sandbox. Run it under a dedicated
least-privilege OS account or an OS/container sandbox for untrusted code.
"""
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path


class CommandPolicyError(PermissionError):
    """Raised when a requested command or working directory is not authorized."""


class CommandExecutionError(RuntimeError):
    """Raised when a local command cannot be started or supervised."""


class LocalCommandRunner:
    """Run only named, fixed command profiles inside a worker worktree."""

    def __init__(self, workspace_root, *, output_limit_bytes=256 * 1024):
        self.workspace_root = Path(workspace_root).expanduser().resolve()
        if not self.workspace_root.is_dir():
            raise ValueError("workspace_root must be an existing directory")
        if isinstance(output_limit_bytes, bool) or not isinstance(output_limit_bytes, int) or not 1024 <= output_limit_bytes <= 4 * 1024 * 1024:
            raise ValueError("output_limit_bytes must be between 1 KiB and 4 MiB")
        self.output_limit_bytes = output_limit_bytes
        git = shutil.which("git")
        node = shutil.which("node")
        self._profiles = {
            "python_tests": (sys.executable, "-m", "unittest", "discover", "-s", "tests"),
            "python_compile": (sys.executable, "-m", "compileall", "-q", "src"),
        }
        if git:
            self._profiles["git_status"] = (git, "status", "--short", "--branch")
        if node:
            self._profiles["frontend_app_check"] = (
                node, "--check", "src/idiot/agent_workstation/static/app.js"
            )
            self._profiles["frontend_telemetry_check"] = (
                node, "--check", "src/idiot/agent_workstation/static/telemetry.js"
            )
        self._active = {}
        self._lock = threading.RLock()

    def available_profiles(self):
        return tuple(sorted(self._profiles))

    def _validate_cwd(self, cwd):
        if not isinstance(cwd, (str, os.PathLike)):
            raise TypeError("cwd must be a filesystem path")
        target = Path(cwd).expanduser().resolve()
        try:
            target.relative_to(self.workspace_root)
        except ValueError as exc:
            raise CommandPolicyError("working directory is outside the configured workspace root") from exc
        if not target.is_dir():
            raise CommandPolicyError("working directory does not exist")
        return target

    def _environment(self):
        allowed = ("PATH", "SYSTEMROOT", "WINDIR", "HOME", "USERPROFILE",
                   "TMP", "TEMP", "LANG", "LC_ALL", "VIRTUAL_ENV")
        return {key: os.environ[key] for key in allowed if key in os.environ}

    def _terminate(self, process):
        try:
            if os.name == "nt":
                taskkill = shutil.which("taskkill")
                if taskkill:
                    subprocess.run(
                        [taskkill, "/PID", str(process.pid), "/T", "/F"],
                        shell=False, check=False, capture_output=True, timeout=10,
                    )
                else:
                    process.kill()
            else:
                os.killpg(process.pid, signal.SIGKILL)
        except (OSError, ProcessLookupError, subprocess.TimeoutExpired):
            pass

    def run(self, profile_id, *, worker_id, task_id, cwd, timeout_seconds=900):
        if not isinstance(profile_id, str) or profile_id not in self._profiles:
            raise CommandPolicyError("command profile is not allowlisted")
        for name, value in (("worker_id", worker_id), ("task_id", task_id)):
            if not isinstance(value, str) or not value or len(value) > 80:
                raise ValueError("{} must be a non-empty identifier".format(name))
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 3600:
            raise ValueError("timeout_seconds must be between 1 and 3600")
        workdir = self._validate_cwd(cwd)
        argv = self._profiles[profile_id]
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                list(argv), cwd=str(workdir), env=self._environment(),
                shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, close_fds=True,
                start_new_session=(os.name != "nt"), creationflags=creationflags,
            )
        except OSError as exc:
            raise CommandExecutionError("allowlisted command could not be started") from exc

        captured = bytearray()
        truncated = threading.Event()

        def drain_output():
            while True:
                chunk = process.stdout.read(4096)
                if not chunk:
                    break
                remaining = self.output_limit_bytes - len(captured)
                if remaining > 0:
                    captured.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    truncated.set()

        reader = threading.Thread(target=drain_output, name="agent-command-output", daemon=True)
        with self._lock:
            self._active[process.pid] = {
                "worker_id": worker_id, "task_id": task_id, "profile_id": profile_id,
                "started_at": started,
            }
        reader.start()
        timed_out = False
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            self._terminate(process)
            process.wait()
        finally:
            reader.join(timeout=5)
            if reader.is_alive():
                # A child may have inherited the pipe after the parent exited.
                # Kill the process group/tree before closing the output stream.
                self._terminate(process)
                reader.join(timeout=2)
            try:
                process.stdout.close()
            except OSError:
                pass
            with self._lock:
                self._active.pop(process.pid, None)

        return {
            "worker_id": worker_id,
            "task_id": task_id,
            "profile_id": profile_id,
            "pid": process.pid,
            "exit_code": process.returncode,
            "timed_out": timed_out,
            "output_truncated": truncated.is_set(),
            "output": bytes(captured).decode("utf-8", errors="replace"),
            "duration_seconds": round(time.monotonic() - started, 3),
        }

    def active_processes(self):
        with self._lock:
            return tuple(dict(item, pid=pid) for pid, item in self._active.items())


__all__ = ["CommandExecutionError", "CommandPolicyError", "LocalCommandRunner"]
