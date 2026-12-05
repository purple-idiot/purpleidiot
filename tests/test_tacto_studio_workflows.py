"""Studio API tests for TACTO verification, lifecycle, and manufacturing workflows."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
    from idiot.studio.server import create_app
except ImportError:  # pragma: no cover
    TestClient = None
    create_app = None


@unittest.skipIf(TestClient is None, "Studio test dependencies are not installed")
class TactoWorkflowAuthoringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.tmp.name) / "studio"))
        created = self.client.post("/api/tacto/products", json={
            "name": "Workflow Device", "product_type": "embedded",
        })
        self.assertEqual(created.status_code, 200, created.text)
        self.product_id = created.json()["product_id"]
        req = self.client.post(f"/api/tacto/products/{self.product_id}/requirements", json={
            "title": "Runtime", "statement": "The device shall run for 12 hours.",
            "verification_method": "test",
        })
        self.assertEqual(req.status_code, 200, req.text)
        self.requirement_id = req.json()["requirements"][0]["requirement_id"]

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def post(self, suffix, payload):
        response = self.client.post(
            f"/api/tacto/products/{self.product_id}/{suffix}", json=payload
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_tacto_javascript_syntax_when_node_is_available(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is not installed")
        script = Path(__file__).resolve().parents[1] / "src" / "idiot" / "studio" / "static" / "tacto.js"
        result = subprocess.run([node, "--check", str(script)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_verification_and_manufacturing_workbench_forms_are_present(self):
        page = self.client.get("/tacto")
        self.assertEqual(page.status_code, 200)
        for form_id in (
            "product-details-form", "specification-form",
            "verification-case-form", "verification-run-form",
            "lifecycle-gate-form", "lifecycle-gate-review-form",
            "manufacturing-assessment-form", "manufacturing-operation-form",
            "work-instruction-form", "tooling-form", "pilot-lot-form",
            "readiness-review-form",
        ):
            self.assertIn('id="{}"'.format(form_id), page.text)

    def test_product_details_and_specifications_create_revisions(self):
        initial = self.client.get(f"/api/tacto/products/{self.product_id}").json()
        revised = self.client.put(f"/api/tacto/products/{self.product_id}", json={
            "name": "Workflow Device Rev B", "family": "Prototype",
            "status": "development", "description": "Updated definition",
            "change_summary": "Record product definition update",
        })
        self.assertEqual(revised.status_code, 200, revised.text)
        self.assertEqual(revised.json()["current_revision"], initial["current_revision"] + 1)
        specification = self.post("specifications", {
            "key": "display_size", "value": "8.0", "unit": "inch",
            "category": "display", "notes": "Diagonal measurement",
        })
        self.assertEqual(specification["specifications"][0]["key"], "display_size")
        saved = self.client.get(f"/api/tacto/products/{self.product_id}").json()
        self.assertEqual(saved["name"], "Workflow Device Rev B")
        self.assertEqual(saved["specifications"][0]["value"], "8.0")

    def test_verification_plan_run_and_gate_review_persist(self):
        product = self.post("verification-cases", {
            "title": "Battery endurance", "method": "test",
            "objective": "Verify the runtime requirement.",
            "requirement_ids": [self.requirement_id],
            "procedure_steps": ["Charge fully", "Run the profile", "Record runtime"],
            "acceptance_criteria": ["Runtime is at least 12 hours"],
        })
        case = product["verification_cases"][0]
        product = self.post("verification-runs", {
            "verification_case_id": case["verification_case_id"],
            "outcome": "passed", "expected_result": "At least 12 hours",
            "actual_result": "12.5 hours", "executed_by": "QA",
            "plan_revision": product["verification_revisions"][-1]["revision"],
            "evidence": [{"label": "Bench log", "uri": "artifacts/bench.log",
                          "evidence_type": "log"}],
        })
        self.assertEqual(len(product["verification_runs"]), 1)
        self.assertEqual(product["verification_runs"][0]["evidence"][0]["label"], "Bench log")

        product = self.post("lifecycle-gates", {
            "stage": "concept", "title": "Concept review",
            "entry_criteria": [{"description": "Product brief approved"}],
            "exit_criteria": [{"description": "Feasibility risks reviewed"}],
        })
        gate = product["lifecycle_gates"][0]
        criteria = gate["entry_criteria"] + gate["exit_criteria"]
        product = self.post("lifecycle-gate-reviews", {
            "gate_id": gate["gate_id"], "decision": "approved",
            "reviewed_by": "Engineering lead", "rationale": "Criteria reviewed.",
            "met_criterion_ids": [item["criterion_id"] for item in criteria],
            "verification_run_ids": [product["verification_runs"][0]["run_id"]],
            "evidence_ids": [product["verification_runs"][0]["evidence"][0]["evidence_id"]],
        })
        self.assertEqual(len(product["lifecycle_gate_reviews"]), 1)

        saved = self.client.get(f"/api/tacto/products/{self.product_id}").json()
        self.assertEqual(len(saved["verification_cases"]), 1)
        self.assertEqual(len(saved["lifecycle_gate_reviews"]), 1)

    def test_manufacturing_authoring_and_readiness_review_persist(self):
        product = self.post("subsystems", {"name": "Power", "category": "power"})
        subsystem_id = product["subsystems"][0]["subsystem_id"]
        product = self.post("architecture-components", {
            "name": "Power IC", "discipline": "hardware",
            "component_type": "controller", "subsystem_id": subsystem_id,
        })
        component_id = product["architecture_components"][0]["component_id"]
        product = self.post("bom-items", {"component_id": component_id, "quantity": 1})
        bom_id = product["bom_items"][0]["bom_item_id"]

        product = self.post("manufacturing-assessments", {
            "discipline": "dfm", "title": "Connector access",
            "finding": "Connector is difficult to reach.",
            "recommendation": "Move it to the board edge.",
            "severity": "medium", "disposition": "mitigated",
            "component_ids": [component_id], "bom_item_ids": [bom_id],
        })
        assessment_id = product["manufacturing_assessments"][0]["assessment_id"]

        product = self.post("manufacturing-operations", {
            "sequence": 10, "name": "PCB assembly", "work_center": "SMT line",
            "bom_item_ids": [bom_id],
        })
        operation_id = product["manufacturing_operations"][0]["operation_id"]
        product = self.post("work-instructions", {
            "operation_id": operation_id, "title": "PCB assembly WI",
            "revision": 1, "steps": ["Load PCB", "Place components", "Inspect joints"],
            "status": "released",
        })
        self.assertEqual(len(product["work_instructions"]), 1)

        product = self.post("tooling", {
            "name": "Alignment fixture", "tooling_type": "fixture",
            "identifier": "FIX-001", "status": "available",
        })
        tooling_id = product["tooling_records"][0]["tooling_id"]
        product = self.post("pilot-lots", {
            "lot_number": "PILOT-001", "quantity": 5,
            "product_revision": product["current_revision"],
            "bom_revision": product["current_bom_revision"],
            "status": "completed", "outcome": "Build reviewed",
        })
        lot_id = product["pilot_lots"][0]["lot_id"]
        product = self.post("production-readiness-reviews", {
            "decision": "approved", "reviewed_by": "Manufacturing lead",
            "rationale": "Pilot build and tooling reviewed.",
            "criteria": [{"description": "Pilot build reviewed"}],
            "met_criteria": ["Pilot build reviewed"],
            "assessment_ids": [assessment_id], "pilot_lot_ids": [lot_id],
            "tooling_ids": [tooling_id],
        })
        self.assertEqual(len(product["production_readiness_reviews"]), 1)
        saved = self.client.get(f"/api/tacto/products/{self.product_id}").json()
        self.assertEqual(len(saved["manufacturing_operations"]), 1)
        self.assertEqual(len(saved["pilot_lots"]), 1)
        self.assertEqual(len(saved["production_readiness_reviews"]), 1)


if __name__ == "__main__":
    unittest.main()
