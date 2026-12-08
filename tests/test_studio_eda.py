"""Integration tests for the shared EDA Workbench project onboarding."""
import json
import tempfile
import unittest
from pathlib import Path

from idiot.eda import ArtifactRef, EDAResult, ToolCapabilities
from idiot.ai.engineering import EngineeringOperationPolicy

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
    def __init__(self, adapter_id="test.adapter", input_formats=("application/json",)):
        self._capabilities = ToolCapabilities(
            adapter_id, "1.0", "Test EDA Tool", "2026.1",
            ("drc", "export"), tuple(input_formats), ("application/gds", "text/plain"),
            metadata={"internal_note": "must not be exposed"},
        )
        self.validated = []
        self.submitted = False
        self.provider_state = "queued"
        self.last_request = None
        self.result_artifact_bytes = b"verified-output-report"

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, request):
        self.validated.append(request)
        if request.options.get("reject"):
            raise ValueError("test adapter rejected request")

    def submit(self, request):
        self.submitted = True
        self.last_request = request
        return "provider-job-1"

    def status(self, job_id):
        return self.provider_state

    def cancel(self, job_id):
        self.provider_state = "cancelled"
        return True

    def result(self, job_id):
        output = ArtifactRef(
            "test-report", "report", "text/plain",
            "provider://test/report.txt",
            __import__("hashlib").sha256(self.result_artifact_bytes).hexdigest(),
            len(self.result_artifact_bytes),
        )
        return EDAResult(
            self.last_request.digest(), self.capabilities.adapter_id,
            self.capabilities.adapter_version, self.capabilities.tool_name,
            self.capabilities.tool_version, "succeeded", "EDA checks completed; access_token=topsecret https://provider.example/report?sig=signed-secret",
            (output,), provider_metadata={"access_token": "do-not-persist"},
        )

    def read_artifact(self, artifact):
        return self.result_artifact_bytes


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

    def test_multiple_host_configured_providers_are_listed_together(self):
        adapters = tuple(FakeEDAAdapter(adapter_id) for adapter_id in (
            "kicad.adapter", "klayout.adapter", "ngspice.adapter", "openroad.adapter",
        ))
        client = TestClient(create_app(self.workspace_root, eda_adapters=adapters))
        try:
            response = client.get("/api/eda/tools")
            self.assertEqual(response.status_code, 200, response.text)
            ids = {tool["adapter_id"] for tool in response.json()["tools"]}
            self.assertEqual(ids, {
                "kicad.adapter", "klayout.adapter", "ngspice.adapter", "openroad.adapter",
            })
            self.assertEqual(len(response.json()["tools"]), 4)
            diagnostics = client.get("/api/eda/diagnostics")
            self.assertEqual(diagnostics.status_code, 200, diagnostics.text)
            self.assertEqual(diagnostics.json()["adapter_count"], 4)
            self.assertEqual(diagnostics.json()["status"], "incomplete")
            self.assertIn("configuration-only", diagnostics.json()["mode"])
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
            secret_key = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter", "operation": "drc",
                "options": {"api_key": "super-secret"},
            })
            bearer_value = client.post("/api/eda/projects/{}/validate".format(project_id), json={
                "adapter_id": "test.adapter", "operation": "drc",
                "options": {"note": "Bearer super-secret"},
            })
            self.assertEqual(secret_key.status_code, 400)
            self.assertEqual(bearer_value.status_code, 400)
            self.assertEqual(adapter.validated, [])
            self.assertFalse(adapter.submitted)
        finally:
            client.close()

    def test_engineering_loop_approval_execution_and_evidence_survive_studio_restart(self):
        adapter = FakeEDAAdapter()
        policy = EngineeringOperationPolicy(
            "test.adapter", "drc",
            {
                "type": "object",
                "properties": {
                    "ueif_input_format": {"type": "string"},
                    "ueif_output_format": {"type": "string"},
                    "ueif_payload_ref": {
                        "type": "object",
                        "properties": {
                            "kind": {"type": "string"},
                            "uri": {"type": "string"},
                            "media_type": {"type": "string"},
                        },
                        "required": ["kind", "uri", "media_type"],
                        "additionalProperties": False,
                    },
                },
                "required": ["ueif_input_format", "ueif_output_format", "ueif_payload_ref"],
                "additionalProperties": False,
            },
            allowed_domains=("quenting.quantum",),
            accepted_input_media_types=("application/json",),
            allowed_location_schemes=("workspace",),
            approval_required=True,
        )
        kwargs = {
            "eda_adapters": (adapter,),
            "eda_engineering_policies": (policy,),
            "engineering_approval_authorizer": lambda proposal, actor: actor == "reviewer",
        }
        client = TestClient(create_app(self.workspace_root, **kwargs))
        try:
            project = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-loop",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            }).json()
            started = client.post(
                "/api/eda/projects/{}/engineering-loops".format(project["project_id"]),
                json={
                    "run_id": "studio-loop-1", "adapter_id": "test.adapter",
                    "operation": "drc", "output_format": "text/plain",
                },
            )
            self.assertEqual(started.status_code, 200, started.text)
            self.assertEqual(started.json()["state"], "pending_approval")
            self.assertFalse(adapter.submitted)
            self.assertEqual(
                client.get("/api/eda/engineering/policies").json()["policies"][0]["adapter_id"],
                "test.adapter",
            )
        finally:
            client.close()

        # A fresh Studio process has a fresh in-memory action registry, but the
        # durable loop proposal and its request are sufficient to rehydrate it.
        restarted_adapter = FakeEDAAdapter()
        restarted = TestClient(create_app(self.workspace_root, **{
            **kwargs, "eda_adapters": (restarted_adapter,),
        }))
        try:
            loaded = restarted.get("/api/eda/engineering-loops/studio-loop-1")
            self.assertEqual(loaded.status_code, 200, loaded.text)
            approved = restarted.post(
                "/api/eda/engineering-loops/studio-loop-1/approve",
                json={"reviewer_id": "reviewer"},
            )
            self.assertEqual(approved.status_code, 200, approved.text)
            self.assertEqual(approved.json()["current_step"] if "current_step" in approved.json() else approved.json()["steps"][-1]["state"], "approved")
            executed = restarted.post("/api/eda/engineering-loops/studio-loop-1/execute")
            self.assertEqual(executed.status_code, 200, executed.text)
            self.assertEqual(executed.json()["state"], "running")
            self.assertTrue(restarted_adapter.submitted)

            restarted_adapter.provider_state = "succeeded"
            refreshed = restarted.post("/api/eda/engineering-loops/studio-loop-1/refresh")
            self.assertEqual(refreshed.status_code, 200, refreshed.text)
            self.assertEqual(refreshed.json()["state"], "awaiting_assessment")
            assessed = restarted.post(
                "/api/eda/engineering-loops/studio-loop-1/assess",
                json={
                    "assessment_id": "studio-assessment-1",
                    "outcome": "pass",
                    "summary": "Configured checks passed.",
                    "findings": [],
                },
            )
            self.assertEqual(assessed.status_code, 200, assessed.text)
            self.assertEqual(assessed.json()["state"], "completed")
            package = restarted.get(
                "/api/eda/engineering-loops/studio-loop-1/review-package"
            )
            self.assertEqual(package.status_code, 200, package.text)
            self.assertEqual(package.json()["package"]["steps"][0]["assessment"]["assessment_id"], "studio-assessment-1")
            events = restarted.get("/api/eda/engineering-loops/studio-loop-1/events")
            self.assertEqual(events.status_code, 200, events.text)
            self.assertGreaterEqual(len(events.json()["events"]), 5)
        finally:
            restarted.close()

    def test_studio_correction_uses_new_immutable_project_snapshot(self):
        adapter = FakeEDAAdapter()
        policy = EngineeringOperationPolicy(
            "test.adapter", "drc",
            {
                "type": "object",
                "properties": {
                    "ueif_input_format": {"type": "string"},
                    "ueif_output_format": {"type": "string"},
                    "ueif_payload_ref": {
                        "type": "object",
                        "properties": {
                            "kind": {"type": "string"},
                            "uri": {"type": "string"},
                            "media_type": {"type": "string"},
                        },
                        "required": ["kind", "uri", "media_type"],
                        "additionalProperties": False,
                    },
                },
                "required": ["ueif_input_format", "ueif_output_format", "ueif_payload_ref"],
                "additionalProperties": False,
            },
            allowed_domains=("quenting.quantum",),
            accepted_input_media_types=("application/json",),
            allowed_location_schemes=("workspace",),
            approval_required=True,
        )
        client = TestClient(create_app(
            self.workspace_root, eda_adapters=(adapter,),
            eda_engineering_policies=(policy,),
            engineering_approval_authorizer=lambda proposal, actor: actor == "reviewer",
        ))
        try:
            first = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-correction",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            }).json()
            run = client.post(
                "/api/eda/projects/{}/engineering-loops".format(first["project_id"]),
                json={
                    "run_id": "studio-correction-1", "adapter_id": "test.adapter",
                    "operation": "drc", "output_format": "text/plain",
                },
            )
            self.assertEqual(run.status_code, 200, run.text)
            approved = client.post(
                "/api/eda/engineering-loops/studio-correction-1/approve",
                json={"reviewer_id": "reviewer"},
            )
            self.assertEqual(approved.status_code, 200, approved.text)
            executed = client.post("/api/eda/engineering-loops/studio-correction-1/execute")
            self.assertEqual(executed.status_code, 200, executed.text)
            adapter.provider_state = "succeeded"
            refreshed = client.post("/api/eda/engineering-loops/studio-correction-1/refresh")
            self.assertEqual(refreshed.json()["state"], "awaiting_assessment")
            assessed = client.post(
                "/api/eda/engineering-loops/studio-correction-1/assess",
                json={
                    "assessment_id": "studio-correction-assessment",
                    "outcome": "needs_correction",
                    "summary": "One rule violation remains.",
                    "findings": [{
                        "finding_id": "clearance-1", "code": "drc.clearance",
                        "severity": "error", "message": "Configured clearance was not met.",
                    }],
                },
            )
            self.assertEqual(assessed.status_code, 200, assessed.text)
            second = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-correction",
                "revision": "rev-2",
                "netlist": valid_netlist(name="Corrected logical netlist"),
            }).json()
            self.assertNotEqual(first["project_id"], second["project_id"])
            proposed = client.post(
                "/api/eda/engineering-loops/studio-correction-1/corrections",
                json={
                    "project_id": second["project_id"],
                    "adapter_id": "test.adapter",
                    "operation": "drc",
                    "output_format": "text/plain",
                },
            )
            self.assertEqual(proposed.status_code, 200, proposed.text)
            self.assertEqual(proposed.json()["state"], "pending_approval")
            self.assertEqual(proposed.json()["project_id"], first["project_id"])
            self.assertEqual(proposed.json()["steps"][1]["request"]["project_id"], second["project_id"])
            self.assertEqual(proposed.json()["steps"][1]["request"]["design_ref"]["revision"], "rev-2")
        finally:
            client.close()

    def test_job_submission_refresh_result_and_provenance_are_persisted(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            project = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-job",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            }).json()
            project_id = project["project_id"]
            submitted = client.post("/api/eda/projects/{}/jobs".format(project_id), json={
                "adapter_id": "test.adapter",
                "operation": "export",
                "output_format": "application/gds",
                "options": {"density": 0.5},
            })
            self.assertEqual(submitted.status_code, 200, submitted.text)
            job = submitted.json()
            self.assertEqual(job["state"], "queued")
            self.assertNotIn("provider_job_id", job)
            self.assertTrue(job["provider_job_id_present"])
            self.assertTrue(adapter.submitted)
            self.assertEqual(job["operation"], "export")
            adapter.provider_state = "succeeded"
            refreshed = client.post("/api/eda/jobs/{}/refresh".format(job["job_id"]))
            self.assertEqual(refreshed.status_code, 200, refreshed.text)
            self.assertEqual(refreshed.json()["state"], "succeeded")
            self.assertTrue(refreshed.json()["result_digest"])
            evidence = client.get("/api/eda/jobs/{}/evidence".format(job["job_id"]))
            self.assertEqual(evidence.status_code, 200, evidence.text)
            record = evidence.json()["provenance"]
            self.assertEqual(record["status"], "succeeded")
            self.assertEqual(
                [item["status"] for item in record["verifications"]],
                ["verified", "verified"],
            )
            self.assertNotIn("provider_metadata", evidence.json()["result"])
            self.assertNotIn("topsecret", evidence.json()["result"]["summary"])
            self.assertNotIn("signed-secret", evidence.json()["result"]["summary"])
            self.assertEqual(
                record["output_artifacts"][0]["location"],
                "artifact://" + record["output_artifacts"][0]["artifact_id"],
            )
            self.assertNotIn("test-report", json.dumps(record))
            self.assertNotIn("provider://", json.dumps(record))
            registry_text = (self.workspace_root / "eda" / "jobs" / "jobs.json").read_text(encoding="utf-8")
            self.assertNotIn("do-not-persist", registry_text)
            listed = client.get("/api/eda/jobs")
            self.assertEqual(listed.status_code, 200)
            self.assertEqual(listed.json()["jobs"][0]["job_id"], job["job_id"])
        finally:
            client.close()

    def test_job_history_and_request_survive_studio_restart(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        project = client.post("/api/eda/projects/quenting", json={
            "design_id": "quantum-chip-persistent-job",
            "revision": "rev-1",
            "netlist": valid_netlist(),
        }).json()
        submitted = client.post("/api/eda/projects/{}/jobs".format(project["project_id"]), json={
            "adapter_id": "test.adapter", "operation": "drc",
        })
        job_id = submitted.json()["job_id"]
        client.close()
        restarted = TestClient(create_app(self.workspace_root, eda_adapters=(FakeEDAAdapter(),)))
        try:
            fetched = restarted.get("/api/eda/jobs/{}".format(job_id))
            self.assertEqual(fetched.status_code, 200, fetched.text)
            self.assertEqual(fetched.json()["operation"], "drc")
            self.assertEqual(fetched.json()["state"], "queued")
            self.assertEqual(
                restarted.get("/api/eda/jobs").json()["jobs"][0]["job_id"],
                job_id,
            )
        finally:
            restarted.close()

    def test_cancel_is_a_request_until_provider_confirms_terminal_state(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            project = client.post("/api/eda/projects/quenting", json={
                "design_id": "quantum-chip-cancel",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            }).json()
            job = client.post("/api/eda/projects/{}/jobs".format(project["project_id"]), json={
                "adapter_id": "test.adapter", "operation": "drc",
            }).json()
            cancelled = client.post("/api/eda/jobs/{}/cancel".format(job["job_id"]))
            self.assertEqual(cancelled.status_code, 200, cancelled.text)
            self.assertEqual(cancelled.json()["state"], "cancel_requested")
            self.assertFalse(cancelled.json()["state"] == "cancelled")
            refreshed = client.post("/api/eda/jobs/{}/refresh".format(job["job_id"]))
            self.assertEqual(refreshed.status_code, 200, refreshed.text)
            self.assertEqual(refreshed.json()["state"], "cancelled")
            self.assertEqual(
                client.get("/api/eda/jobs/{}/evidence".format(job["job_id"])).json()["provenance"]["status"],
                "cancelled",
            )
        finally:
            client.close()

    def test_missing_job_returns_not_found(self):
        response = self.client.get("/api/eda/jobs/not-a-job")
        self.assertEqual(response.status_code, 404)

    def test_unconfigured_workbench_exposes_no_adapters(self):
        response = self.client.get("/api/eda/tools")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["tools"], [])

    def test_workbench_page_and_dashboard_link_are_served(self):
        page = self.client.get("/eda")
        self.assertEqual(page.status_code, 200)
        self.assertIn("EDA Workbench", page.text)
        self.assertIn("/static/eda.js", page.text)
        self.assertIn("AI engineering loop", page.text)
        self.assertIn("start-engineering-loop", page.text)
        script = self.client.get("/static/eda.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("/api/eda/projects/quenting", script.text)
        self.assertIn("/api/eda/engineering-loops", script.text)
        self.assertIn("APPROVE", script.text)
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



    def test_trusted_native_artifact_handoff_is_content_addressed_and_selectable(self):
        adapter = FakeEDAAdapter()
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            project = client.post("/api/eda/projects/quenting", json={
                "design_id": "native-artifact-project",
                "revision": "rev-1",
                "netlist": valid_netlist(),
            })
            self.assertEqual(project.status_code, 200, project.text)
            project_id = project.json()["project_id"]
            workspace = client.app.state.eda_workspace
            first_bytes = b'{"native_fixture":"layout-input"}'
            second_bytes = b'{"native_fixture":"constraints-input"}'
            first = workspace.attach_native_artifact(
                project_id, "layout-fixture", "application/json", first_bytes, "json",
            )
            second = workspace.attach_native_artifact(
                project_id, "constraints-fixture", "application/json", second_bytes, "json",
            )
            self.assertEqual(first["sha256"], __import__("hashlib").sha256(first_bytes).hexdigest())
            self.assertTrue(first["location"].startswith("workspace://eda/artifacts/"))
            self.assertEqual(
                workspace.projects.read_native_artifact(project_id, "layout-fixture"),
                first_bytes,
            )
            resolved = Path(workspace.resolve_native_artifact_path(ArtifactRef(**first)))
            self.assertEqual(resolved.read_bytes(), first_bytes)

            selected = client.post(
                "/api/eda/projects/{}/validate".format(project_id),
                json={
                    "adapter_id": "test.adapter",
                    "operation": "drc",
                    "artifact_ids": ["layout-fixture", "constraints-fixture"],
                },
            )
            self.assertEqual(selected.status_code, 200, selected.text)
            self.assertEqual(selected.json()["artifact_ids"], [
                "layout-fixture", "constraints-fixture",
            ])
            self.assertEqual(selected.json()["input_formats"], [
                "application/json", "application/json",
            ])
            self.assertEqual(
                [item.artifact_id for item in adapter.validated[-1].input_artifacts],
                ["layout-fixture", "constraints-fixture"],
            )
            self.assertEqual(
                [item.sha256 for item in adapter.validated[-1].input_artifacts],
                [first["sha256"], second["sha256"]],
            )

            unsafe_suffix = None
            with self.assertRaises(ValueError):
                workspace.attach_native_artifact(
                    project_id, "unsafe-fixture", "application/json",
                    b"unsafe", "../outside",
                )
            unsafe_selection = client.post(
                "/api/eda/projects/{}/validate".format(project_id),
                json={
                    "adapter_id": "test.adapter",
                    "operation": "drc",
                    "artifact_ids": ["/etc/passwd"],
                },
            )
            self.assertEqual(unsafe_selection.status_code, 400)

            same = workspace.attach_native_artifact(
                project_id, "layout-fixture", "application/json", first_bytes, "json",
            )
            self.assertEqual(same, first)
            with self.assertRaises(ValueError):
                workspace.attach_native_artifact(
                    project_id, "layout-fixture", "application/json",
                    b"different bytes", "json",
                )
        finally:
            client.close()

        restarted = TestClient(create_app(self.workspace_root))
        try:
            restored = restarted.get("/api/eda/projects/{}".format(project_id))
            self.assertEqual(restored.status_code, 200, restored.text)
            self.assertEqual(
                [item["artifact_id"] for item in restored.json()["manifest"]["artifacts"]],
                ["layout-fixture", "constraints-fixture"],
            )
            self.assertEqual(
                restarted.app.state.eda_workspace.projects.read_native_artifact(
                    project_id, "constraints-fixture",
                ),
                second_bytes,
            )
        finally:
            restarted.close()


    def test_tacto_project_accepts_host_native_artifact_without_mutating_product(self):
        fixture_media_type = "application/vnd.test.native-fixture"
        adapter = FakeEDAAdapter(input_formats=(fixture_media_type,))
        client = TestClient(create_app(self.workspace_root, eda_adapters=(adapter,)))
        try:
            created = client.post("/api/tacto/products", json={
                "name": "TACTO EDA Fixture Product",
                "product_type": "embedded",
                "family": "acceptance",
                "description": "Synthetic host handoff test; not a real CAD artifact.",
            })
            self.assertEqual(created.status_code, 200, created.text)
            product_id = created.json()["product_id"]
            requirement = client.post(
                "/api/tacto/products/{}/requirements".format(product_id),
                json={
                    "title": "Board input",
                    "statement": "The controller shall accept the declared supply input.",
                    "category": "electrical",
                    "priority": "high",
                },
            )
            self.assertEqual(requirement.status_code, 200, requirement.text)
            before = client.get("/api/tacto/products/{}".format(product_id)).json()

            project = client.post("/api/eda/projects/tacto", json={
                "product_id": product_id,
            })
            self.assertEqual(project.status_code, 200, project.text)
            self.assertEqual(project.json()["domain"], "tacto.product")
            project_id = project.json()["project_id"]
            fixture_bytes = b"synthetic-test-fixture-not-a-valid-kicad-or-fabrication-file"
            workspace = client.app.state.eda_workspace
            artifact = workspace.attach_native_artifact(
                project_id, "tacto-fixture-input", fixture_media_type,
                fixture_bytes, "fixture",
            )
            validation = client.post(
                "/api/eda/projects/{}/validate".format(project_id),
                json={
                    "adapter_id": "test.adapter",
                    "operation": "drc",
                    "artifact_ids": ["tacto-fixture-input"],
                },
            )
            self.assertEqual(validation.status_code, 200, validation.text)
            self.assertEqual(validation.json()["artifact_ids"], ["tacto-fixture-input"])
            self.assertEqual(validation.json()["input_format"], fixture_media_type)
            self.assertEqual(adapter.validated[-1].input_artifacts[0].sha256, artifact["sha256"])

            after = client.get("/api/tacto/products/{}".format(product_id)).json()
            self.assertEqual(after, before)
        finally:
            client.close()


    def test_tacto_and_quenting_artifacts_are_project_scoped_across_restart(self):
        product_id = self.create_tacto_product()
        tacto_response = self.client.post(
            "/api/eda/projects/tacto", json={"product_id": product_id},
        )
        self.assertEqual(tacto_response.status_code, 200, tacto_response.text)
        tacto_project_id = tacto_response.json()["project_id"]

        quenting_response = self.client.post("/api/eda/projects/quenting", json={
            "design_id": "chip-isolation-01",
            "revision": "layout-r1",
            "netlist": valid_netlist(),
        })
        self.assertEqual(quenting_response.status_code, 200, quenting_response.text)
        quenting_project_id = quenting_response.json()["project_id"]
        self.assertNotEqual(tacto_project_id, quenting_project_id)
        self.assertEqual(tacto_response.json()["domain"], "tacto.product")
        self.assertEqual(quenting_response.json()["domain"], "quenting.quantum")

        workspace = self.client.app.state.eda_workspace
        workspace.register_adapter(FakeEDAAdapter())
        tacto_bytes = b"tacto-native-board-fixture"
        quenting_bytes = b"quenting-native-layout-fixture"
        tacto_artifact = workspace.attach_native_artifact(
            tacto_project_id, "domain-local-input", "application/json",
            tacto_bytes, "json",
        )
        # An artifact ID is scoped to a project manifest, not a global lookup key.
        cross_domain = self.client.post(
            "/api/eda/projects/{}/validate".format(quenting_project_id),
            json={
                "adapter_id": "test.adapter", "operation": "drc",
                "artifact_ids": ["domain-local-input"],
            },
        )
        self.assertEqual(cross_domain.status_code, 400)
        self.assertIn("not registered to this project", cross_domain.json()["detail"]["message"])

        quenting_artifact = workspace.attach_native_artifact(
            quenting_project_id, "domain-local-input", "application/json",
            quenting_bytes, "json",
        )
        self.assertNotEqual(tacto_artifact["sha256"], quenting_artifact["sha256"])
        self.assertEqual(
            workspace.projects.read_native_artifact(tacto_project_id, "domain-local-input"),
            tacto_bytes,
        )
        self.assertEqual(
            workspace.projects.read_native_artifact(quenting_project_id, "domain-local-input"),
            quenting_bytes,
        )

        tacto_validation = self.client.post(
            "/api/eda/projects/{}/validate".format(tacto_project_id),
            json={
                "adapter_id": "test.adapter", "operation": "drc",
                "artifact_ids": ["domain-local-input"],
            },
        )
        quenting_validation = self.client.post(
            "/api/eda/projects/{}/validate".format(quenting_project_id),
            json={
                "adapter_id": "test.adapter", "operation": "drc",
                "artifact_ids": ["domain-local-input"],
            },
        )
        self.assertEqual(tacto_validation.status_code, 200, tacto_validation.text)
        self.assertEqual(quenting_validation.status_code, 200, quenting_validation.text)
        self.assertEqual(
            self.client.app.state.eda_workspace.adapter_registry.get("test.adapter").validated[-2].input_artifacts[0].sha256,
            tacto_artifact["sha256"],
        )
        self.assertEqual(
            self.client.app.state.eda_workspace.adapter_registry.get("test.adapter").validated[-1].input_artifacts[0].sha256,
            quenting_artifact["sha256"],
        )

        restarted = TestClient(create_app(self.workspace_root))
        try:
            for project_id, expected in (
                (tacto_project_id, tacto_bytes),
                (quenting_project_id, quenting_bytes),
            ):
                fetched = restarted.get("/api/eda/projects/{}".format(project_id))
                self.assertEqual(fetched.status_code, 200, fetched.text)
                self.assertEqual(
                    restarted.app.state.eda_workspace.projects.read_native_artifact(
                        project_id, "domain-local-input",
                    ),
                    expected,
                )
        finally:
            restarted.close()

    def test_native_artifact_tampering_is_detected_before_adapter_validation(self):
        product_id = self.create_tacto_product()
        project = self.client.post(
            "/api/eda/projects/tacto", json={"product_id": product_id},
        ).json()
        workspace = self.client.app.state.eda_workspace
        workspace.register_adapter(FakeEDAAdapter())
        artifact = workspace.attach_native_artifact(
            project["project_id"], "tamper-check", "application/json",
            b"original-native-input", "json",
        )
        stored_path = workspace.projects.artifact_root / (
            artifact["sha256"] + ".json"
        )
        stored_path.write_bytes(b"tampered-native-input")
        with self.assertRaisesRegex(ValueError, "integrity verification"):
            workspace.projects.read_native_artifact(
                project["project_id"], "tamper-check",
            )
        rejected = self.client.post(
            "/api/eda/projects/{}/validate".format(project["project_id"]),
            json={
                "adapter_id": "test.adapter", "operation": "drc",
                "artifact_ids": ["tamper-check"],
            },
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("integrity verification", rejected.json()["detail"]["message"])
        adapter = self.client.app.state.eda_workspace.adapter_registry.get("test.adapter")
        self.assertEqual(adapter.validated, [])

    def test_mismatched_domain_manifest_is_rejected_before_provider_validation(self):
        product_id = self.create_tacto_product()
        project = self.client.post(
            "/api/eda/projects/tacto", json={"product_id": product_id},
        ).json()
        workspace = self.client.app.state.eda_workspace
        workspace.register_adapter(FakeEDAAdapter())
        project_store = workspace.projects
        data = project_store._read()
        data["projects"][project["project_id"]]["manifest"]["domain"] = "quenting.quantum"
        project_store._write(data)

        rejected = self.client.post(
            "/api/eda/projects/{}/validate".format(project["project_id"]),
            json={"adapter_id": "test.adapter", "operation": "drc"},
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("domain must match design_ref.domain", rejected.json()["detail"]["message"])
        adapter = self.client.app.state.eda_workspace.adapter_registry.get("test.adapter")
        self.assertEqual(adapter.validated, [])

if __name__ == "__main__":
    unittest.main()
