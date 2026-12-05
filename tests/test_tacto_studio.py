"""HTTP integration tests for the TACTO product-engineering workspace."""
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
class TactoStudioTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temporary_directory.name) / "studio"))

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_tacto_ui_and_empty_workspace_are_served(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn('href="/tacto"', home.text)
        page = self.client.get("/tacto")
        self.assertEqual(page.status_code, 200)
        self.assertIn("TACTO", page.text)
        self.assertIn("Quality / NCR / CAPA", page.text)
        self.assertEqual(self.client.get("/api/tacto/products").json(), [])

    def test_product_requirement_quality_and_change_workflow_persists(self):
        created = self.client.post("/api/tacto/products", json={
            "name": "Prototype Device", "product_type": "embedded",
            "family": "Prototype", "description": "Local TACTO UI test",
        })
        self.assertEqual(created.status_code, 200, created.text)
        product_id = created.json()["product_id"]

        requirement = self.client.post("/api/tacto/products/{}/requirements".format(product_id), json={
            "title": "Ingress", "statement": "The enclosure shall resist water ingress.",
            "category": "safety", "priority": "high",
        })
        self.assertEqual(requirement.status_code, 200, requirement.text)
        self.assertEqual(len(requirement.json()["requirements"]), 1)

        ncr = self.client.post("/api/tacto/products/{}/ncr".format(product_id), json={
            "title": "Ingress failure", "description": "Water observed inside enclosure.",
            "severity": "critical", "source": "verification",
        })
        self.assertEqual(ncr.status_code, 200, ncr.text)
        ncr_id = ncr.json()["nonconformance_reports"][0]["ncr_id"]

        capa = self.client.post("/api/tacto/products/{}/capa".format(product_id), json={
            "title": "Seal correction", "ncr_ids": [ncr_id],
            "root_cause": "Seal compression variation",
            "corrective_action": "Replace seal tooling",
            "preventive_action": "Add compression inspection",
            "owner": "Quality",
        })
        self.assertEqual(capa.status_code, 200, capa.text)
        self.assertEqual(len(capa.json()["capa_records"]), 1)

        change = self.client.post("/api/tacto/products/{}/change-requests".format(product_id), json={
            "title": "Housing revision", "reason": "Improve sealing",
            "requested_by": "Engineering",
            "impact_analysis": [{"area": "mechanical", "impact": "Housing geometry changes",
                                 "required_action": "Review tooling and verification"}],
        })
        self.assertEqual(change.status_code, 200, change.text)
        self.assertEqual(len(change.json()["change_requests"]), 1)

        reopened = self.client.get("/api/tacto/products/{}".format(product_id))
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(len(reopened.json()["nonconformance_reports"]), 1)
        self.assertEqual(len(reopened.json()["change_requests"]), 1)


    def test_change_request_review_and_order_endpoints(self):
        created = self.client.post("/api/tacto/products", json={
            "name": "Change Flow", "product_type": "embedded",
        })
        product_id = created.json()["product_id"]
        change = self.client.post("/api/tacto/products/{}/change-requests".format(product_id), json={
            "title": "Connector change", "reason": "Improve serviceability",
            "requested_by": "Engineering",
            "impact_analysis": [{"area": "mechanical", "impact": "Connector location changes",
                                 "required_action": "Review enclosure and verification"}],
        })
        self.assertEqual(change.status_code, 200, change.text)
        request_id = change.json()["change_requests"][0]["request_id"]
        decision = self.client.post(
            "/api/tacto/products/{}/change-requests/{}/decision".format(product_id, request_id),
            json={"decision": "approved", "decided_by": "Reviewer",
                  "rationale": "Impact assessment accepted"},
        )
        self.assertEqual(decision.status_code, 200, decision.text)
        order = self.client.post("/api/tacto/products/{}/change-orders".format(product_id), json={
            "request_id": request_id, "implementation_summary": "Update connector layout",
            "implemented_by": "Engineering",
        })
        self.assertEqual(order.status_code, 200, order.text)
        self.assertEqual(len(order.json()["change_orders"]), 1)

    def test_invalid_tacto_input_returns_controlled_error(self):
        response = self.client.post("/api/tacto/products", json={"name": "", "product_type": "other"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["error"], "ValueError")


if __name__ == "__main__":
    unittest.main()
