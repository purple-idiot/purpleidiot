"""Studio integration coverage for TACTO architecture authoring."""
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
class TactoStudioArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temporary_directory.name) / "studio"))

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def _product(self):
        response = self.client.post("/api/tacto/products", json={
            "name": "Architecture editor", "product_type": "embedded",
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["product_id"]

    def test_subsystem_and_component_authoring_persists_and_tracks_requirements(self):
        product_id = self._product()
        requirement = self.client.post(
            "/api/tacto/products/{}/requirements".format(product_id),
            json={"title": "Compute", "statement": "The device shall process sensor data."},
        )
        self.assertEqual(requirement.status_code, 200, requirement.text)
        requirement_id = requirement.json()["requirements"][0]["requirement_id"]

        subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(product_id),
            json={"name": "Compute subsystem", "category": "compute",
                  "description": "Application processing", "requirement_ids": [requirement_id]},
        )
        self.assertEqual(subsystem.status_code, 200, subsystem.text)
        subsystem_id = subsystem.json()["subsystems"][0]["subsystem_id"]

        component = self.client.post(
            "/api/tacto/products/{}/architecture-components".format(product_id),
            json={"name": "Main SoC", "discipline": "hardware", "component_type": "processor",
                  "subsystem_id": subsystem_id, "manufacturer": "Example",
                  "part_number": "SOC-001", "interfaces": ["USB-C", "MIPI-DSI"],
                  "requirement_ids": [requirement_id]},
        )
        self.assertEqual(component.status_code, 200, component.text)
        self.assertEqual(len(component.json()["architecture_components"]), 1)
        saved = self.client.get("/api/tacto/products/{}".format(product_id))
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()["subsystems"][0]["requirement_ids"], [requirement_id])
        self.assertEqual(saved.json()["architecture_components"][0]["subsystem_id"], subsystem_id)
        self.assertEqual(saved.json()["architecture_components"][0]["interfaces"], ["USB-C", "MIPI-DSI"])

    def test_invalid_architecture_references_are_rejected_without_partial_mutation(self):
        product_id = self._product()
        invalid_subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(product_id),
            json={"name": "Invalid", "category": "compute", "requirement_ids": ["f" * 32]},
        )
        self.assertEqual(invalid_subsystem.status_code, 400)
        self.assertIn("unknown product requirement", invalid_subsystem.json()["detail"]["message"])

        valid_subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(product_id),
            json={"name": "Compute", "category": "compute"},
        )
        self.assertEqual(valid_subsystem.status_code, 200, valid_subsystem.text)
        subsystem_id = valid_subsystem.json()["subsystems"][0]["subsystem_id"]

        invalid_component = self.client.post(
            "/api/tacto/products/{}/architecture-components".format(product_id),
            json={"name": "Broken", "discipline": "hardware", "component_type": "processor",
                  "subsystem_id": "e" * 32},
        )
        self.assertEqual(invalid_component.status_code, 400)
        self.assertIn("unknown subsystem", invalid_component.json()["detail"]["message"])

        saved = self.client.get("/api/tacto/products/{}".format(product_id)).json()
        self.assertEqual(len(saved["subsystems"]), 1)
        self.assertEqual(saved["subsystems"][0]["subsystem_id"], subsystem_id)
        self.assertEqual(saved["architecture_components"], [])

    def test_architecture_forms_are_present_in_tacto_page(self):
        page = self.client.get("/tacto")
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="subsystem-form"', page.text)
        self.assertIn('id="component-form"', page.text)
        self.assertIn('id="component-subsystem"', page.text)


    def test_bom_item_supplier_and_alternate_metadata_persist(self):
        product_id = self._product()
        subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(product_id),
            json={"name": "Power", "category": "power"},
        )
        self.assertEqual(subsystem.status_code, 200, subsystem.text)
        subsystem_id = subsystem.json()["subsystems"][0]["subsystem_id"]
        component = self.client.post(
            "/api/tacto/products/{}/architecture-components".format(product_id),
            json={"name": "Power controller", "discipline": "hardware",
                  "component_type": "power-management-ic", "subsystem_id": subsystem_id},
        )
        self.assertEqual(component.status_code, 200, component.text)
        component_id = component.json()["architecture_components"][0]["component_id"]

        primary = self.client.post(
            "/api/tacto/products/{}/bom-items".format(product_id),
            json={"component_id": component_id, "quantity": 1, "unit": "each",
                  "reference_designators": ["U1"],
                  "supplier_sources": [{"name": "Parts Supplier", "supplier_part_number": "PMIC-A",
                      "unit_cost": 2.75, "currency": "USD", "lead_time_days": 14}]},
        )
        self.assertEqual(primary.status_code, 200, primary.text)
        primary_item = primary.json()["bom_items"][0]

        alternate = self.client.post(
            "/api/tacto/products/{}/bom-items".format(product_id),
            json={"component_id": component_id, "quantity": 1, "unit": "each",
                  "alternate_item_ids": [primary_item["bom_item_id"]],
                  "reference_designators": ["U2"], "lifecycle_status": "active"},
        )
        self.assertEqual(alternate.status_code, 200, alternate.text)
        saved = self.client.get("/api/tacto/products/{}".format(product_id)).json()
        self.assertEqual(len(saved["bom_items"]), 2)
        self.assertEqual(saved["bom_items"][0]["supplier_sources"][0]["currency"], "USD")
        self.assertEqual(saved["bom_items"][0]["supplier_sources"][0]["lead_time_days"], 14)
        self.assertEqual(saved["bom_items"][1]["alternate_item_ids"], [primary_item["bom_item_id"]])
        self.assertEqual(saved["current_bom_revision"], 2)

    def test_bom_authoring_rejects_unknown_component_and_duplicate_designators(self):
        product_id = self._product()
        invalid = self.client.post(
            "/api/tacto/products/{}/bom-items".format(product_id),
            json={"component_id": "f" * 32, "quantity": 1},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("unknown architecture component", invalid.json()["detail"]["message"])

        subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(product_id),
            json={"name": "Power", "category": "power"},
        )
        subsystem_id = subsystem.json()["subsystems"][0]["subsystem_id"]
        component = self.client.post(
            "/api/tacto/products/{}/architecture-components".format(product_id),
            json={"name": "Power IC", "discipline": "hardware",
                  "component_type": "ic", "subsystem_id": subsystem_id},
        )
        component_id = component.json()["architecture_components"][0]["component_id"]
        first = self.client.post(
            "/api/tacto/products/{}/bom-items".format(product_id),
            json={"component_id": component_id, "reference_designators": ["U1"]},
        )
        self.assertEqual(first.status_code, 200, first.text)
        duplicate = self.client.post(
            "/api/tacto/products/{}/bom-items".format(product_id),
            json={"component_id": component_id, "reference_designators": ["U1"]},
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("duplicate reference designator", duplicate.json()["detail"]["message"])
        saved = self.client.get("/api/tacto/products/{}".format(product_id)).json()
        self.assertEqual(len(saved["bom_items"]), 1)


if __name__ == "__main__":
    unittest.main()
