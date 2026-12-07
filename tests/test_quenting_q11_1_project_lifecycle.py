"""Q11.1 tests for the local Quenting Studio project lifecycle."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from idiot.quenting.studio_projects import (
    QuentingProjectNotFoundError,
    QuentingProjectStore,
)
from idiot.studio.server import create_app


class QuentingProjectStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.store = QuentingProjectStore(self.root)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_create_update_and_revision_history_are_persistent(self):
        project = self.store.create_project({
            "name": "Bell experiment",
            "workspace_type": "circuit",
            "description": "A reproducible two-qubit baseline",
        })
        self.assertEqual(project["revision"], 1)
        self.assertIsNone(project["platform"])
        self.assertIsNone(self.store.list_projects()["active_project_id"])

        updated = self.store.update_project(project["project_id"], {
            "name": "Bell experiment v2",
            "platform": "superconducting",
        })
        self.assertEqual(updated["revision"], 2)
        revisions = self.store.get_revisions(project["project_id"])["revisions"]
        self.assertEqual([item["revision"] for item in revisions], [1, 2])
        self.assertEqual(revisions[0]["snapshot"]["platform"], None)
        self.assertEqual(revisions[1]["snapshot"]["platform"], "superconducting")

        reopened = QuentingProjectStore(self.root)
        self.assertEqual(reopened.get_project(project["project_id"])["revision"], 2)
        self.assertEqual(len(reopened.get_revisions(project["project_id"])["revisions"]), 2)

    def test_active_selection_archive_and_restore(self):
        first = self.store.create_project({"name": "First"})
        second = self.store.create_project({"name": "Second"})
        selected = self.store.activate_project(second["project_id"])
        self.assertEqual(selected["active_project_id"], second["project_id"])

        archived = self.store.archive_project(second["project_id"])
        self.assertEqual(archived["status"], "archived")
        self.assertIsNone(self.store.list_projects()["active_project_id"])
        with self.assertRaises(ValueError):
            self.store.activate_project(second["project_id"])

        restored = self.store.restore_project(second["project_id"])
        self.assertEqual(restored["status"], "active")
        self.assertEqual(restored["revision"], 3)
        self.assertIsNone(self.store.list_projects()["active_project_id"])
        self.assertEqual(self.store.get_project(first["project_id"])["status"], "active")

    def test_validation_and_missing_project_fail_closed(self):
        with self.assertRaises(ValueError):
            self.store.create_project({"name": " "})
        with self.assertRaises(ValueError):
            self.store.create_project({"name": "Bad", "workspace_type": "unknown"})
        with self.assertRaises(ValueError):
            self.store.create_project({"name": "Bad", "unexpected": True})
        with self.assertRaises(QuentingProjectNotFoundError):
            self.store.get_project("not-a-project")


class QuentingProjectApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temporary_directory.name) / "studio"))

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_project_lifecycle_api_and_revision_history(self):
        created = self.client.post("/api/quenting/projects", json={
            "name": "Chip characterization",
            "workspace_type": "characterization",
        })
        self.assertEqual(created.status_code, 200, created.text)
        project = created.json()
        project_id = project["project_id"]
        self.assertIsNone(project["platform"])

        activated = self.client.post("/api/quenting/projects/{}/activate".format(project_id))
        self.assertEqual(activated.status_code, 200, activated.text)
        self.assertEqual(
            self.client.get("/api/quenting/projects").json()["active_project_id"],
            project_id,
        )

        updated = self.client.patch(
            "/api/quenting/projects/{}".format(project_id),
            json={"description": "Measured data only", "platform": "user-selected"},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["revision"], 2)

        history = self.client.get("/api/quenting/projects/{}/revisions".format(project_id))
        self.assertEqual(history.status_code, 200)
        self.assertEqual([item["revision"] for item in history.json()["revisions"]], [1, 2])

        archived = self.client.post("/api/quenting/projects/{}/archive".format(project_id))
        self.assertEqual(archived.status_code, 200)
        self.assertEqual(archived.json()["status"], "archived")
        self.assertIsNone(self.client.get("/api/quenting/projects").json()["active_project_id"])

        missing = self.client.get("/api/quenting/projects/not-real")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["detail"]["error"], "QuentingProjectNotFoundError")

    def test_invalid_project_payload_returns_client_error(self):
        response = self.client.post("/api/quenting/projects", json={"name": ""})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
