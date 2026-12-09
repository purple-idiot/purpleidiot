"""Least-privilege file and check tools scoped to one Git worktree."""
import os
import uuid
from pathlib import Path

from idiot.ai import Tool

from .contracts import WorkerMessage


class WorkspaceFileAccess:
    def __init__(self, workspace, *, max_file_bytes=1024 * 1024, max_list_entries=200):
        self.root = Path(workspace).expanduser().resolve()
        if not self.root.is_dir():
            raise ValueError("workspace must be an existing directory")
        if isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int) or not 1 <= max_file_bytes <= 8 * 1024 * 1024:
            raise ValueError("max_file_bytes must be between 1 byte and 8 MiB")
        if isinstance(max_list_entries, bool) or not isinstance(max_list_entries, int) or not 1 <= max_list_entries <= 1000:
            raise ValueError("max_list_entries must be between 1 and 1000")
        self.max_file_bytes = max_file_bytes
        self.max_list_entries = max_list_entries

    def _resolve(self, relative_path):
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("path must be non-empty relative text")
        candidate = Path(relative_path)
        if candidate.is_absolute() or ".." in candidate.parts or ".git" in candidate.parts:
            raise PermissionError("path is outside the allowed workspace file scope")
        target = (self.root / candidate).resolve()
        try:
            target.relative_to(self.root)
        except ValueError as exc:
            raise PermissionError("path resolves outside the assigned worktree") from exc
        return target

    def read_file(self, path):
        target = self._resolve(path)
        if not target.is_file():
            raise FileNotFoundError("workspace file does not exist")
        if target.stat().st_size > self.max_file_bytes:
            raise ValueError("file exceeds the configured read limit")
        return target.read_text(encoding="utf-8")

    def write_file(self, path, content):
        if not isinstance(content, str):
            raise TypeError("file content must be text")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_file_bytes:
            raise ValueError("file content exceeds the configured write limit")
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Resolve again after directory creation to catch a symlink inserted
        # between validation and the write.
        target = self._resolve(path)
        target.write_bytes(encoded)
        return {"path": str(target.relative_to(self.root)), "bytes_written": len(encoded)}

    def list_files(self, path="."):
        directory = self._resolve(path)
        if not directory.is_dir():
            raise NotADirectoryError("workspace path is not a directory")
        items = []
        with os.scandir(str(directory)) as entries:
            for entry in entries:
                if entry.name == ".git" or entry.is_symlink():
                    continue
                items.append({
                    "name": entry.name,
                    "kind": "directory" if entry.is_dir(follow_symlinks=False) else "file",
                })
                if len(items) >= self.max_list_entries:
                    break
        return sorted(items, key=lambda item: (item["kind"] != "directory", item["name"]))


def build_workspace_tools(workspace, command_runner, *, worker_id, task_id, capabilities=(), store=None):
    """Build explicit tools bound to a single task worktree and command policy."""
    if not callable(getattr(command_runner, "run", None)):
        raise TypeError("command_runner must implement run()")
    access = WorkspaceFileAccess(workspace)
    if isinstance(capabilities, (str, bytes)):
        raise TypeError("capabilities must be an iterable of capability names")
    capabilities = frozenset(capabilities)
    allowed_profiles = set()
    if "run_tests" in capabilities:
        allowed_profiles.add("python_tests")
    if "run_frontend_checks" in capabilities:
        allowed_profiles.update(("frontend_app_check", "frontend_telemetry_check"))
    if "run_ci_checks" in capabilities:
        allowed_profiles.update(("python_compile", "git_status"))

    def run_check(profile_id):
        if profile_id not in allowed_profiles:
            raise PermissionError("worker capability does not permit this check profile")
        return command_runner.run(
            profile_id, worker_id=worker_id, task_id=task_id,
            cwd=access.root, timeout_seconds=900,
        )

    tools = []
    if "read_repository" in capabilities:
        tools.extend((
            Tool("read_file", "Read a UTF-8 file inside the assigned worktree.",
                 access.read_file, ("path",), ("path",)),
            Tool("list_files", "List immediate files and directories inside the assigned worktree.",
                 access.list_files, (), ("path",)),
        ))
    if "write_worktree" in capabilities:
        tools.append(Tool(
            "write_file", "Create or replace a UTF-8 file inside the assigned worktree.",
            access.write_file, ("path", "content"), ("path", "content"),
        ))
    if allowed_profiles:
        tools.append(Tool(
            "run_check", "Run one fixed check profile permitted by this worker's capabilities.",
            run_check, ("profile_id",), ("profile_id",),
        ))
    if "communicate" in capabilities and callable(getattr(store, "send_message", None)):
        def send_message(recipient_id, message_type, payload):
            message = WorkerMessage(
                message_id="message-" + uuid.uuid4().hex,
                sender_id=worker_id, recipient_id=recipient_id,
                task_id=task_id, message_type=message_type, payload=payload,
            )
            store.send_message(message)
            return {"message_id": message.message_id, "recipient_id": recipient_id}

        tools.append(Tool(
            "send_message", "Send a structured, task-scoped message to another registered worker.",
            send_message, ("recipient_id", "message_type", "payload"),
            ("recipient_id", "message_type", "payload"),
        ))
    return tuple(tools)


__all__ = ["WorkspaceFileAccess", "build_workspace_tools"]
