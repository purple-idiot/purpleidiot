"""Supplier quotation, purchase-order and goods-receipt workflow tests."""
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
class TactoProcurementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.tmp.name) / "studio"))
        created = self.client.post("/api/tacto/products", json={
            "name": "Procurement Device", "product_type": "embedded",
        })
        self.assertEqual(created.status_code, 200, created.text)
        self.product_id = created.json()["product_id"]
        subsystem = self.client.post(
            "/api/tacto/products/{}/subsystems".format(self.product_id),
            json={"name": "Power", "category": "power"},
        )
        subsystem_id = subsystem.json()["subsystems"][0]["subsystem_id"]
        component = self.client.post(
            "/api/tacto/products/{}/architecture-components".format(self.product_id),
            json={"name": "Power IC", "discipline": "hardware",
                  "component_type": "controller", "subsystem_id": subsystem_id},
        )
        component_id = component.json()["architecture_components"][0]["component_id"]
        bom = self.client.post(
            "/api/tacto/products/{}/bom-items".format(self.product_id),
            json={"component_id": component_id, "quantity": 3, "unit": "each"},
        )
        self.bom_item_id = bom.json()["bom_items"][0]["bom_item_id"]
        self.base = "/api/tacto/products/{}/procurement".format(self.product_id)
        self.supply = "/api/tacto/products/{}/supply-chain".format(self.product_id)
        self.supplier_ids = []
        for company in ("Alpha Parts", "Beta Components"):
            response = self.client.post("/api/tacto/contacts", json={
                "company_name": company, "contact_name": "Sales",
                "contact_type": "supplier",
            })
            self.assertEqual(response.status_code, 200, response.text)
            self.supplier_ids.append(response.json()["contact_id"])

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def add_quote(self, supplier_id, price, currency="INR"):
        return self.client.post(self.base + "/quotes", json={
            "bom_item_id": self.bom_item_id, "contact_id": supplier_id,
            "supplier_part_number": "PWR-100", "unit_price": price,
            "currency": currency, "lead_time_days": 5,
            "minimum_order_quantity": 2,
        })

    def test_quote_comparison_keeps_currencies_separate(self):
        first = self.add_quote(self.supplier_ids[0], 10, "INR")
        second = self.add_quote(self.supplier_ids[1], 12, "INR")
        third = self.add_quote(self.supplier_ids[1], 0.2, "USD")
        for response in (first, second, third):
            self.assertEqual(response.status_code, 200, response.text)
        result = self.client.get(self.base + "/quote-comparison/" + self.bom_item_id)
        self.assertEqual(result.status_code, 200, result.text)
        data = result.json()
        self.assertEqual(data["currency_groups"], ["INR", "USD"])
        inr = [x for x in data["comparisons"] if x["currency"] == "INR"]
        self.assertEqual([x["currency_rank"] for x in inr], [1, 2])
        self.assertEqual(inr[0]["extended_unit_cost"], 30)

    def test_purchase_order_issue_partial_receipt_and_completion(self):
        quote = self.add_quote(self.supplier_ids[0], 10).json()
        created = self.client.post(self.base + "/purchase-orders", json={
            "order_number": "PO-001", "quote_ids": [quote["quote_id"]],
            "quantities": {quote["quote_id"]: 6},
        })
        self.assertEqual(created.status_code, 200, created.text)
        order = created.json()
        self.assertEqual(order["status"], "draft")
        order_url = self.base + "/purchase-orders/" + order["purchase_order_id"]
        issued = self.client.post(order_url + "/action", json={"action": "issue"})
        self.assertEqual(issued.status_code, 200, issued.text)
        self.assertEqual(issued.json()["status"], "issued")
        stock = self.client.get(self.supply + "/stock").json()[0]
        self.assertEqual(stock["incoming"], 6)

        line_id = order["lines"][0]["line_id"]
        first = self.client.post(order_url + "/receipts", json={
            "receipt_number": "GRN-001",
            "lines": [{"line_id": line_id, "quantity": 2}],
        })
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(self.client.get(self.base + "/purchase-orders").json()[0]["status"], "partially_received")
        stock = self.client.get(self.supply + "/stock").json()[0]
        self.assertEqual(stock["on_hand"], 2)
        self.assertEqual(stock["incoming"], 4)

        second = self.client.post(order_url + "/receipts", json={
            "receipt_number": "GRN-002",
            "lines": [{"line_id": line_id, "quantity": 4}],
        })
        self.assertEqual(second.status_code, 200, second.text)
        order_after = self.client.get(self.base + "/purchase-orders").json()[0]
        self.assertEqual(order_after["status"], "received")
        stock = self.client.get(self.supply + "/stock").json()[0]
        self.assertEqual(stock["on_hand"], 6)
        self.assertEqual(stock["incoming"], 0)
        self.assertEqual(len(self.client.get(self.base + "/goods-receipts").json()), 2)

    def test_rejects_mixed_supplier_orders_and_over_receipt(self):
        quote_a = self.add_quote(self.supplier_ids[0], 10).json()
        quote_b = self.add_quote(self.supplier_ids[1], 11).json()
        mixed = self.client.post(self.base + "/purchase-orders", json={
            "order_number": "PO-MIX", "quote_ids": [quote_a["quote_id"], quote_b["quote_id"]],
        })
        self.assertEqual(mixed.status_code, 400)
        quote_fx = self.add_quote(self.supplier_ids[0], 0.2, "USD").json()
        mixed_currency = self.client.post(self.base + "/purchase-orders", json={
            "order_number": "PO-FX", "quote_ids": [quote_a["quote_id"], quote_fx["quote_id"]],
        })
        self.assertEqual(mixed_currency.status_code, 400)
        duplicate_line = self.add_quote(self.supplier_ids[0], 9, "INR").json()
        duplicate_item = self.client.post(self.base + "/purchase-orders", json={
            "order_number": "PO-DUP", "quote_ids": [quote_a["quote_id"], duplicate_line["quote_id"]],
        })
        self.assertEqual(duplicate_item.status_code, 400)
        created = self.client.post(self.base + "/purchase-orders", json={
            "order_number": "PO-002", "quote_ids": [quote_a["quote_id"]],
            "quantities": {quote_a["quote_id"]: 4},
        })
        order = created.json()
        order_url = self.base + "/purchase-orders/" + order["purchase_order_id"]
        self.assertEqual(self.client.post(order_url + "/action", json={"action": "issue"}).status_code, 200)
        line_id = order["lines"][0]["line_id"]
        over = self.client.post(order_url + "/receipts", json={
            "receipt_number": "GRN-OVER",
            "lines": [{"line_id": line_id, "quantity": 5}],
        })
        self.assertEqual(over.status_code, 400)
        stock = self.client.get(self.supply + "/stock").json()[0]
        self.assertEqual(stock["on_hand"], 0)
        self.assertEqual(stock["incoming"], 4)

    def test_procurement_workbench_forms_are_present(self):
        page = self.client.get("/tacto")
        self.assertEqual(page.status_code, 200)
        for element_id in ("quote-form", "quote-compare-form", "purchase-order-form",
                           "po-action-form", "goods-receipt-form", "purchase-order-list",
                           "goods-receipt-list", "movement-list"):
            self.assertIn('id="{}"'.format(element_id), page.text)

    def test_cancelled_order_reconciles_incoming_stock(self):
        quote = self.add_quote(self.supplier_ids[0], 10).json()
        created = self.client.post(self.base + "/purchase-orders", json={
            "order_number": "PO-003", "quote_ids": [quote["quote_id"]],
            "quantities": {quote["quote_id"]: 5},
        })
        order = created.json()
        url = self.base + "/purchase-orders/" + order["purchase_order_id"]
        self.client.post(url + "/action", json={"action": "issue"})
        cancelled = self.client.post(url + "/action", json={"action": "cancel"})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["status"], "cancelled")
        self.assertEqual(self.client.get(self.supply + "/stock").json()[0]["incoming"], 0)


if __name__ == "__main__":
    unittest.main()
