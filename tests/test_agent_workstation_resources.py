import tempfile
import unittest

from idiot.agent_workstation.resources import ResourceMonitor


class ResourceMonitorTests(unittest.TestCase):
    def test_snapshot_reports_disk_and_provider_scope(self):
        with tempfile.TemporaryDirectory() as root:
            monitor = ResourceMonitor(root, history_limit=2)
            snapshot = monitor.snapshot(active_processes=({
                "pid": 123, "worker_id": "core", "task_id": "task-1",
            },))
            self.assertIn(snapshot["provider"], ("psutil", "stdlib"))
            self.assertGreater(snapshot["disk_total_bytes"], 0)
            self.assertEqual(len(snapshot["processes"]), 1)

    def test_history_is_bounded(self):
        with tempfile.TemporaryDirectory() as root:
            monitor = ResourceMonitor(root, history_limit=2)
            for _ in range(3):
                monitor.snapshot()
            self.assertEqual(len(monitor.history()), 2)

    def test_history_limit_is_validated(self):
        with tempfile.TemporaryDirectory() as root:
            monitor = ResourceMonitor(root, history_limit=2)
            with self.assertRaises(ValueError):
                monitor.history(limit=3)


if __name__ == "__main__":
    unittest.main()
