"""CRM, BOM supplier-link and stock-ledger integration tests for TACTO."""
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
class TactoSupplyChainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "studio"
        self.client = TestClient(create_app(self.root))
        created = self.client.post("/api/tacto/products", json={
            "name": "Supply Chain Device", "product_type": "embedded",
        })
        self.assertEqual(created.status_code, 200, created.text)
        self.product_id = created.json()["product_id"]
        subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(self.product_id),
            json={"name": "Power", "category": "power"},
        )
        self.assertEqual(subsystem.status_code, 200, subsystem.text)
        subsystem_id = subsystem.json()["subsystems"][0]["subsystem_id"]
        component = self.client.post(
            "/api/tacto/products/{}/architecture-components".format(self.product_id),
            json={"name": "Power IC", "discipline": "hardware",
                  "component_type": "controller", "subsystem_id": subsystem_id,
                  "part_number": "PWR-100"},
        )
        self.assertEqual(component.status_code, 200, component.text)
        component_id = component.json()["architecture_components"][0]["component_id"]
        bom = self.client.post(
            "/api/tacto/products/{}/bom-items".format(self.product_id),
            json={"component_id": component_id, "quantity": 3, "unit": "each"},
        )
        self.assertEqual(bom.status_code, 200, bom.text)
        self.bom_item_id = bom.json()["bom_items"][0]["bom_item_id"]

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_contacts_supplier_links_and_inventory_ledger_persist(self):
        contact = self.client.post("/api/tacto/contacts", json={
            "company_name": "Example Components", "contact_name": "Asha Rao",
            "contact_type": "supplier", "email": "asha@example.test",
            "phone": "+91-9000000000",
        })
        self.assertEqual(contact.status_code, 200, contact.text)
        contact_id = contact.json()["contact_id"]
        self.assertEqual(len(self.client.get("/api/tacto/contacts").json()), 1)

        link = self.client.post(
            "/api/tacto/products/{}/supply-chain/suppliers".format(self.product_id),
            json={"bom_item_id": self.bom_item_id, "contact_id": contact_id,
                  "supplier_part_number": "EX-PWR-100",
                  "quoted_unit_cost": 12.5, "currency": "INR", "lead_time_days": 7},
        )
        self.assertEqual(link.status_code, 200, link.text)
        self.assertEqual(link.json()["contact_id"], contact_id)

        endpoint = "/api/tacto/products/{}/supply-chain/movements".format(self.product_id)
        for payload in (
            {"bom_item_id": self.bom_item_id, "movement_type": "receipt", "quantity": 10},
            {"bom_item_id": self.bom_item_id, "movement_type": "reserve", "quantity": 2},
            {"bom_item_id": self.bom_item_id, "movement_type": "issue", "quantity": 5},
            {"bom_item_id": self.bom_item_id, "movement_type": "incoming", "quantity": 4},
        ):
            response = self.client.post(endpoint, json=payload)
            self.assertEqual(response.status_code, 200, response.text)

        report = self.client.get(
            "/api/tacto/products/{}/supply-chain/stock".format(self.product_id)
        )
        self.assertEqual(report.status_code, 200, report.text)
        row = report.json()[0]
        self.assertEqual(row["on_hand"], 5)
        self.assertEqual(row["reserved"], 2)
        self.assertEqual(row["available"], 3)
        self.assertEqual(row["incoming"], 4)
        self.assertEqual(row["shortage_for_one_build"], 0)
        self.assertEqual(len(self.client.get(endpoint).json()), 4)

        self.client.close()
        self.client = TestClient(create_app(self.root))
        self.assertEqual(len(self.client.get("/api/tacto/contacts").json()), 1)
        self.assertEqual(len(self.client.get(
            "/api/tacto/products/{}/supply-chain/stock".format(self.product_id)
        ).json()), 1)
        self.assertEqual(len(self.client.get(endpoint).json()), 4)

    def test_invalid_stock_operations_and_duplicate_contacts_are_rejected(self):
        contact_payload = {"company_name": "Parts Co", "contact_name": "Sam",
                           "contact_type": "supplier"}
        self.assertEqual(self.client.post("/api/tacto/contacts", json=contact_payload).status_code, 200)
        duplicate = self.client.post("/api/tacto/contacts", json=contact_payload)
        self.assertNotEqual(duplicate.status_code, 200)

        store = self.client.app.state.tacto_workspace.supply_chain
        with self.assertRaises(ValueError):
            store.add_movement(self.product_id, {
                "bom_item_id": self.bom_item_id, "movement_type": "issue", "quantity": 1,
            })
        with self.assertRaises(ValueError):
            store.add_movement(self.product_id, {
                "bom_item_id": self.bom_item_id, "movement_type": "release", "quantity": 1,
            })
        with self.assertRaises(ValueError):
            store.add_movement(self.product_id, {
                "bom_item_id": self.bom_item_id, "movement_type": "receipt",
                "quantity": 1, "unit": "kg",
            })

    def test_contact_scope_and_supplier_role_validation(self):
        customer = self.client.post("/api/tacto/contacts", json={
            "company_name": "Customer Co", "contact_name": "Lee", "contact_type": "customer",
        }).json()
        store = self.client.app.state.tacto_workspace.supply_chain
        with self.assertRaises(ValueError):
            store.add_supplier_link(self.product_id, {
                "bom_item_id": self.bom_item_id, "contact_id": customer["contact_id"],
            })

    def test_crm_erp_navigation_and_forms_are_present(self):
        page = self.client.get("/tacto")
        self.assertEqual(page.status_code, 200)
        for element_id in ("contact-form", "supplier-link-form", "stock-movement-form",
                           "stock-report-list", "movement-list"):
            self.assertIn('id="{}"'.format(element_id), page.text)


if __name__ == "__main__":
    unittest.main()
