"""HTTP integration tests for the local Studio API."""

import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
    from idiot.studio.server import create_app
except ImportError:  # pragma: no cover - exercised by the optional Studio CI install
    TestClient = None
    create_app = None


@unittest.skipIf(TestClient is None, "Studio test dependencies are not installed")
class StudioServerTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        app = create_app(Path(self.temporary_directory.name) / "workspace")
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_health_and_dashboard_are_served(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Character Studio", page.text)
        self.assertIn("DETACH CANVAS", page.text)
        canvas = self.client.get("/canvas")
        self.assertEqual(canvas.status_code, 200)
        self.assertIn("LIVE CHARACTER CANVAS", canvas.text)
        canvas_script = self.client.get("/static/canvas.js")
        self.assertEqual(canvas_script.status_code, 200)
        self.assertIn("canvas-request-state", canvas_script.text)

    def test_quenting_studio_dashboard_and_workspace_directory(self):
        page = self.client.get("/quenting/studio")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Quenting", page.text)
        self.assertIn("PROJECT LIFECYCLE", page.text)
        script = self.client.get("/static/quenting-studio.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("/api/quenting/projects", script.text)
        workspaces = self.client.get("/api/quenting/studio/workspaces")
        self.assertEqual(workspaces.status_code, 200)
        records = {item["id"]: item for item in workspaces.json()["workspaces"]}
        self.assertEqual(len(records), 10)
        self.assertEqual(records["design_intake"]["status"], "interactive")
        self.assertEqual(records["design_intake"]["href"], "/quenting/design-intake")
        self.assertEqual(records["circuit"]["status"], "interactive")
        self.assertEqual(records["algorithm"]["status"], "python_api")
        self.assertEqual(records["lab"]["execution"], "adapter_contract")
        self.assertEqual(records["results"]["status"], "interactive")
        self.assertEqual(records["results"]["href"], "/quenting/results")
        results_page = self.client.get("/quenting/results")
        self.assertEqual(results_page.status_code, 200)
        self.assertIn("Results &", results_page.text)
        results_script = self.client.get("/static/quenting-results.js")
        self.assertEqual(results_script.status_code, 200)
        self.assertIn("/api/quenting/projects/", results_script.text)

    def test_quenting_workbench_and_simulation_api(self):
        page = self.client.get("/quenting")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Quenting", page.text)
        self.assertIn('value="" selected disabled', page.text)
        self.assertIn('id="project-context"', page.text)
        script = self.client.get("/static/quenting.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("/api/quenting/simulate", script.text)
        platforms = self.client.get("/api/quenting/platforms")
        self.assertEqual(platforms.status_code, 200)
        self.assertIn("photonic", platforms.json()["platforms"])

        payload = {
            "platform": "superconducting", "qubits": 2, "shots": 128,
            "seed": 7, "backend": "statevector",
            "gates": [{"gate": "h", "targets": [0]}, {"gate": "cx", "targets": [0, 1]}],
        }
        result = self.client.post("/api/quenting/simulate", json=payload)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertLessEqual(set(result.json()["counts"]), {"00", "11"})
        self.assertIn("q0:", result.json()["diagram"])

        payload["backend"] = "density_matrix"
        density = self.client.post("/api/quenting/simulate", json=payload)
        self.assertEqual(density.status_code, 200, density.text)
        self.assertIn("purity", density.json()["state_summary"])

        payload["gates"] = [{"gate": "unknown", "targets": [0]}]
        invalid = self.client.post("/api/quenting/simulate", json=payload)
        self.assertEqual(invalid.status_code, 400)

        missing_platform = self.client.post("/api/quenting/simulate", json={
            "qubits": 1, "shots": 16, "backend": "statevector", "gates": [],
        })
        self.assertEqual(missing_platform.status_code, 400)

    def test_quenting_layout_validation_and_svg_export(self):
        payload = {
            "platform": "superconducting",
            "width_um": 200, "height_um": 120, "min_spacing_um": 10,
            "qubits": [
                {"id": "q0", "x_um": 30, "y_um": 60, "diameter_um": 20},
                {"id": "q1", "x_um": 100, "y_um": 60, "diameter_um": 20},
            ],
            "couplers": [{"id": "c01", "source": "q0", "target": "q1"}],
        }
        response = self.client.post("/api/quenting/layout", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["layout_report"]["passed"])
        self.assertTrue(response.json()["design_report"]["passed"])
        self.assertIn("<svg", response.json()["svg"])

        missing_platform = dict(payload)
        missing_platform.pop("platform")
        rejected = self.client.post("/api/quenting/layout", json=missing_platform)
        self.assertEqual(rejected.status_code, 400)

    def test_developer_console_assets_are_served(self):
        page = self.client.get("/")
        self.assertIn('id="developer-console"', page.text)
        self.assertIn('id="developer-console-toggle"', page.text)

        script = self.client.get("/static/studio.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("addConsoleError", script.text)
        self.assertIn("Unhandled promise", script.text)

        styles = self.client.get("/static/studio.css")
        self.assertEqual(styles.status_code, 200)
        self.assertIn(".developer-console", styles.text)

    def test_character_proposal_review_and_restore_http_workflow(self):
        project = self.client.get("/api/project")
        self.assertEqual(project.status_code, 200)
        self.assertEqual(project.json()["title"], "My Creative Project")

        created = self.client.post("/api/characters", json={
            "name": "Mira",
            "description": "A cartographer",
            "appearance": "Indigo coat",
            "role": "Explorer",
        })
        self.assertEqual(created.status_code, 200, created.text)
        character = created.json()
        character_id = character["character_id"]
        self.assertEqual(character["revision"], 1)

        proposal_response = self.client.post(
            "/api/characters/{}/proposals".format(character_id),
            json={"appearance": "Indigo coat with silver stitching"},
        )
        self.assertEqual(proposal_response.status_code, 200, proposal_response.text)
        proposal_id = proposal_response.json()["proposal_id"]

        preview = self.client.get("/api/proposals/{}/preview".format(proposal_id))
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(
            preview.json()["profile"]["appearance"],
            "Indigo coat with silver stitching",
        )

        unchanged = self.client.post(
            "/api/characters/{}/open".format(character_id)
        )
        self.assertEqual(unchanged.json()["revision"], 1)
        self.assertEqual(unchanged.json()["profile"]["appearance"], "Indigo coat")

        accepted = self.client.post(
            "/api/proposals/{}/accept".format(proposal_id)
        )
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(accepted.json()["revision"], 2)

        restored = self.client.post(
            "/api/characters/{}/restore".format(character_id),
            json={"version": 1},
        )
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json()["revision"], 3)
        self.assertEqual(restored.json()["profile"]["appearance"], "Indigo coat")

        # A new app instance proves the persisted state is not only in memory.
        reopened = TestClient(create_app(Path(self.temporary_directory.name) / "workspace"))
        try:
            loaded = reopened.post(
                "/api/characters/{}/open".format(character_id)
            )
            self.assertEqual(loaded.status_code, 200, loaded.text)
            self.assertEqual(loaded.json()["revision"], 3)
            self.assertEqual(loaded.json()["versions"], [1, 2, 3])
        finally:
            reopened.close()

    def test_invalid_requests_return_controlled_client_errors(self):
        missing_name = self.client.post("/api/characters", json={"description": "No name"})
        self.assertEqual(missing_name.status_code, 400)
        self.assertEqual(missing_name.json()["detail"]["error"], "ValueError")

        missing_character = self.client.post("/api/characters/not-real/open")
        self.assertEqual(missing_character.status_code, 404)
        self.assertEqual(missing_character.json()["detail"]["error"], "CharacterNotFoundError")
        self.assertEqual(
            missing_character.json()["detail"]["message"],
            "character was not found in the active Creative project",
        )

        missing_proposal_fields = self.client.post(
            "/api/characters/not-real/proposals", json={"unknown": "value"}
        )
        self.assertEqual(missing_proposal_fields.status_code, 404)
        self.assertEqual(missing_proposal_fields.json()["detail"]["error"], "CharacterNotFoundError")


if __name__ == "__main__":
    unittest.main()
