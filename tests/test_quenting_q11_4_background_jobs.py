"""Q11.4 durable background job lifecycle tests."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from idiot.quenting.studio_projects import QuentingProjectStore
from idiot.quenting.studio_jobs import QuentingJobNotFoundError, QuentingJobStore
from idiot.studio.server import create_app


class QuentingJobStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.projects = QuentingProjectStore(self.root / "projects")
        self.project = self.projects.create_project({"name": "Jobs"})
        self.store = QuentingJobStore(self.root / "jobs", self.projects)

    def tearDown(self):
        self.temp.cleanup()

    def create(self, **extra):
        payload = {"title": "Simulation run", "job_type": "simulation", "input": {"shots": 100}}
        payload.update(extra)
        return self.store.create_job(self.project["project_id"], payload)

    def test_queued_claim_progress_finish_and_persistence(self):
        job = self.create()
        self.assertEqual(job["status"], "queued")
        claimed = self.store.claim_job(job["job_id"], "worker-a")
        self.assertEqual(claimed["status"], "running")
        self.assertEqual(claimed["attempt"], 1)
        updated = self.store.update_progress(job["job_id"], {"progress": 45, "message": "Running", "worker_id": "worker-a"})
        self.assertEqual(updated["progress"], 45)
        finished = self.store.finish_job(job["job_id"], {"status": "succeeded", "message": "Complete", "worker_id": "worker-a"})
        self.assertEqual(finished["status"], "succeeded")
        reopened = QuentingJobStore(self.root / "jobs", self.projects)
        self.assertEqual(reopened.get_job(job["job_id"])["status"], "succeeded")

    def test_restart_marks_running_job_interrupted_without_replay(self):
        job = self.create()
        self.store.claim_job(job["job_id"], "worker-a")
        reopened = QuentingJobStore(self.root / "jobs", self.projects)
        recovered = reopened.get_job(job["job_id"])
        self.assertEqual(recovered["status"], "interrupted")
        self.assertTrue(recovered["recovery_required"])
        self.assertEqual(recovered["attempt"], 1)
        with self.assertRaises(ValueError):
            reopened.claim_job(job["job_id"], "worker-b")
        resolved = reopened.resolve_interrupted(job["job_id"], {
            "decision": "requeue", "message": "Confirmed no side effects"
        })
        self.assertEqual(resolved["status"], "queued")

    def test_external_job_cannot_be_requeued_after_interruption(self):
        job = self.create(requires_external_operation=True, job_type="adapter_operation")
        self.store.claim_job(job["job_id"], "worker-a")
        reopened = QuentingJobStore(self.root / "jobs", self.projects)
        with self.assertRaises(ValueError):
            reopened.resolve_interrupted(job["job_id"], {
                "decision": "requeue", "message": "Unknown external outcome"
            })

    def test_cancellation_is_cooperative_and_idempotency_is_project_scoped(self):
        first = self.create(idempotency_key="request-1")
        duplicate = self.create(idempotency_key="request-1")
        self.assertEqual(first["job_id"], duplicate["job_id"])
        cancelled = self.store.request_cancel(first["job_id"])
        self.assertEqual(cancelled["status"], "cancelled")
        running = self.create(idempotency_key="request-2")
        self.store.claim_job(running["job_id"], "worker-a")
        requested = self.store.request_cancel(running["job_id"])
        self.assertEqual(requested["status"], "cancel_requested")
        acknowledged = self.store.acknowledge_cancel(running["job_id"], "worker-a")
        self.assertEqual(acknowledged["status"], "cancelled")

    def test_validation_archived_project_and_missing_job(self):
        with self.assertRaises(ValueError):
            self.create(input={"bad": float("nan")})
        with self.assertRaises(QuentingJobNotFoundError):
            self.store.get_job("missing")
        self.projects.archive_project(self.project["project_id"])
        with self.assertRaises(ValueError):
            self.create(title="Archived")


class QuentingJobApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temp.name) / "studio"))
        self.project = self.client.post("/api/quenting/projects", json={"name": "API jobs"}).json()

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_job_api_queue_list_detail_cancel_and_recovery(self):
        project_id = self.project["project_id"]
        created = self.client.post("/api/quenting/projects/{}/jobs".format(project_id), json={
            "title": "Diagnostic", "job_type": "diagnostic", "input": {"target": "local"}
        })
        self.assertEqual(created.status_code, 200, created.text)
        job_id = created.json()["job_id"]
        self.assertEqual(self.client.get("/api/quenting/jobs/{}".format(job_id)).json()["status"], "queued")
        self.assertEqual(self.client.get("/api/quenting/projects/{}/jobs".format(project_id)).json()["jobs"][0]["job_id"], job_id)
        self.assertEqual(self.client.post("/api/quenting/jobs/{}/cancel".format(job_id)).json()["status"], "cancelled")
        self.assertEqual(self.client.get("/quenting/jobs").status_code, 200)

    def test_api_requires_explicit_worker_claim_and_valid_progress(self):
        project_id = self.project["project_id"]
        job = self.client.post("/api/quenting/projects/{}/jobs".format(project_id), json={
            "title": "Queued", "input": {}
        }).json()
        job_id = job["job_id"]
        claimed = self.client.post("/api/quenting/jobs/{}/claim".format(job_id), json={"worker_id": "worker-1"})
        self.assertEqual(claimed.status_code, 200, claimed.text)
        bad = self.client.patch("/api/quenting/jobs/{}/progress".format(job_id), json={"progress": 120})
        self.assertEqual(bad.status_code, 400)
        good = self.client.patch("/api/quenting/jobs/{}/progress".format(job_id), json={
            "progress": 20, "message": "Working", "worker_id": "worker-1"
        })
        self.assertEqual(good.status_code, 200, good.text)


if __name__ == "__main__":
    unittest.main()
