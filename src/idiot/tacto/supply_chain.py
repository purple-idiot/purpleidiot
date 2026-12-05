"""Developer CRM, BOM sourcing and inventory ledger for TACTO.

The store is local-workspace scoped. Stock balances are projections of the
append-only movement ledger; they are never independently overwritten.
"""
import json
import math
import os
import tempfile
from dataclasses import dataclass, field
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


@dataclass
class CRMContact:
    company_name: str
    contact_name: str
    contact_type: str = "supplier"
    email: str = ""
    phone: str = ""
    website: str = ""
    address: str = ""
    notes: str = ""
    owner: str = "local"
    contact_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.contact_id = _id(self.contact_id, "contact_id")
        for name in ("company_name", "contact_name"):
            setattr(self, name, _text(getattr(self, name), name, True))
        for name in ("email", "phone", "website", "address", "notes", "owner"):
            setattr(self, name, _text(getattr(self, name), name, name == "owner"))
        if self.contact_type not in {"supplier", "manufacturer", "distributor", "customer", "service_provider", "other"}:
            raise ValueError("unsupported contact_type")
        if self.email and ("@" not in self.email or self.email.startswith("@") or self.email.endswith("@")):
            raise ValueError("email must be a valid address")
        if self.website and not self.website.startswith(("https://", "http://")):
            raise ValueError("website must use http or https")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class BOMSupplierLink:
    product_id: str
    bom_item_id: str
    contact_id: str
    supplier_part_number: str = ""
    quoted_unit_cost: object = None
    currency: str = ""
    lead_time_days: object = None
    notes: str = ""
    link_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        for name in ("product_id", "bom_item_id", "contact_id", "link_id"):
            setattr(self, name, _id(getattr(self, name), name))
        self.supplier_part_number = _text(self.supplier_part_number, "supplier_part_number")
        self.notes = _text(self.notes, "notes")
        if self.quoted_unit_cost is not None:
            if isinstance(self.quoted_unit_cost, bool) or not isinstance(self.quoted_unit_cost, (int, float)):
                raise TypeError("quoted_unit_cost must be a non-negative number")
            if not math.isfinite(float(self.quoted_unit_cost)) or self.quoted_unit_cost < 0:
                raise ValueError("quoted_unit_cost must be finite and non-negative")
            if not isinstance(self.currency, str) or len(self.currency) != 3 or self.currency.upper() != self.currency or not self.currency.isalpha():
                raise ValueError("currency must be a three-letter uppercase code")
        elif self.currency:
            raise ValueError("currency requires quoted_unit_cost")
        if self.lead_time_days is not None and (isinstance(self.lead_time_days, bool) or not isinstance(self.lead_time_days, int) or self.lead_time_days < 0):
            raise ValueError("lead_time_days must be a non-negative integer")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class StockMovement:
    product_id: str
    bom_item_id: str
    movement_type: str
    quantity: object
    unit: str = "each"
    warehouse: str = "Main"
    reference: str = ""
    notes: str = ""
    movement_id: str = field(default_factory=lambda: uuid4().hex)
    recorded_at: str = field(default_factory=_now)

    def __post_init__(self):
        for name in ("product_id", "bom_item_id", "movement_id"):
            setattr(self, name, _id(getattr(self, name), name))
        if self.movement_type not in {"receipt", "issue", "reserve", "release", "adjustment", "incoming", "incoming_received", "incoming_cancelled"}:
            raise ValueError("unsupported movement_type")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, (int, float)):
            raise TypeError("quantity must be a number")
        if not math.isfinite(float(self.quantity)) or self.quantity == 0:
            raise ValueError("quantity must be finite and non-zero")
        if self.movement_type == "adjustment":
            pass
        elif self.quantity < 0:
            raise ValueError("movement quantity must be positive")
        self.unit = _text(self.unit, "unit", True)
        self.warehouse = _text(self.warehouse, "warehouse", True)
        self.reference = _text(self.reference, "reference")
        self.notes = _text(self.notes, "notes")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


class TactoSupplyChainStore:
    """Workspace-local contacts, BOM supplier links and append-only stock ledger."""

    def __init__(self, root_path, product_workspace):
        self.root_path = Path(root_path).expanduser().resolve() / "supply-chain"
        self.contacts_path = self.root_path / "contacts.json"
        self.links_path = self.root_path / "bom-supplier-links.json"
        self.movements_path = self.root_path / "stock-movements.json"
        self.product_workspace = product_workspace
        self.root_path.mkdir(parents=True, exist_ok=True)
        for path in (self.contacts_path, self.links_path, self.movements_path):
            if not path.exists():
                _atomic_json(path, [])

    @staticmethod
    def _read(path):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("invalid TACTO supply-chain data: {}".format(path.name)) from exc
        if not isinstance(value, list):
            raise ValueError("invalid TACTO supply-chain collection: {}".format(path.name))
        return value

    def contacts(self):
        return [CRMContact.from_dict(x).to_dict() for x in self._read(self.contacts_path)]

    def add_contact(self, payload):
        record = CRMContact(
            company_name=payload.get("company_name", ""),
            contact_name=payload.get("contact_name", ""),
            contact_type=payload.get("contact_type", "supplier"),
            email=payload.get("email", ""), phone=payload.get("phone", ""),
            website=payload.get("website", ""), address=payload.get("address", ""),
            notes=payload.get("notes", ""), owner=payload.get("owner", "local"),
        )
        records = self._read(self.contacts_path)
        duplicate = any(x.get("company_name", "").casefold() == record.company_name.casefold()
            and x.get("contact_name", "").casefold() == record.contact_name.casefold()
            and x.get("owner", "local") == record.owner for x in records)
        if duplicate:
            raise ValueError("this developer already has that company contact")
        records.append(record.to_dict())
        _atomic_json(self.contacts_path, records)
        return record.to_dict()

    def supplier_links(self, product_id):
        product = self.product_workspace.load_product(product_id)
        item_ids = {x.bom_item_id for x in product.bom_items}
        contacts = {x["contact_id"]: x for x in self.contacts()}
        links = [BOMSupplierLink.from_dict(x).to_dict() for x in self._read(self.links_path)]
        return [dict(x, supplier=contacts.get(x["contact_id"], {}))
            for x in links if x["product_id"] == product_id and x["bom_item_id"] in item_ids]

    def add_supplier_link(self, product_id, payload):
        product = self.product_workspace.load_product(product_id)
        bom_item_id = _id(payload.get("bom_item_id", ""), "bom_item_id")
        if not any(x.bom_item_id == bom_item_id for x in product.bom_items):
            raise ValueError("supplier link references an unknown BOM item")
        contact_id = _id(payload.get("contact_id", ""), "contact_id")
        contacts = {x["contact_id"]: x for x in self.contacts()}
        if contact_id not in contacts:
            raise ValueError("supplier link references an unknown contact")
        if contacts[contact_id]["contact_type"] not in {"supplier", "manufacturer", "distributor"}:
            raise ValueError("BOM supplier must be a supplier, manufacturer or distributor contact")
        record = BOMSupplierLink(
            product_id=product_id, bom_item_id=bom_item_id, contact_id=contact_id,
            supplier_part_number=payload.get("supplier_part_number", ""),
            quoted_unit_cost=payload.get("quoted_unit_cost"),
            currency=payload.get("currency", ""),
            lead_time_days=payload.get("lead_time_days"),
            notes=payload.get("notes", ""),
        )
        records = self._read(self.links_path)
        if any(x["product_id"] == product_id and x["bom_item_id"] == bom_item_id
               and x["contact_id"] == contact_id for x in records):
            raise ValueError("supplier is already linked to this BOM item")
        records.append(record.to_dict())
        _atomic_json(self.links_path, records)
        return record.to_dict()

    def add_movement(self, product_id, payload):
        product = self.product_workspace.load_product(product_id)
        bom_item_id = _id(payload.get("bom_item_id", ""), "bom_item_id")
        item = next((x for x in product.bom_items if x.bom_item_id == bom_item_id), None)
        if item is None:
            raise ValueError("stock movement references an unknown BOM item")
        movement_unit = payload.get("unit", item.unit)
        if movement_unit != item.unit:
            raise ValueError("stock movement unit must match the BOM item unit")
        record = StockMovement(
            product_id=product_id, bom_item_id=bom_item_id,
            movement_type=payload.get("movement_type", ""),
            quantity=payload.get("quantity"), unit=payload.get("unit", item.unit),
            warehouse=payload.get("warehouse", "Main"),
            reference=payload.get("reference", ""), notes=payload.get("notes", ""),
        )
        balance = self._balance(product_id, bom_item_id, record.warehouse)
        kind, quantity = record.movement_type, float(record.quantity)
        on_hand, reserved = balance["on_hand"], balance["reserved"]
        if kind == "issue" and quantity > on_hand - reserved:
            raise ValueError("issue exceeds available stock")
        if kind == "release" and quantity > reserved:
            raise ValueError("release exceeds reserved stock")
        if kind in {"incoming_received", "incoming_cancelled"} and quantity > balance["incoming"]:
            raise ValueError("incoming reduction exceeds open incoming quantity")
        if kind == "adjustment" and on_hand + quantity < reserved:
            raise ValueError("adjustment would make on-hand stock lower than reserved stock")
        records = self._read(self.movements_path)
        records.append(record.to_dict())
        _atomic_json(self.movements_path, records)
        return record.to_dict()

    def _balance(self, product_id, bom_item_id, warehouse=None):
        on_hand = reserved = incoming = 0.0
        for raw in self._read(self.movements_path):
            move = StockMovement.from_dict(raw)
            if move.product_id != product_id or move.bom_item_id != bom_item_id:
                continue
            if warehouse is not None and move.warehouse != warehouse:
                continue
            q = float(move.quantity)
            if move.movement_type == "receipt":
                on_hand += q
            elif move.movement_type == "issue":
                on_hand -= q
            elif move.movement_type == "adjustment":
                on_hand += q
            elif move.movement_type == "reserve":
                reserved += q
            elif move.movement_type == "release":
                reserved -= q
            elif move.movement_type == "incoming":
                incoming += q
            elif move.movement_type in {"incoming_received", "incoming_cancelled"}:
                incoming -= q
        return {"on_hand": on_hand, "reserved": reserved,
                "available": on_hand - reserved, "incoming": incoming}

    def stock_report(self, product_id):
        product = self.product_workspace.load_product(product_id)
        components = {x.component_id: x for x in product.architecture_components}
        report = []
        for item in product.bom_items:
            warehouses = sorted({x["warehouse"] for x in self._read(self.movements_path)
                if x["product_id"] == product_id and x["bom_item_id"] == item.bom_item_id})
            if not warehouses:
                warehouses = ["Main"]
            for warehouse in warehouses:
                balance = self._balance(product_id, item.bom_item_id, warehouse)
                report.append({
                    "bom_item_id": item.bom_item_id,
                    "component_id": item.component_id,
                    "component_name": components[item.component_id].name,
                    "part_number": components[item.component_id].part_number,
                    "required_per_product": item.quantity, "unit": item.unit,
                    "shortage_for_one_build": max(0.0, float(item.quantity) - balance["available"]),
                    "warehouse": warehouse, **balance,
                })
        return report

    def movement_history(self, product_id):
        self.product_workspace.load_product(product_id)
        return [StockMovement.from_dict(x).to_dict() for x in self._read(self.movements_path)
            if x["product_id"] == product_id]
