"""TACTO-backed local workspace facade for Purple Idiot Studio."""
from pathlib import Path

from ..tacto.supply_chain import TactoSupplyChainStore
from ..tacto.procurement import TactoProcurementStore
from ..tacto import (
    CAPARecord, ChangeImpact, EngineeringChangeOrder, EngineeringChangeRequest,
    NonconformanceReport, Product, ProductRequirement, ProductSpecification, TactoWorkspace,
)
from ..tacto.models import (ArchitectureComponent, BOMItem, ProductSubsystem, VerificationCase, VerificationEvidence, VerificationRun, LifecycleCriterion, LifecycleGate, LifecycleGateReview, ManufacturingAssessment, ManufacturingOperation, WorkInstruction, ToolingRecord, PilotLot, ManufacturingReadinessCriterion, ProductionReadinessReview)


class TactoStudioWorkspace:
    """Local TACTO workspace operations exposed to the Studio interface."""

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        if (self.root_path / "workspace.json").is_file():
            self.workspace = TactoWorkspace.open(self.root_path)
        else:
            self.workspace = TactoWorkspace.create(self.root_path)
        self.supply_chain = TactoSupplyChainStore(self.root_path, self.workspace)
        self.procurement = TactoProcurementStore(self.root_path, self.workspace, self.supply_chain)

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
            "verification_runs": len(product.verification_runs),
            "lifecycle_gates": len(product.lifecycle_gates),
            "lifecycle_gate_reviews": len(product.lifecycle_gate_reviews),
            "manufacturing_assessments": len(product.manufacturing_assessments),
            "manufacturing_operations": len(product.manufacturing_operations),
            "work_instructions": len(product.work_instructions),
            "tooling_records": len(product.tooling_records),
            "pilot_lots": len(product.pilot_lots),
            "production_readiness_reviews": len(product.production_readiness_reviews),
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


    def add_verification_case(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        case = VerificationCase(
            title=payload.get("title", ""), method=payload.get("method", "test"),
            objective=payload.get("objective", ""),
            requirement_ids=tuple(payload.get("requirement_ids", ())),
            subsystem_ids=tuple(payload.get("subsystem_ids", ())),
            component_ids=tuple(payload.get("component_ids", ())),
            bom_item_ids=tuple(payload.get("bom_item_ids", ())),
            procedure_steps=tuple(payload.get("procedure_steps", ())),
            acceptance_criteria=tuple(payload.get("acceptance_criteria", ())),
        )
        product.add_verification_case(case)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_verification_run(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        evidence = tuple(VerificationEvidence(
            label=item.get("label", ""), uri=item.get("uri", ""),
            evidence_type=item.get("evidence_type", "other"),
            checksum_sha256=item.get("checksum_sha256", ""),
        ) for item in payload.get("evidence", ()))
        run = VerificationRun(
            verification_case_id=payload.get("verification_case_id", ""),
            outcome=payload.get("outcome", "not_run"),
            expected_result=payload.get("expected_result", ""),
            actual_result=payload.get("actual_result", ""),
            executed_by=payload.get("executed_by", ""),
            plan_revision=payload.get("plan_revision", product.current_verification_revision),
            environment=payload.get("environment", ""), notes=payload.get("notes", ""),
            evidence=evidence,
        )
        product.add_verification_run(run)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_lifecycle_gate(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        def criteria(key, kind):
            return tuple(LifecycleCriterion(
                description=item.get("description", ""), kind=kind,
                required=item.get("required", True),
            ) for item in payload.get(key, ()))
        gate = LifecycleGate(
            stage=payload.get("stage", ""), title=payload.get("title", ""),
            entry_criteria=criteria("entry_criteria", "entry"),
            exit_criteria=criteria("exit_criteria", "exit"),
            description=payload.get("description", ""),
        )
        product.add_lifecycle_gate(gate)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def review_lifecycle_gate(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        review = LifecycleGateReview(
            gate_id=payload.get("gate_id", ""), decision=payload.get("decision", ""),
            reviewed_by=payload.get("reviewed_by", ""), rationale=payload.get("rationale", ""),
            met_criterion_ids=tuple(payload.get("met_criterion_ids", ())),
            verification_run_ids=tuple(payload.get("verification_run_ids", ())),
            evidence_ids=tuple(payload.get("evidence_ids", ())),
        )
        product.add_lifecycle_gate_review(review)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_manufacturing_assessment(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        record = ManufacturingAssessment(
            discipline=payload.get("discipline", "dfm"),
            title=payload.get("title", ""), finding=payload.get("finding", ""),
            recommendation=payload.get("recommendation", ""),
            severity=payload.get("severity", "medium"),
            disposition=payload.get("disposition", "open"),
            component_ids=tuple(payload.get("component_ids", ())),
            bom_item_ids=tuple(payload.get("bom_item_ids", ())),
        )
        product.add_manufacturing_assessment(record)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_manufacturing_operation(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        record = ManufacturingOperation(
            sequence=payload.get("sequence", 1), name=payload.get("name", ""),
            work_center=payload.get("work_center", ""),
            description=payload.get("description", ""),
            bom_item_ids=tuple(payload.get("bom_item_ids", ())),
        )
        product.add_manufacturing_operation(record)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_work_instruction(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        record = WorkInstruction(
            operation_id=payload.get("operation_id", ""), title=payload.get("title", ""),
            revision=payload.get("revision", 1),
            steps=tuple(payload.get("steps", ())),
            document_uri=payload.get("document_uri", ""),
            status=payload.get("status", "draft"),
        )
        product.add_work_instruction(record)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_tooling_record(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        record = ToolingRecord(
            name=payload.get("name", ""), tooling_type=payload.get("tooling_type", "fixture"),
            identifier=payload.get("identifier", ""), revision=payload.get("revision", ""),
            status=payload.get("status", "planned"),
            external_uri=payload.get("external_uri", ""),
        )
        product.add_tooling_record(record)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_pilot_lot(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        record = PilotLot(
            lot_number=payload.get("lot_number", ""), quantity=payload.get("quantity", 1),
            product_revision=payload.get("product_revision", product.current_revision),
            bom_revision=payload.get("bom_revision", product.current_bom_revision),
            status=payload.get("status", "planned"),
            outcome=payload.get("outcome", ""), notes=payload.get("notes", ""),
        )
        product.add_pilot_lot(record)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def add_production_readiness_review(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        criteria = tuple(ManufacturingReadinessCriterion(
            description=item.get("description", ""), required=item.get("required", True),
        ) for item in payload.get("criteria", ()))
        requested_met = set(payload.get("met_criterion_ids", ()))
        requested_met_descriptions = set(payload.get("met_criteria", ()))
        met_ids = tuple(item.criterion_id for item, source in zip(criteria, payload.get("criteria", ()))
                        if source.get("met") is True or source.get("description", "") in requested_met_descriptions)
        met_ids = tuple(dict.fromkeys(met_ids + tuple(requested_met)))
        record = ProductionReadinessReview(
            decision=payload.get("decision", ""), reviewed_by=payload.get("reviewed_by", ""),
            rationale=payload.get("rationale", ""), criteria=criteria,
            met_criterion_ids=met_ids,
            assessment_ids=tuple(payload.get("assessment_ids", ())),
            pilot_lot_ids=tuple(payload.get("pilot_lot_ids", ())),
            tooling_ids=tuple(payload.get("tooling_ids", ())),
        )
        product.add_production_readiness_review(record)
        self.workspace.save_product(product)
        return self.get_product(product_id)


    def add_specification(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        specification = ProductSpecification(
            key=payload.get("key", ""), value=payload.get("value", ""),
            unit=payload.get("unit", ""), category=payload.get("category", "general"),
            notes=payload.get("notes", ""),
        )
        product.add_specification(specification)
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def update_product_details(self, product_id, payload):
        product = self.workspace.load_product(product_id)
        product.update_details(
            change_summary=payload.get("change_summary", ""),
            name=payload.get("name"), description=payload.get("description"),
            family=payload.get("family"), status=payload.get("status"),
        )
        self.workspace.save_product(product)
        return self.get_product(product_id)

    def contacts(self):
        return self.supply_chain.contacts()

    def add_contact(self, payload):
        return self.supply_chain.add_contact(payload)

    def supplier_links(self, product_id):
        return self.supply_chain.supplier_links(product_id)

    def add_supplier_link(self, product_id, payload):
        return self.supply_chain.add_supplier_link(product_id, payload)

    def stock_report(self, product_id):
        return self.supply_chain.stock_report(product_id)

    def stock_movements(self, product_id):
        return self.supply_chain.movement_history(product_id)

    def add_stock_movement(self, product_id, payload):
        return self.supply_chain.add_movement(product_id, payload)

    def supplier_quotes(self, product_id, bom_item_id=None):
        return self.procurement.quotes(product_id, bom_item_id)

    def compare_supplier_quotes(self, product_id, bom_item_id):
        return self.procurement.compare_quotes(product_id, bom_item_id)

    def add_supplier_quote(self, product_id, payload):
        return self.procurement.add_quote(product_id, payload)

    def purchase_orders(self, product_id):
        return self.procurement.purchase_orders(product_id)

    def create_purchase_order(self, product_id, payload):
        return self.procurement.create_purchase_order(product_id, payload)

    def update_purchase_order(self, product_id, order_id, payload):
        return self.procurement.update_purchase_order(product_id, order_id, payload)

    def receive_goods(self, product_id, order_id, payload):
        return self.procurement.receive_goods(product_id, order_id, payload)

    def goods_receipts(self, product_id):
        return self.procurement.goods_receipts(product_id)
