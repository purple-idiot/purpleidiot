"""Application-facing TACTO product-definition service."""
from .models import (ArchitectureComponent, BOMItem, BOMSupplier, CAPARecord, ChangeImpact, EngineeringChangeOrder, EngineeringChangeRequest, ManufacturingAssessment, ManufacturingOperation, NonconformanceReport, WorkInstruction, ToolingRecord, PilotLot, ManufacturingReadinessCriterion, ProductionReadinessReview, Product, ProductRequirement, ProductSpecification, ProductSubsystem, VerificationCase, VerificationEvidence, VerificationRun)
from .workspace import TactoWorkspace


class TactoService:
    """Runtime-bound facade for TACTO product-definition workflows."""
    def __init__(self):
        self._runtime = None

    @property
    def runtime(self):
        return self._runtime

    @property
    def initialized(self):
        return self._runtime is not None

    def bind_runtime(self, runtime):
        if runtime is None:
            raise TypeError("runtime must not be None")
        if self._runtime is not None and self._runtime is not runtime:
            raise RuntimeError("TACTO service is already bound to another runtime")
        self._runtime = runtime
        return self

    def unbind_runtime(self):
        self._runtime = None
        return self

    @staticmethod
    def create_product(name, product_type, *, description="", family=""):
        return Product(name=name, product_type=product_type, description=description, family=family)

    @staticmethod
    def create_requirement(title, statement, *, category="functional", priority="medium",
                           status="proposed", verification_method="not_set", source=""):
        return ProductRequirement(title=title, statement=statement, category=category,
            priority=priority, status=status, verification_method=verification_method, source=source)

    @staticmethod
    def create_specification(key, value, *, unit="", category="general", notes=""):
        return ProductSpecification(key=key, value=value, unit=unit, category=category, notes=notes)

    @staticmethod
    def create_subsystem(name, category, *, description="", requirement_ids=()):
        return ProductSubsystem(name=name, category=category, description=description, requirement_ids=tuple(requirement_ids))

    @staticmethod
    def create_architecture_component(name, discipline, component_type, subsystem_id, *, description="", manufacturer="", part_number="", version="", interfaces=(), requirement_ids=(), attributes=None):
        return ArchitectureComponent(name=name, discipline=discipline, component_type=component_type, subsystem_id=subsystem_id, description=description, manufacturer=manufacturer, part_number=part_number, version=version, interfaces=tuple(interfaces), requirement_ids=tuple(requirement_ids), attributes={} if attributes is None else attributes)

    @staticmethod
    def create_bom_supplier(name, *, supplier_part_number="", lifecycle_status="active", unit_cost=None, currency="", lead_time_days=None, notes=""):
        return BOMSupplier(name=name, supplier_part_number=supplier_part_number, lifecycle_status=lifecycle_status, unit_cost=unit_cost, currency=currency, lead_time_days=lead_time_days, notes=notes)

    @staticmethod
    def create_bom_item(component_id, *, quantity=1, unit="each", supplier_sources=(), alternate_item_ids=(), reference_designators=(), notes="", lifecycle_status="active"):
        return BOMItem(component_id=component_id, quantity=quantity, unit=unit, supplier_sources=tuple(supplier_sources), alternate_item_ids=tuple(alternate_item_ids), reference_designators=tuple(reference_designators), notes=notes, lifecycle_status=lifecycle_status)

    @staticmethod
    def create_verification_case(title, method, objective, requirement_ids, *,
                                 subsystem_ids=(), component_ids=(), bom_item_ids=(),
                                 procedure_steps=(), acceptance_criteria=()):
        return VerificationCase(title=title, method=method, objective=objective,
            requirement_ids=tuple(requirement_ids), subsystem_ids=tuple(subsystem_ids),
            component_ids=tuple(component_ids), bom_item_ids=tuple(bom_item_ids),
            procedure_steps=tuple(procedure_steps), acceptance_criteria=tuple(acceptance_criteria))

    @staticmethod
    def create_verification_evidence(label, uri, *, evidence_type="other", checksum_sha256=""):
        return VerificationEvidence(label=label, uri=uri, evidence_type=evidence_type,
            checksum_sha256=checksum_sha256)

    @staticmethod
    def create_verification_run(verification_case_id, outcome, expected_result,
                                actual_result, executed_by, plan_revision, *,
                                environment="", notes="", evidence=()):
        return VerificationRun(verification_case_id=verification_case_id, outcome=outcome,
            expected_result=expected_result, actual_result=actual_result,
            executed_by=executed_by, plan_revision=plan_revision, environment=environment,
            notes=notes, evidence=tuple(evidence))


    @staticmethod
    def create_lifecycle_criterion(description, kind, *, required=True):
        from .models import LifecycleCriterion
        return LifecycleCriterion(description=description, kind=kind, required=required)

    @staticmethod
    def create_lifecycle_gate(stage, title, *, entry_criteria=(), exit_criteria=(), description=""):
        from .models import LifecycleGate
        return LifecycleGate(stage=stage, title=title, entry_criteria=tuple(entry_criteria),
            exit_criteria=tuple(exit_criteria), description=description)

    @staticmethod
    def create_lifecycle_gate_review(gate_id, decision, reviewed_by, rationale, *,
                                     met_criterion_ids=(), verification_run_ids=(), evidence_ids=()):
        from .models import LifecycleGateReview
        return LifecycleGateReview(gate_id=gate_id, decision=decision, reviewed_by=reviewed_by,
            rationale=rationale, met_criterion_ids=tuple(met_criterion_ids),
            verification_run_ids=tuple(verification_run_ids), evidence_ids=tuple(evidence_ids))


    @staticmethod
    def create_manufacturing_assessment(discipline, title, finding, recommendation, *,
                                        severity="medium", disposition="open",
                                        component_ids=(), bom_item_ids=()):
        return ManufacturingAssessment(discipline=discipline, title=title, finding=finding,
            recommendation=recommendation, severity=severity, disposition=disposition,
            component_ids=tuple(component_ids), bom_item_ids=tuple(bom_item_ids))

    @staticmethod
    def create_manufacturing_operation(sequence, name, work_center, *, description="", bom_item_ids=()):
        return ManufacturingOperation(sequence=sequence, name=name, work_center=work_center,
            description=description, bom_item_ids=tuple(bom_item_ids))

    @staticmethod
    def create_work_instruction(operation_id, title, revision, steps, *, document_uri="", status="draft"):
        return WorkInstruction(operation_id=operation_id, title=title, revision=revision,
            steps=tuple(steps), document_uri=document_uri, status=status)

    @staticmethod
    def create_tooling_record(name, tooling_type, identifier, *, revision="", status="planned", external_uri=""):
        return ToolingRecord(name=name, tooling_type=tooling_type, identifier=identifier,
            revision=revision, status=status, external_uri=external_uri)

    @staticmethod
    def create_pilot_lot(lot_number, quantity, product_revision, bom_revision, *,
                         status="planned", outcome="", notes=""):
        return PilotLot(lot_number=lot_number, quantity=quantity, product_revision=product_revision,
            bom_revision=bom_revision, status=status, outcome=outcome, notes=notes)

    @staticmethod
    def create_manufacturing_readiness_criterion(description, *, required=True):
        return ManufacturingReadinessCriterion(description=description, required=required)

    @staticmethod
    def create_production_readiness_review(decision, reviewed_by, rationale, *,
                                           criteria=(), met_criterion_ids=(), assessment_ids=(),
                                           pilot_lot_ids=(), tooling_ids=()):
        return ProductionReadinessReview(decision=decision, reviewed_by=reviewed_by,
            rationale=rationale, criteria=tuple(criteria), met_criterion_ids=tuple(met_criterion_ids),
            assessment_ids=tuple(assessment_ids), pilot_lot_ids=tuple(pilot_lot_ids),
            tooling_ids=tuple(tooling_ids))


    @staticmethod
    def create_nonconformance_report(title, description, *, severity="medium", status="open",
                                     source="inspection", requirement_ids=(), component_ids=(),
                                     bom_item_ids=(), containment_action="", resolution="", owner=""):
        return NonconformanceReport(title=title, description=description, severity=severity,
            status=status, source=source, requirement_ids=tuple(requirement_ids),
            component_ids=tuple(component_ids), bom_item_ids=tuple(bom_item_ids),
            containment_action=containment_action, resolution=resolution, owner=owner)

    @staticmethod
    def create_capa_record(title, ncr_ids, root_cause, corrective_action, preventive_action,
                           owner, *, status="open", effectiveness_check=""):
        return CAPARecord(title=title, ncr_ids=tuple(ncr_ids), root_cause=root_cause,
            corrective_action=corrective_action, preventive_action=preventive_action,
            owner=owner, status=status, effectiveness_check=effectiveness_check)

    @staticmethod
    def create_change_impact(area, impact, required_action, *, affected_record_ids=()):
        return ChangeImpact(area=area, impact=impact, required_action=required_action,
            affected_record_ids=tuple(affected_record_ids))

    @staticmethod
    def create_change_request(title, reason, requested_by, impact_analysis, *,
                              requirement_ids=(), component_ids=(), bom_item_ids=(),
                              verification_case_ids=(), manufacturing_operation_ids=(),
                              status="submitted", decision_by="", decision_rationale=""):
        return EngineeringChangeRequest(title=title, reason=reason, requested_by=requested_by,
            impact_analysis=tuple(impact_analysis), requirement_ids=tuple(requirement_ids),
            component_ids=tuple(component_ids), bom_item_ids=tuple(bom_item_ids),
            verification_case_ids=tuple(verification_case_ids),
            manufacturing_operation_ids=tuple(manufacturing_operation_ids), status=status,
            decision_by=decision_by, decision_rationale=decision_rationale)

    @staticmethod
    def decide_change_request(product, request_id, decision, decided_by, rationale):
        if not isinstance(product, Product):
            raise TypeError("product must be a Product")
        return product.decide_change_request(request_id, decision, decided_by, rationale)

    @staticmethod
    def create_change_order(request_id, implementation_summary, implemented_by, *,
                            status="planned", verification_run_ids=(),
                            implemented_product_revision=0):
        return EngineeringChangeOrder(request_id=request_id,
            implementation_summary=implementation_summary, implemented_by=implemented_by,
            status=status, verification_run_ids=tuple(verification_run_ids),
            implemented_product_revision=implemented_product_revision)

    @staticmethod
    def create_workspace(root_path):
        return TactoWorkspace.create(root_path)

    @staticmethod
    def open_workspace(root_path):
        return TactoWorkspace.open(root_path)

    @staticmethod
    def save_product(workspace, product):
        if not isinstance(workspace, TactoWorkspace):
            raise TypeError("workspace must be a TactoWorkspace")
        return workspace.save_product(product)

    @staticmethod
    def load_product(workspace, product_id):
        if not isinstance(workspace, TactoWorkspace):
            raise TypeError("workspace must be a TactoWorkspace")
        return workspace.load_product(product_id)

    @staticmethod
    def list_products(workspace):
        if not isinstance(workspace, TactoWorkspace):
            raise TypeError("workspace must be a TactoWorkspace")
        return workspace.list_products()
