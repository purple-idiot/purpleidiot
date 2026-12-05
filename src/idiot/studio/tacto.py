"""TACTO-backed local workspace facade for Purple Idiot Studio."""
from pathlib import Path

from ..tacto import (
    CAPARecord, ChangeImpact, EngineeringChangeOrder, EngineeringChangeRequest,
    NonconformanceReport, Product, ProductRequirement, TactoWorkspace,
)
from ..tacto.models import ArchitectureComponent, BOMItem, ProductSubsystem


class TactoStudioWorkspace:
    """Local TACTO workspace operations exposed to the Studio interface."""

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        if (self.root_path / "workspace.json").is_file():
            self.workspace = TactoWorkspace.open(self.root_path)
        else:
            self.workspace = TactoWorkspace.create(self.root_path)

    def products(self):
        return [self.summary(product) for product in self.workspace.list_products()]

    @staticmethod
    def summary(product):
        return {
            "product_id": product.product_id, "name": product.name,
            "product_type": product.product_type, "status": product.status,
            "family": product.family, "current_revision": product.current_revision,
            "current_bom_revision": product.current_bom_revision,
            "requirements": len(product.requirements),
            "components": len(product.architecture_components),
            "bom_items": len(product.bom_items),
            "verification_cases": len(product.verification_cases),
            "ncrs": len(product.nonconformance_reports),
            "capas": len(product.capa_records),
            "change_requests": len(product.change_requests),
            "change_orders": len(product.change_orders),
        }

    def get_product(self, product_id):
        product = self.workspace.load_product(product_id)
        data = product.to_dict()
        data["current_revision"] = product.current_revision
        data["current_bom_revision"] = product.current_bom_revision
        return data

    def create_product(self, payload):
        product = Product(
            name=payload.get("name", ""),
            product_type=payload.get("product_type", "other"),
            description=payload.get("description", ""),
            family=payload.get("family", ""),
        )
        self.workspace.save_product(product)
        return self.get_product(product.product_id)

    def add_requirement(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        requirement = ProductRequirement(
            title=payload.get("title", ""), statement=payload.get("statement", ""),
            category=payload.get("category", "functional"),
            priority=payload.get("priority", "medium"),
            verification_method=payload.get("verification_method", "not_set"),
            source=payload.get("source", ""),
        )
        product.add_requirement(requirement)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_ncr(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        report = NonconformanceReport(
            title=payload.get("title", ""), description=payload.get("description", ""),
            severity=payload.get("severity", "medium"), source=payload.get("source", "inspection"),
            requirement_ids=tuple(payload.get("requirement_ids", ())),
            component_ids=tuple(payload.get("component_ids", ())),
            bom_item_ids=tuple(payload.get("bom_item_ids", ())),
            containment_action=payload.get("containment_action", ""),
            resolution=payload.get("resolution", ""), owner=payload.get("owner", ""),
        )
        product.add_nonconformance_report(report)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_capa(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        capa = CAPARecord(
            title=payload.get("title", ""), ncr_ids=tuple(payload.get("ncr_ids", ())),
            root_cause=payload.get("root_cause", ""),
            corrective_action=payload.get("corrective_action", ""),
            preventive_action=payload.get("preventive_action", ""),
            owner=payload.get("owner", ""), status=payload.get("status", "open"),
            effectiveness_check=payload.get("effectiveness_check", ""),
        )
        product.add_capa_record(capa)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_change_request(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        impacts = tuple(ChangeImpact.from_dict(item) for item in payload.get("impact_analysis", ()))
        request = EngineeringChangeRequest(
            title=payload.get("title", ""), reason=payload.get("reason", ""),
            requested_by=payload.get("requested_by", ""), impact_analysis=impacts,
            requirement_ids=tuple(payload.get("requirement_ids", ())),
            component_ids=tuple(payload.get("component_ids", ())),
            bom_item_ids=tuple(payload.get("bom_item_ids", ())),
            verification_case_ids=tuple(payload.get("verification_case_ids", ())),
            manufacturing_operation_ids=tuple(payload.get("manufacturing_operation_ids", ())),
        )
        product.add_change_request(request)
        self.workspace.save_product(product)
        return self.get_product(product_id)


    def decide_change_request(self, product_id, request_id, payload):
        product = self.workspace.load_product(product_id)
        product.decide_change_request(
            request_id, payload.get("decision", ""), payload.get("decided_by", ""),
            payload.get("rationale", ""),
        )
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_change_order(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        order = EngineeringChangeOrder(
            request_id=payload.get("request_id", ""),
            implementation_summary=payload.get("implementation_summary", ""),
            implemented_by=payload.get("implemented_by", ""),
            status=payload.get("status", "planned"),
            verification_run_ids=tuple(payload.get("verification_run_ids", ())),
        )
        product.add_change_order(order)
        self.workspace.save_product(product)
        return self.get_product(product_id)


    def add_subsystem(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        subsystem = ProductSubsystem(
            name=payload.get("name", ""), category=payload.get("category", "other"),
            description=payload.get("description", ""),
            requirement_ids=tuple(payload.get("requirement_ids", ())),
        )
        product.add_subsystem(subsystem)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_architecture_component(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        component = ArchitectureComponent(
            name=payload.get("name", ""),
            discipline=payload.get("discipline", "hardware"),
            component_type=payload.get("component_type", ""),
            subsystem_id=payload.get("subsystem_id", ""),
            description=payload.get("description", ""),
            manufacturer=payload.get("manufacturer", ""),
            part_number=payload.get("part_number", ""),
            version=payload.get("version", ""),
            interfaces=tuple(payload.get("interfaces", ())),
            requirement_ids=tuple(payload.get("requirement_ids", ())),
            attributes=payload.get("attributes", {}),
        )
        product.add_architecture_component(component)
        self.workspace.save_product(product)
        return self.get_product(product_id)


    def add_bom_item(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        item = BOMItem(
            component_id=payload.get("component_id", ""),
            quantity=payload.get("quantity", 1),
            unit=payload.get("unit", "each"),
            supplier_sources=tuple(payload.get("supplier_sources", ())),
            alternate_item_ids=tuple(payload.get("alternate_item_ids", ())),
            reference_designators=tuple(payload.get("reference_designators", ())),
            notes=payload.get("notes", ""),
            lifecycle_status=payload.get("lifecycle_status", "active"),
        )
        product.add_bom_item(item)
        self.workspace.save_product(product)
        return self.get_product(product_id)
