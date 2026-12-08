"""Integration tests for the shared EDA Workbench project onboarding."""
import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
    from idiot.studio.server import create_app
except ImportError:  # pragma: no cover
    TestClient = None
    create_app = None


def valid_netlist(name="Two-node logical netlist"):
    return {
        "schema_version": "1.0",
        "name": name,
        "components": [
            {
                "reference": "Q0", "kind": "qubit", "properties": {},
                "pins": [{"name": "out", "direction": "output", "signal_type": "signal"}],
            },
            {
                "reference": "Q1", "kind": "qubit", "properties": {},
                "pins": [{"name": "in", "direction": "input", "signal_type": "signal"}],
            },
        ],
        "nets": [{
            "name": "coupling-0", "net_type": "signal",
            "connections": [
                {"component": "Q0", "pin": "out"},
                {"component": "Q1", "pin": "in"},
            ],
        }],
        "ports": [],
    }


@unittest.skipIf(TestClient is None, "Studio test dependencies are not installed")
class EDAStudioOnboardingTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.workspace_root = Path(self.temporary_directory.name) / "studio"
        self.client = TestClient(create_app(self.workspace_root))

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def create_tacto_product(self):
        response = self.client.post("/api/tacto/products", json={
            "name": "Controller Board",
            "product_type": "embedded",
            "family": "industrial",
            "description": "EDA onboarding fixture",
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["product_id"]

    def test_workbench_page_and_dashboard_link_are_served(self):
        page = self.client.get("/eda")
        self.assertEqual(page.status_code, 200)
        self.assertIn("EDA Workbench", page.text)
        self.assertIn("/static/eda.js", page.text)
        script = self.client.get("/static/eda.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("/api/eda/projects/quenting", script.text)
        home = self.client.get("/")
        self.assertIn('href="/eda"', home.text)

    def test_tacto_product_is_snapshotted_and_listed(self):
        product_id = self.create_tacto_product()
        response = self.client.post("/api/eda/projects/tacto", json={
            "product_id": product_id,
            "metadata": {"origin": "studio-test"},
        })
        self.assertEqual(response.status_code, 200, response.text)
        project = response.json()
        self.assertEqual(project["domain"], "tacto.product")
        self.assertEqual(project["source_id"], product_id)
        self.assertEqual(project["manifest"]["design_ref"]["domain"], "tacto.product")
        self.assertEqual(
            project["manifest"]["design_ref"]["content_digest"],
            project["payload_sha256"],
        )
        stored = self.client.get("/api/eda/projects/{}".format(project["project_id"]))
        self.assertEqual(stored.status_code, 200)
        self.assertEqual(stored.json()["manifest"], project["manifest"])
        listing = self.client.get("/api/eda/projects")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["projects"][0]["project_id"], project["project_id"])

        duplicate = self.client.post("/api/eda/projects/tacto", json={"product_id": product_id})
        self.assertEqual(duplicate.status_code, 200, duplicate.text)
        self.assertEqual(duplicate.json()["project_id"], project["project_id"])

        payload = self.client.app.state.eda_workspace.projects.read_payload(project["project_id"])
        import hashlib
        self.assertEqual(hashlib.sha256(payload).hexdigest(), project["payload_sha256"])

    def test_tacto_new_revision_creates_a_distinct_immutable_eda_project(self):
        product_id = self.create_tacto_product()
        first = self.client.post("/api/eda/projects/tacto", json={"product_id": product_id})
        self.assertEqual(first.status_code, 200, first.text)
        added = self.client.post("/api/tacto/products/{}/requirements".format(product_id), json={
            "title": "Supply input",
            "statement": "The board shall accept 24 V DC.",
        })
        self.assertEqual(added.status_code, 200, added.text)
        second = self.client.post("/api/eda/projects/tacto", json={"product_id": product_id})
        self.assertEqual(second.status_code, 200, second.text)
        self.assertNotEqual(first.json()["project_id"], second.json()["project_id"])
        self.assertNotEqual(first.json()["source_revision"], second.json()["source_revision"])
        projects = self.client.get("/api/eda/projects").json()["projects"]
        self.assertEqual(len([item for item in projects if item["source_id"] == product_id]), 2)

    def test_quenting_netlist_import_is_validated_and_deduplicated(self):
        payload = {
            "design_id": "quantum-chip-01",
            "revision": "rev-1",
            "netlist": valid_netlist(),
            "metadata": {"source": "uploaded-netlist"},
        }
        response = self.client.post("/api/eda/projects/quenting", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        project = response.json()
        self.assertEqual(project["domain"], "quenting.quantum")
        self.assertEqual(project["source_id"], "quantum-chip-01")
        self.assertEqual(project["source_revision"], "rev-1")
        self.assertEqual(project["manifest"]["payload_ref"]["kind"], "quenting.logical-netlist.v1")
        self.assertEqual(
            project["manifest"]["design_ref"]["content_digest"],
            project["payload_sha256"],
        )
        duplicate = self.client.post("/api/eda/projects/quenting", json=payload)
        self.assertEqual(duplicate.status_code, 200, duplicate.text)
        self.assertEqual(duplicate.json()["project_id"], project["project_id"])

    def test_quenting_rejects_invalid_or_mutated_existing_revision(self):
        invalid = valid_netlist()
        invalid["nets"][0]["connections"] = [{"component": "Q0", "pin": "out"}]
        response = self.client.post("/api/eda/projects/quenting", json={
            "design_id": "quantum-chip-02",
            "revision": "rev-1",
            "netlist": invalid,
        })
        self.assertEqual(response.status_code, 400)

        original = {
            "design_id": "quantum-chip-03",
            "revision": "rev-1",
            "netlist": valid_netlist(),
        }
        created = self.client.post("/api/eda/projects/quenting", json=original)
        self.assertEqual(created.status_code, 200, created.text)
        changed = dict(original)
        changed["netlist"] = valid_netlist("Changed content under same revision")
        rejected = self.client.post("/api/eda/projects/quenting", json=changed)
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("different content", rejected.json()["detail"]["message"])

    def test_tacto_source_not_found_returns_not_found(self):
        missing = self.client.post("/api/eda/projects/tacto", json={
            "product_id": "00000000000000000000000000000000",
        })
        self.assertEqual(missing.status_code, 404)
        self.assertIn("TACTO product was not found", missing.json()["detail"]["message"])

    def test_api_rejects_unknown_fields_and_missing_projects(self):
        unknown = self.client.post("/api/eda/projects/tacto", json={
            "product_id": "p-1", "path": "/tmp/outside",
        })
        self.assertEqual(unknown.status_code, 400)
        missing = self.client.get("/api/eda/projects/not-a-project")
        self.assertEqual(missing.status_code, 404)

    def test_project_manifest_persists_after_studio_restart(self):
        product_id = self.create_tacto_product()
        created = self.client.post("/api/eda/projects/tacto", json={"product_id": product_id})
        self.assertEqual(created.status_code, 200, created.text)
        project_id = created.json()["project_id"]
        self.client.close()

        restarted = TestClient(create_app(self.workspace_root))
        try:
            fetched = restarted.get("/api/eda/projects/{}".format(project_id))
            self.assertEqual(fetched.status_code, 200, fetched.text)
            self.assertEqual(fetched.json()["project_id"], project_id)
        finally:
            restarted.close()


if __name__ == "__main__":
    unittest.main()
