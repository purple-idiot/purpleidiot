"""Supplier quotation, purchase-order and goods-receipt workflows for TACTO.

Records are workspace-local JSON snapshots. This is not an accounting system or
a live supplier integration. Inventory effects are posted to the stock ledger.
"""
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _text(value, name, required=False):
    if not isinstance(value, str):
        raise TypeError("{} must be a string".format(name))
    value = value.strip()
    if required and not value:
        raise ValueError("{} must not be empty".format(name))
    return value


def _id(value, name):
    if not isinstance(value, str) or len(value) != 32 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("{} must be a 32-character lowercase hexadecimal ID".format(name))
    return value


def _positive(value, name, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("{} must be a number".format(name))
    if not math.isfinite(float(value)) or (value < 0 if allow_zero else value <= 0):
        raise ValueError("{} must be finite and {}".format(name, "non-negative" if allow_zero else "greater than zero"))
    return value


def _atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
        dir=str(path.parent), prefix="." + path.name + ".", suffix=".tmp", delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(temporary), str(path))
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


class TactoProcurementStore:
    """Append-only quote and receipt records plus a controlled PO state machine."""

    def __init__(self, root_path, product_workspace, supply_chain):
        self.root_path = Path(root_path).expanduser().resolve() / "procurement"
        self.quotes_path = self.root_path / "supplier-quotes.json"
        self.orders_path = self.root_path / "purchase-orders.json"
        self.receipts_path = self.root_path / "goods-receipts.json"
        self.product_workspace = product_workspace
        self.supply_chain = supply_chain
        self.root_path.mkdir(parents=True, exist_ok=True)
        for path in (self.quotes_path, self.orders_path, self.receipts_path):
            if not path.exists():
                _atomic_json(path, [])

    @staticmethod
    def _read(path):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("invalid TACTO procurement data: {}".format(path.name)) from exc
        if not isinstance(value, list):
            raise ValueError("invalid TACTO procurement collection: {}".format(path.name))
        return value

    def _product_item(self, product_id, bom_item_id):
        product = self.product_workspace.load_product(_id(product_id, "product_id"))
        item = next((x for x in product.bom_items if x.bom_item_id == _id(bom_item_id, "bom_item_id")), None)
        if item is None:
            raise ValueError("procurement record references an unknown BOM item")
        return product, item

    def add_quote(self, product_id, payload):
        product, item = self._product_item(product_id, payload.get("bom_item_id", ""))
        contact_id = _id(payload.get("contact_id", ""), "contact_id")
        contact = next((x for x in self.supply_chain.contacts() if x["contact_id"] == contact_id), None)
        if contact is None or contact["contact_type"] not in {"supplier", "manufacturer", "distributor"}:
            raise ValueError("quote supplier must be an existing supplier, manufacturer or distributor contact")
        price = _positive(payload.get("unit_price"), "unit_price", allow_zero=True)
        currency = _text(payload.get("currency", ""), "currency", True)
        if len(currency) != 3 or not currency.isalpha() or currency.upper() != currency:
            raise ValueError("currency must be a three-letter uppercase code")
        lead = payload.get("lead_time_days")
        if lead is not None and (isinstance(lead, bool) or not isinstance(lead, int) or lead < 0):
            raise ValueError("lead_time_days must be a non-negative integer")
        minimum = _positive(payload.get("minimum_order_quantity", 1), "minimum_order_quantity")
        record = {
            "quote_id": uuid4().hex, "product_id": product.product_id,
            "bom_item_id": item.bom_item_id, "contact_id": contact_id,
            "supplier_company": contact["company_name"], "supplier_contact": contact["contact_name"],
            "supplier_part_number": _text(payload.get("supplier_part_number", ""), "supplier_part_number"),
            "unit_price": price, "currency": currency, "lead_time_days": lead,
            "minimum_order_quantity": minimum,
            "quote_reference": _text(payload.get("quote_reference", ""), "quote_reference"),
            "valid_until": _text(payload.get("valid_until", ""), "valid_until"),
            "notes": _text(payload.get("notes", ""), "notes"),
            "status": "active", "created_at": _now(),
        }
        records = self._read(self.quotes_path)
        records.append(record)
        _atomic_json(self.quotes_path, records)
        return record

    def quotes(self, product_id, bom_item_id=None):
        product = self.product_workspace.load_product(_id(product_id, "product_id"))
        if bom_item_id is not None:
            self._product_item(product_id, bom_item_id)
        contacts = {x["contact_id"]: x for x in self.supply_chain.contacts()}
        result = []
        for raw in self._read(self.quotes_path):
            if raw["product_id"] != product.product_id or (bom_item_id and raw["bom_item_id"] != bom_item_id):
                continue
            result.append(dict(raw, supplier=contacts.get(raw["contact_id"], {})))
        return result

    def compare_quotes(self, product_id, bom_item_id):
        product, item = self._product_item(product_id, bom_item_id)
        quotes = self.quotes(product_id, bom_item_id)
        # Prices in different currencies are deliberately never ranked together.
        groups = {}
        for quote in quotes:
            if quote["status"] != "active":
                continue
            groups.setdefault(quote["currency"], []).append(quote)
        comparisons = []
        for currency, offers in sorted(groups.items()):
            ordered = sorted(offers, key=lambda x: (float(x["unit_price"]), x["lead_time_days"] if x["lead_time_days"] is not None else 10 ** 9, x["created_at"]))
            for rank, offer in enumerate(ordered, 1):
                comparisons.append(dict(offer, currency_rank=rank,
                    extended_unit_cost=float(offer["unit_price"]) * float(item.quantity)))
        return {"bom_item_id": item.bom_item_id, "required_per_product": item.quantity,
                "unit": item.unit, "comparisons": comparisons,
                "currency_groups": sorted(groups)}

    def purchase_orders(self, product_id):
        self.product_workspace.load_product(_id(product_id, "product_id"))
        return [x for x in self._read(self.orders_path) if x["product_id"] == product_id]

    def create_purchase_order(self, product_id, payload):
        product = self.product_workspace.load_product(_id(product_id, "product_id"))
        quote_ids = payload.get("quote_ids", ())
        if isinstance(quote_ids, (str, bytes)) or not quote_ids:
            raise ValueError("quote_ids must contain at least one supplier quote")
        if len(quote_ids) != len(set(quote_ids)):
            raise ValueError("duplicate supplier quote")
        quotes = {x["quote_id"]: x for x in self._read(self.quotes_path)}
        selected = []
        for quote_id in quote_ids:
            quote = quotes.get(_id(quote_id, "quote_id"))
            if quote is None or quote["product_id"] != product.product_id:
                raise ValueError("purchase order quote must belong to this product")
            if quote["status"] != "active":
                raise ValueError("purchase order can only use active supplier quotes")
            selected.append(quote)
        supplier_ids = {x["contact_id"] for x in selected}
        currencies = {x["currency"] for x in selected}
        if len(supplier_ids) != 1 or len(currencies) != 1:
            raise ValueError("one purchase order must use one supplier and one currency")
        selected_items = [x["bom_item_id"] for x in selected]
        if len(selected_items) != len(set(selected_items)):
            raise ValueError("a purchase order may contain only one quote per BOM item")
        quantity_map = payload.get("quantities", {})
        lines = []
        for quote in selected:
            item = next((x for x in product.bom_items if x.bom_item_id == quote["bom_item_id"]), None)
            if item is None:
                raise ValueError("purchase order quote references a removed BOM item")
            quantity = _positive(quantity_map.get(quote["quote_id"], item.quantity), "quantity")
            if quantity < quote["minimum_order_quantity"]:
                raise ValueError("purchase quantity is below the supplier minimum order quantity")
            lines.append({
                "line_id": uuid4().hex, "quote_id": quote["quote_id"],
                "bom_item_id": item.bom_item_id, "description": next(
                    (x.name for x in product.architecture_components if x.component_id == item.component_id), "BOM item"),
                "supplier_part_number": quote["supplier_part_number"],
                "quantity": quantity, "unit": item.unit,
                "unit_price": quote["unit_price"], "currency": quote["currency"],
                "received_quantity": 0,
            })
        orders = self._read(self.orders_path)
        order_number = _text(payload.get("order_number", ""), "order_number", True)
        if any(x["order_number"].casefold() == order_number.casefold() for x in orders):
            raise ValueError("purchase order number already exists")
        order = {
            "purchase_order_id": uuid4().hex, "product_id": product.product_id,
            "order_number": order_number, "supplier_contact_id": selected[0]["contact_id"],
            "supplier_company": selected[0]["supplier_company"], "currency": selected[0]["currency"],
            "status": "draft", "lines": lines, "notes": _text(payload.get("notes", ""), "notes"),
            "created_at": _now(), "updated_at": _now(), "issued_at": "",
            "cancelled_at": "",
        }
        orders.append(order)
        _atomic_json(self.orders_path, orders)
        return order

    def update_purchase_order(self, product_id, order_id, payload):
        product = self.product_workspace.load_product(_id(product_id, "product_id"))
        order_id = _id(order_id, "purchase_order_id")
        orders = self._read(self.orders_path)
        order = next((x for x in orders if x["purchase_order_id"] == order_id and x["product_id"] == product.product_id), None)
        if order is None:
            raise ValueError("purchase order not found")
        action = payload.get("action")
        if action == "issue":
            if order["status"] != "draft":
                raise ValueError("only draft purchase orders can be issued")
            for line in order["lines"]:
                self.supply_chain.add_movement(product_id, {
                    "bom_item_id": line["bom_item_id"], "movement_type": "incoming",
                    "quantity": line["quantity"], "unit": line["unit"],
                    "reference": order["order_number"], "notes": "Open purchase order",
                })
            order["status"] = "issued"
            order["issued_at"] = _now()
        elif action == "cancel":
            if order["status"] not in {"draft", "issued", "partially_received"}:
                raise ValueError("purchase order cannot be cancelled in its current state")
            if order["status"] != "draft":
                for line in order["lines"]:
                    outstanding = float(line["quantity"]) - float(line["received_quantity"])
                    if outstanding > 0:
                        self.supply_chain.add_movement(product_id, {
                            "bom_item_id": line["bom_item_id"], "movement_type": "incoming_cancelled",
                            "quantity": outstanding, "unit": line["unit"],
                            "reference": order["order_number"], "notes": "Purchase order cancelled",
                        })
            order["status"] = "cancelled"
            order["cancelled_at"] = _now()
        else:
            raise ValueError("unsupported purchase-order action")
        order["updated_at"] = _now()
        _atomic_json(self.orders_path, orders)
        return order

    def receive_goods(self, product_id, order_id, payload):
        product = self.product_workspace.load_product(_id(product_id, "product_id"))
        order_id = _id(order_id, "purchase_order_id")
        orders = self._read(self.orders_path)
        order = next((x for x in orders if x["purchase_order_id"] == order_id and x["product_id"] == product.product_id), None)
        if order is None:
            raise ValueError("purchase order not found")
        if order["status"] not in {"issued", "partially_received"}:
            raise ValueError("goods can only be received against an issued purchase order")
        receipt_number = _text(payload.get("receipt_number", ""), "receipt_number", True)
        receipts = self._read(self.receipts_path)
        if any(x["receipt_number"].casefold() == receipt_number.casefold() for x in receipts):
            raise ValueError("goods receipt number already exists")
        requested = payload.get("lines", ())
        if not requested:
            raise ValueError("goods receipt must contain at least one line")
        receipt_lines = []
        requested_line_ids = [request.get("line_id") for request in requested]
        if len(requested_line_ids) != len(set(requested_line_ids)):
            raise ValueError("goods receipt contains a duplicate purchase-order line")
        for request in requested:
            line_id = _id(request.get("line_id", ""), "purchase_order_line_id")
            line = next((x for x in order["lines"] if x["line_id"] == line_id), None)
            if line is None:
                raise ValueError("goods receipt references an unknown purchase-order line")
            quantity = _positive(request.get("quantity"), "received quantity")
            outstanding = float(line["quantity"]) - float(line["received_quantity"])
            if quantity > outstanding:
                raise ValueError("received quantity exceeds purchase-order outstanding quantity")
            receipt_lines.append((line, quantity))
        # Validate every line before posting any stock movement.
        receipt = {
            "goods_receipt_id": uuid4().hex, "product_id": product.product_id,
            "purchase_order_id": order_id, "receipt_number": receipt_number,
            "supplier_company": order["supplier_company"],
            "lines": [{"line_id": line["line_id"], "bom_item_id": line["bom_item_id"],
                       "quantity": quantity, "unit": line["unit"]} for line, quantity in receipt_lines],
            "notes": _text(payload.get("notes", ""), "notes"), "received_at": _now(),
        }
        for line, quantity in receipt_lines:
            self.supply_chain.add_movement(product_id, {
                "bom_item_id": line["bom_item_id"], "movement_type": "receipt",
                "quantity": quantity, "unit": line["unit"],
                "reference": receipt_number, "notes": "Goods received against {}".format(order["order_number"]),
            })
            self.supply_chain.add_movement(product_id, {
                "bom_item_id": line["bom_item_id"], "movement_type": "incoming_received",
                "quantity": quantity, "unit": line["unit"],
                "reference": order["order_number"], "notes": "Purchase order quantity received",
            })
            line["received_quantity"] = float(line["received_quantity"]) + float(quantity)
        complete = all(float(x["received_quantity"]) >= float(x["quantity"]) for x in order["lines"])
        order["status"] = "received" if complete else "partially_received"
        order["updated_at"] = _now()
        receipts.append(receipt)
        _atomic_json(self.orders_path, orders)
        _atomic_json(self.receipts_path, receipts)
        return receipt

    def goods_receipts(self, product_id):
        self.product_workspace.load_product(_id(product_id, "product_id"))
        return [x for x in self._read(self.receipts_path) if x["product_id"] == product_id]
