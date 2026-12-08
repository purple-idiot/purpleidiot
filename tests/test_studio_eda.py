"""Integration tests for the shared EDA Workbench project onboarding."""
import tempfile
import unittest
from pathlib import Path

from idiot.eda import ToolCapabilities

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




class FakeEDAAdapter:
    def __init__(self):
        self._capabilities = ToolCapabilities(
            "test.adapter", "1.0", "Test EDA Tool", "2026.1",
            ("drc", "export"), ("application/json",), ("application/gds", "text/plain"),
            metadata={"internal_note": "must not be exposed"},
        )
        self.validated = []
        self.submitted = False

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, request):
        self.validated.append(request)
        if request.options.get("reject"):
            raise ValueError("test adapter rejected request")

    def submit(self, request):
        self.submitted = True
        return "provider-job-1"

    def status(self, job_id):
        return "queued"

    def cancel(self, job_id):
        return True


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

    def test_configured_adapter_capabilities_are_listed_without_provider_metadata(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            response = client.get("/api/eda/tools")
            self.assertEqual(response.status_code, 200, response.text)
            tool = response.json()["tools"][0]
            self.assertEqual(tool["adapter_id"], "test.adapter")
            self.assertEqual(tool["operations"], ["drc", "export"])
            self.assertNotIn("metadata", tool)
        finally:
            client.close()

    def test_adapter_selection_is_explicit_and_validated_without_submission(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            onboarded = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-adapter",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            })
            self.assertEqual(onboarded.status_code, 200, onboarded.text)
            project_id = onboarded.json()["project_id"]
            response = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter",
                "operation": "export",
                "output_format": "application/gds",
                "options": {"density": 0.5},
            })
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["valid"])
            self.assertFalse(response.json()["submitted"])
            self.assertEqual(response.json()["adapter_id"], "test.adapter")
            self.assertEqual(response.json()["input_format"], "application/json")
            self.assertEqual(len(adapter.validated), 1)
            self.assertEqual(adapter.validated[0].options["ueif_input_format"], "application/json")
            self.assertEqual(adapter.validated[0].options["ueif_output_format"], "application/gds")
            self.assertEqual(
                adapter.validated[0].options["ueif_payload_ref"]["kind"],
                "quenting.logical-netlist.v1",
            )
            self.assertFalse(adapter.submitted)
        finally:
            client.close()

    def test_adapter_selection_rejects_unknown_adapter_and_unsupported_capabilities(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            onboarded = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-adapter-errors",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            })
            project_id = onboarded.json()["project_id"]
            unknown = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "not-configured", "operation": "drc",
            })
            self.assertEqual(unknown.status_code, 404)
            unsupported = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter", "operation": "simulate",
            })
            self.assertEqual(unsupported.status_code, 400)
            unsupported_output = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter", "operation": "export",
                "output_format": "application/unknown",
            })
            self.assertEqual(unsupported_output.status_code, 400)
            rejected = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter", "operation": "drc",
                "options": {"reject": True},
            })
            self.assertEqual(rejected.status_code, 400)
            self.assertFalse(adapter.submitted)
        finally:
            client.close()

    def test_adapter_validation_reserves_ueif_fields_and_bounds_options(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            project = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-adapter-options",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            }).json()
            project_id = project["project_id"]
            reserved = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter",
                "operation": "drc",
                "options": {"ueif_input_format": "text/plain"},
            })
            self.assertEqual(reserved.status_code, 400)
            oversized = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter",
                "operation": "drc",
                "options": {"note": "x" * (65 * 1024)},
            })
            self.assertEqual(oversized.status_code, 400)
            self.assertEqual(adapter.validated, [])
            self.assertFalse(adapter.submitted)
        finally:
            client.close()

    def test_unconfigured_workbench_exposes_no_adapters(self):
        response = self.client.get("/api/eda/tools")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["tools"], [])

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
        restarted = TestClient(create_app(self.workspace_root))
        try:
            fetched = restarted.get("/api/eda/projects/{}".format(project_id))
            self.assertEqual(fetched.status_code, 200, fetched.text)
            self.assertEqual(fetched.json()["project_id"], project_id)
        finally:
            restarted.close()


if __name__ == "__main__":
    unittest.main()
