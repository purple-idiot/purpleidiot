import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
    from idiot.agent_workstation.server import create_app
except ImportError:
    TestClient = None
    create_app = None


@unittest.skipIf(TestClient is None, "FastAPI test dependencies are not installed")
class WorkstationServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.repository = root / "repo"
        self.repository.mkdir()
        subprocess.run(["git", "init"], cwd=self.repository, check=True,
                       capture_output=True, text=True)
        subprocess.run(["git", "config", "user.email", "test@example.invalid"],
                       cwd=self.repository, check=True)
        subprocess.run(["git", "config", "user.name", "Workstation Tests"],
                       cwd=self.repository, check=True)
        (self.repository / "README.md").write_text("test repository\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=self.repository, check=True)
        subprocess.run(["git", "commit", "-m", "test baseline"], cwd=self.repository,
                       check=True, capture_output=True, text=True)
        self.token = "t" * 48
        app = create_app(root / "data", root / "workspaces", self.token,
                         repository=self.repository)
        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer " + self.token}

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_authentication_and_five_worker_registry(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/api/overview").status_code, 401)
        response = self.client.get("/api/overview", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["workers"]), 5)

    def test_approval_gate_worktree_and_allowlisted_execution(self):
        worker = self.client.post("/api/workers", headers=self.headers, json={
            "worker_id": "architect", "role_id": "architect",
            "display_name": "Architect", "status": "idle",
            "capabilities": ["read_repository", "propose_tasks"],
        })
        self.assertEqual(worker.status_code, 200, worker.text)
        task = self.client.post("/api/tasks", headers=self.headers, json={
            "task_id": "task-api", "title": "Inspect repository",
            "description": "Create an isolated worktree and inspect its Git state.",
            "requires_approval": True,
        })
        self.assertEqual(task.status_code, 200, task.text)
        blocked = self.client.post("/api/workers/architect/claim-next", headers=self.headers)
        self.assertIsNone(blocked.json()["task"])

        approval = self.client.post("/api/tasks/task-api/approve", headers=self.headers,
                                    json={"decided_by": "director", "rationale": "Scope reviewed"})
        self.assertEqual(approval.status_code, 200, approval.text)
        claimed = self.client.post("/api/workers/architect/claim-next", headers=self.headers)
        self.assertEqual(claimed.json()["task"]["task_id"], "task-api")
        started = self.client.post("/api/tasks/task-api/start", headers=self.headers)
        self.assertEqual(started.json()["status"], "running")

        worktree = self.client.post("/api/tasks/task-api/worktree", headers=self.headers)
        self.assertEqual(worktree.status_code, 200, worktree.text)
        self.assertTrue(Path(worktree.json()["path"]).is_dir())
        self.assertEqual(worktree.json()["branch"], "agent/architect/task-api")

        execution = self.client.post("/api/tasks/task-api/execute", headers=self.headers,
                                     json={"profile_id": "git_status"})
        self.assertEqual(execution.status_code, 200, execution.text)
        self.assertEqual(execution.json()["exit_code"], 0)
        self.assertIn("agent/architect/task-api", execution.json()["output"])
        audit = self.client.get("/api/audit", headers=self.headers)
        self.assertEqual(audit.status_code, 200, audit.text)
        self.assertGreaterEqual(len(audit.json()["events"]), 6)

    def test_cross_origin_api_request_is_rejected(self):
        response = self.client.get("/api/overview", headers={
            **self.headers, "Origin": "https://attacker.invalid",
        })
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
