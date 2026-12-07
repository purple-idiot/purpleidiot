"""Q11.3 tests for project-scoped results and evidence management."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from idiot.quenting.studio_projects import QuentingProjectStore
from idiot.quenting.studio_results import QuentingResultNotFoundError, QuentingResultStore
from idiot.studio.server import create_app


class QuentingResultStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.projects = QuentingProjectStore(self.root / "projects")
        self.project = self.projects.create_project({"name": "Evidence project"})
        self.store = QuentingResultStore(self.root / "results", self.projects)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_create_list_get_and_export_are_persistent_and_digest_checked(self):
        artifact = self.store.create_artifact(self.project["project_id"], {
            "title": "Bell-state simulation",
            "artifact_type": "simulation_result",
            "classification": "simulated",
            "summary": "Seeded local run",
            "data": {"counts": {"00": 5, "11": 5}, "shots": 10},
            "provenance": {"backend": "statevector", "seed": 7},
        })
        self.assertEqual(len(artifact["content_digest"]), 64)
        self.assertEqual(self.store.list_artifacts(self.project["project_id"])["artifacts"][0]["title"],
                         "Bell-state simulation")
        self.assertEqual(self.store.get_artifact(artifact["artifact_id"])["data"]["counts"]["00"], 5)

        reopened = QuentingResultStore(self.root / "results", self.projects)
        exported = reopened.export_project(self.project["project_id"])
        self.assertEqual(exported["artifact_count"], 1)
        self.assertEqual(exported["artifacts"][0]["content_digest"], artifact["content_digest"])
        self.assertEqual(len(exported["content_digest"]), 64)

    def test_requires_explicit_classification_and_finite_json(self):
        base = {"title": "Result", "data": {"value": 1}}
        with self.assertRaises(ValueError):
            self.store.create_artifact(self.project["project_id"], base)
        with self.assertRaises(ValueError):
            self.store.create_artifact(self.project["project_id"], {
                **base, "classification": "hardware_observation", "data": {"value": float("nan")}
            })
        with self.assertRaises(ValueError):
            self.store.create_artifact(self.project["project_id"], {
                **base, "classification": "simulated", "unexpected": True
            })

    def test_archived_projects_cannot_receive_artifacts_and_missing_ids_fail(self):
        project_id = self.project["project_id"]
        self.projects.archive_project(project_id)
        with self.assertRaises(ValueError):
            self.store.create_artifact(project_id, {
                "title": "Blocked", "classification": "simulated", "data": {}
            })
        with self.assertRaises(QuentingResultNotFoundError):
            self.store.get_artifact("not-real")


class QuentingResultApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temporary_directory.name) / "studio"))

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_results_api_create_list_detail_and_export(self):
        project = self.client.post("/api/quenting/projects", json={"name": "API evidence"}).json()
        project_id = project["project_id"]
        created = self.client.post("/api/quenting/projects/{}/results".format(project_id), json={
            "title": "T1 fit",
            "artifact_type": "diagnostic",
            "classification": "user_measurement",
            "data": {"t1_us": 42.5},
            "provenance": {"dataset": "operator-upload"},
        })
        self.assertEqual(created.status_code, 200, created.text)
        artifact_id = created.json()["artifact_id"]
        self.assertEqual(self.client.get("/api/quenting/projects/{}/results".format(project_id)).json()
                         ["artifacts"][0]["title"], "T1 fit")
        self.assertEqual(self.client.get("/api/quenting/results/{}".format(artifact_id)).status_code, 200)
        exported = self.client.get("/api/quenting/projects/{}/results/export".format(project_id))
        self.assertEqual(exported.status_code, 200)
        self.assertEqual(exported.json()["artifact_count"], 1)

    def test_result_api_rejects_missing_classification_and_unknown_project(self):
        project = self.client.post("/api/quenting/projects", json={"name": "API evidence"}).json()
        response = self.client.post("/api/quenting/projects/{}/results".format(project["project_id"]),
                                    json={"title": "Unclassified", "data": {}})
        self.assertEqual(response.status_code, 400)
        missing = self.client.get("/api/quenting/projects/not-real/results")
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
