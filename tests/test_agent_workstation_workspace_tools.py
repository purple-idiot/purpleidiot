import tempfile
import unittest
from pathlib import Path

from idiot.agent_workstation.workspace_tools import WorkspaceFileAccess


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

    def test_file_size_is_bounded(self):
        access = WorkspaceFileAccess(self.root, max_file_bytes=4)
        with self.assertRaises(ValueError):
            access.write_file("too-large.txt", "12345")


if __name__ == "__main__":
    unittest.main()
