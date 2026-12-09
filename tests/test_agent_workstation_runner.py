import tempfile
import unittest
from pathlib import Path

from idiot.agent_workstation.runner import CommandPolicyError, LocalCommandRunner


class LocalCommandRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runner = LocalCommandRunner(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_only_fixed_command_profiles_are_available(self):
        self.assertIn("python_tests", self.runner.available_profiles())
        self.assertIn("python_compile", self.runner.available_profiles())
        with self.assertRaises(CommandPolicyError):
            self.runner.run("arbitrary_shell", worker_id="worker", task_id="task",
                            cwd=self.root)

    def test_working_directory_must_be_inside_workspace_root(self):
        with tempfile.TemporaryDirectory() as outside:
            with self.assertRaises(CommandPolicyError):
                self.runner.run("python_tests", worker_id="worker", task_id="task",
                                cwd=outside)

    def test_timeout_is_bounded(self):
        with self.assertRaises(ValueError):
            self.runner.run("python_tests", worker_id="worker", task_id="task",
                            cwd=self.root, timeout_seconds=0)

    def test_output_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            LocalCommandRunner(self.root, output_limit_bytes=10)


if __name__ == "__main__":
    unittest.main()
