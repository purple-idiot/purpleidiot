import tempfile
import unittest
from pathlib import Path

from idiot.agent_workstation.workspace_tools import WorkspaceFileAccess, build_workspace_tools


class WorkspaceFileAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "worktree"
        self.root.mkdir()
        self.access = WorkspaceFileAccess(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_read_write_and_list_are_scoped_to_worktree(self):
        self.access.write_file("src/example.py", "value = 42\n")
        self.assertEqual(self.access.read_file("src/example.py"), "value = 42\n")
        entries = self.access.list_files("src")
        self.assertEqual(entries[0]["name"], "example.py")

    def test_parent_traversal_and_git_metadata_are_denied(self):
        for path in ("../outside.txt", ".git/config", "src/../../outside.txt"):
            with self.subTest(path=path):
                with self.assertRaises(PermissionError):
                    self.access.read_file(path)

    def test_symlink_escape_is_denied(self):
        outside = Path(self.temp.name) / "secret.txt"
        outside.write_text("secret", encoding="utf-8")
        (self.root / "escape").symlink_to(outside)
        with self.assertRaises(PermissionError):
            self.access.read_file("escape")


    def test_tools_are_filtered_by_worker_capabilities(self):
        class FakeRunner:
            def run(self, profile_id, **kwargs):
                return {"profile_id": profile_id}
        read_only = build_workspace_tools(
            self.root, FakeRunner(), worker_id="architect", task_id="task-a",
            capabilities=("read_repository",),
        )
        self.assertEqual({tool.name for tool in read_only}, {"read_file", "list_files"})
        developer = build_workspace_tools(
            self.root, FakeRunner(), worker_id="core", task_id="task-b",
            capabilities=("read_repository", "write_worktree", "run_tests"),
        )
        self.assertEqual({tool.name for tool in developer},
                         {"read_file", "list_files", "write_file", "run_check"})


    def test_communicate_capability_adds_structured_message_tool(self):
        class FakeRunner:
            def run(self, profile_id, **kwargs):
                return {"profile_id": profile_id}
        class FakeStore:
            def __init__(self):
                self.messages = []
            def send_message(self, message):
                self.messages.append(message)
        store = FakeStore()
        tools = build_workspace_tools(
            self.root, FakeRunner(), worker_id="core", task_id="task-a",
            capabilities=("communicate",), store=store,
        )
        message_tool = next(tool for tool in tools if tool.name == "send_message")
        result = message_tool.handler(
            recipient_id="qa", message_type="handoff",
            payload={"finding": "test the parser"},
        )
        self.assertEqual(result["recipient_id"], "qa")
        self.assertEqual(store.messages[0].sender_id, "core")
        self.assertEqual(store.messages[0].task_id, "task-a")

    def test_file_size_is_bounded(self):
        access = WorkspaceFileAccess(self.root, max_file_bytes=4)
        with self.assertRaises(ValueError):
            access.write_file("too-large.txt", "12345")


if __name__ == "__main__":
    unittest.main()
