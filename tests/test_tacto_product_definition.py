import json
import tempfile
import unittest
from pathlib import Path

from idiot.tacto.models import (ArchitectureComponent, BOMItem, BOMSupplier, LifecycleCriterion, LifecycleGate, LifecycleGateReview, ManufacturingAssessment, ManufacturingOperation, WorkInstruction, ToolingRecord, PilotLot, ManufacturingReadinessCriterion, ProductionReadinessReview, Product, ProductRequirement, ProductSpecification, ProductSubsystem, VerificationCase, VerificationEvidence, VerificationPlanRevision, VerificationRun)
from idiot.tacto.workspace import TactoWorkspace


class TactoProductDefinitionTests(unittest.TestCase):
    def test_identity_and_revision_sequence(self):
        product = Product("IRA Miles", "smartphone", family="IRA")
        self.assertEqual(len(product.product_id), 32)
        self.assertEqual(product.current_revision, 0)
        product.add_requirement(ProductRequirement("Battery", "At least 12 hours mixed use.", priority="high"))
        product.add_specification(ProductSpecification("battery_capacity", 5000, unit="mAh"))
        self.assertEqual(product.current_revision, 2)
        self.assertEqual(product.revisions[0].changed_fields, ("requirements",))

    def test_update_records_only_real_changes(self):
        product = Product("Device", "iot")
        product.update_details(name="Device Pro", status="development", change_summary="Refined definition")
        self.assertEqual(product.current_revision, 1)
        product.update_details(name="Device Pro", change_summary="No change")
        self.assertEqual(product.current_revision, 1)

    def test_validation_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            Product("Device", "spaceship")
        with self.assertRaises(ValueError):
            ProductRequirement(" ", "A statement")
        with self.assertRaises(ValueError):
            ProductRequirement("Title", "Statement", priority="urgent")
        with self.assertRaises(ValueError):
            ProductSpecification("voltage", float("inf"))

    def test_revision_history_must_be_sequential(self):
        product = Product("Device", "other")
        product.add_requirement(ProductRequirement("A", "Statement"))
        data = product.to_dict()
        data["revisions"][0]["revision"] = 2
        with self.assertRaises(ValueError):
            Product.from_dict(data)

    def test_schema_version_must_be_an_integer(self):
        data = Product("Device", "other").to_dict()
        data["schema_version"] = True
        with self.assertRaises(ValueError):
            Product.from_dict(data)

    def test_duplicate_ids_rejected(self):
        requirement = ProductRequirement("A", "Statement")
        with self.assertRaises(ValueError):
            Product("Device", "other", requirements=[requirement, requirement])

    def test_serialization_round_trip(self):
        product = Product("Tablet", "tablet")
        product.add_requirement(ProductRequirement("Touch", "The display shall support touch."))
        restored = Product.from_dict(json.loads(json.dumps(product.to_dict())))
        self.assertEqual(restored.to_dict(), product.to_dict())

    def test_workspace_persistence_and_listing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "workspace"
            workspace = TactoWorkspace.create(root)
            product = Product("IRA Miles", "smartphone")
            product.add_specification(ProductSpecification("display_size", 8.01, unit="inch"))
            workspace.save_product(product)
            reopened = TactoWorkspace.open(root)
            self.assertEqual(reopened.load_product(product.product_id).to_dict(), product.to_dict())
            self.assertEqual(len(reopened.list_products()), 1)

    def test_hardware_and_software_architecture_trace_to_requirements(self):
        product = Product("IRA Miles", "smartphone")
        requirement = ProductRequirement("Display brightness", "The display shall reach 1000 nits.")
        product.add_requirement(requirement)
        display = ProductSubsystem("Display", "display", requirement_ids=(requirement.requirement_id,))
        product.add_subsystem(display)
        panel = ArchitectureComponent(
            "Flexible AMOLED", "hardware", "display_panel", display.subsystem_id,
            manufacturer="CSOT", part_number="PF801FM2480C",
            interfaces=("MIPI-DSI",), requirement_ids=(requirement.requirement_id,),
            attributes={"size_inch": 8.01, "refresh_rate_hz": 60},
        )
        product.add_architecture_component(panel)
        firmware = ArchitectureComponent(
            "Display driver", "software", "kernel_driver", display.subsystem_id,
            version="0.1.0", interfaces=("DRM/KMS",),
            requirement_ids=(requirement.requirement_id,),
        )
        product.add_architecture_component(firmware)
        self.assertEqual(product.current_revision, 4)
        self.assertEqual(len(product.architecture_components), 2)
        self.assertEqual(product.architecture_components[0].discipline, "hardware")
        self.assertEqual(product.architecture_components[1].discipline, "software")



    def _verification_product(self):
        product = Product("Device", "embedded")
        requirement = product.add_requirement(ProductRequirement(
            "Battery endurance", "The device shall operate for 12 hours.",
            verification_method="test"))
        subsystem = product.add_subsystem(ProductSubsystem(
            "Power", "power", requirement_ids=(requirement.requirement_id,)))
        component = product.add_architecture_component(ArchitectureComponent(
            "Battery controller", "hardware", "pmic", subsystem.subsystem_id,
            requirement_ids=(requirement.requirement_id,)))
        item = product.add_bom_item(BOMItem(component.component_id, quantity=1))
        return product, requirement, subsystem, component, item

    def test_verification_case_traces_requirement_to_bom_and_tracks_plan_revision(self):
        product, requirement, subsystem, component, item = self._verification_product()
        case = VerificationCase(
            "Battery endurance bench test", "test", "Confirm the endurance requirement.",
            (requirement.requirement_id,), subsystem_ids=(subsystem.subsystem_id,),
            component_ids=(component.component_id,), bom_item_ids=(item.bom_item_id,),
            procedure_steps=("Charge the battery fully.", "Run the defined mixed-use profile."),
            acceptance_criteria=("Measured runtime is at least 12 hours.",))
        product.add_verification_case(case)
        self.assertEqual(product.current_verification_revision, 1)
        self.assertEqual(product.verification_revisions[0].changed_case_ids, (case.verification_case_id,))
        self.assertEqual(product.current_revision, 5)
        self.assertEqual(product.verification_cases[0].method, "test")

    def test_verification_batch_and_method_alignment(self):
        product, requirement, subsystem, component, item = self._verification_product()
        first = VerificationCase("Test A", "test", "Objective A", (requirement.requirement_id,),
            procedure_steps=("Run A",), acceptance_criteria=("A passes",))
        second = VerificationCase("Test B", "test", "Objective B", (requirement.requirement_id,),
            component_ids=(component.component_id,), bom_item_ids=(item.bom_item_id,),
            procedure_steps=("Run B",), acceptance_criteria=("B passes",))
        product.add_verification_cases((first, second), change_summary="Add battery verification set")
        self.assertEqual(product.current_verification_revision, 1)
        self.assertEqual(len(product.verification_cases), 2)
        self.assertEqual(product.verification_revisions[0].changed_case_ids, (first.verification_case_id, second.verification_case_id))
        mismatch = VerificationCase("Inspection", "inspection", "Inspect the assembly.",
            (requirement.requirement_id,), procedure_steps=("Inspect label",),
            acceptance_criteria=("Label is present",))
        with self.assertRaises(ValueError):
            product.add_verification_case(mismatch)
        self.assertEqual(len(product.verification_cases), 2)
        self.assertEqual(product.current_verification_revision, 1)

    def test_verification_rejects_missing_requirements_steps_and_criteria(self):
        with self.assertRaises(ValueError):
            VerificationCase("No requirement", "test", "Objective", (),
                procedure_steps=("Run",), acceptance_criteria=("Pass",))
        with self.assertRaises(ValueError):
            VerificationCase("No steps", "test", "Objective", ("a" * 32,),
                procedure_steps=(), acceptance_criteria=("Pass",))
        with self.assertRaises(ValueError):
            VerificationCase("No criteria", "test", "Objective", ("a" * 32,),
                procedure_steps=("Run",), acceptance_criteria=())
        with self.assertRaises(ValueError):
            VerificationCase("Unknown method", "simulation", "Objective", ("a" * 32,),
                procedure_steps=("Run",), acceptance_criteria=("Pass",))
        with self.assertRaises(TypeError):
            VerificationCase("String steps", "test", "Objective", ("a" * 32,),
                procedure_steps="not a sequence", acceptance_criteria=("Pass",))

    def test_verification_rejects_dangling_references_transactionally(self):
        product, requirement, subsystem, component, item = self._verification_product()
        for field_name, ref in (("requirement_ids", "f" * 32), ("subsystem_ids", "e" * 32),
                                ("component_ids", "d" * 32), ("bom_item_ids", "c" * 32)):
            invalid = VerificationCase("Dangling " + field_name, "test", "Objective",
                (requirement.requirement_id,) if field_name != "requirement_ids" else (ref,),
                **({field_name: (ref,)} if field_name != "requirement_ids" else {}),
                procedure_steps=("Run",), acceptance_criteria=("Pass",))
            with self.assertRaises(ValueError):
                product.add_verification_case(invalid)
            self.assertEqual(product.verification_cases, [])
            self.assertEqual(product.current_verification_revision, 0)
        self.assertEqual(product.current_revision, 4)

    def test_verification_plan_serialization_workspace_and_legacy_defaults(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = TactoWorkspace.create(Path(temporary) / "workspace")
            product, requirement, subsystem, component, item = self._verification_product()
            product.add_verification_case(VerificationCase(
                "Battery test", "test", "Confirm runtime.", (requirement.requirement_id,),
                subsystem_ids=(subsystem.subsystem_id,), component_ids=(component.component_id,),
                bom_item_ids=(item.bom_item_id,), procedure_steps=("Run profile",),
                acceptance_criteria=("At least 12 hours",)))
            workspace.save_product(product)
            restored = workspace.load_product(product.product_id)
            self.assertEqual(restored.to_dict(), product.to_dict())
            legacy = product.to_dict()
            legacy.pop("verification_cases")
            legacy.pop("verification_revisions")
            legacy_restored = Product.from_dict(legacy)
            self.assertEqual(legacy_restored.verification_cases, [])
            self.assertEqual(legacy_restored.verification_revisions, [])

    def test_verification_revision_history_validation(self):
        data = Product("Device", "other").to_dict()
        data["verification_revisions"] = [{
            "revision_id": "a" * 32, "revision": 2, "summary": "Bad",
            "changed_case_ids": ["b" * 32], "created_at": "2026-01-01T00:00:00Z"}]
        with self.assertRaises(ValueError):
            Product.from_dict(data)
        with self.assertRaises(ValueError):
            VerificationPlanRevision(1, "Duplicate IDs", ("a" * 32, "a" * 32))

    def test_bom_items_link_to_architecture_and_track_revisions(self):
        product = Product("Device", "embedded")
        subsystem = product.add_subsystem(ProductSubsystem("Power", "power"))
        component = product.add_architecture_component(ArchitectureComponent(
            "Power controller", "hardware", "pmic", subsystem.subsystem_id,
            manufacturer="Example Semi", part_number="PMIC-1"))
        supplier = BOMSupplier("Distributor A", supplier_part_number="DIST-001",
            unit_cost=2.5, currency="USD", lead_time_days=14)
        item = BOMItem(component.component_id, quantity=2, supplier_sources=(supplier,),
            reference_designators=("U1",))
        product.add_bom_item(item)
        self.assertEqual(product.current_bom_revision, 1)
        self.assertEqual(product.bom_revisions[0].changed_item_ids, (item.bom_item_id,))
        self.assertEqual(product.current_revision, 3)

    def test_bom_batch_supports_alternates_and_multiple_suppliers(self):
        product = Product("Device", "iot")
        sub = product.add_subsystem(ProductSubsystem("Compute", "compute"))
        comp = product.add_architecture_component(ArchitectureComponent(
            "MCU", "hardware", "microcontroller", sub.subsystem_id))
        supplier_a = BOMSupplier("Supplier A", unit_cost=1.2, currency="EUR")
        supplier_b = BOMSupplier("Supplier B", unit_cost=1.4, currency="EUR")
        primary = BOMItem(comp.component_id, supplier_sources=(supplier_a, supplier_b),
            reference_designators=("U1",))
        alternate = BOMItem(comp.component_id, reference_designators=("U2",))
        primary.alternate_item_ids = (alternate.bom_item_id,)
        product.add_bom_items((primary, alternate), change_summary="Initial sourcing")
        self.assertEqual(primary.alternate_item_ids, (alternate.bom_item_id,))
        self.assertEqual(len(primary.supplier_sources), 2)

    def test_bom_rejects_invalid_cost_currency_quantity_and_lifecycle(self):
        with self.assertRaises(ValueError):
            BOMSupplier("Supplier", unit_cost=-1, currency="USD")
        with self.assertRaises(ValueError):
            BOMSupplier("Supplier", unit_cost=1, currency="usd")
        with self.assertRaises(ValueError):
            BOMSupplier("Supplier", unit_cost=float("inf"), currency="USD")
        with self.assertRaises(ValueError):
            BOMSupplier("Supplier", lifecycle_status="unknown-state")
        with self.assertRaises(ValueError):
            BOMItem("a" * 32, quantity=0)
        with self.assertRaises(TypeError):
            BOMItem("a" * 32, quantity=True)

    def test_bom_rejects_dangling_component_alternate_and_duplicate_designator(self):
        product = Product("Device", "other")
        with self.assertRaises(ValueError):
            product.add_bom_item(BOMItem("a" * 32))
        sub = product.add_subsystem(ProductSubsystem("Power", "power"))
        comp = product.add_architecture_component(ArchitectureComponent(
            "Regulator", "hardware", "regulator", sub.subsystem_id))
        with self.assertRaises(ValueError):
            product.add_bom_item(BOMItem(comp.component_id, alternate_item_ids=("f" * 32,)))
        product.add_bom_item(BOMItem(comp.component_id, reference_designators=("U1",)))
        with self.assertRaises(ValueError):
            product.add_bom_item(BOMItem(comp.component_id, reference_designators=("U1",)))

    def test_bom_rejects_mutated_self_alternate_without_mutating_product(self):
        product = Product("Device", "other")
        sub = product.add_subsystem(ProductSubsystem("Compute", "compute"))
        comp = product.add_architecture_component(ArchitectureComponent(
            "MCU", "hardware", "microcontroller", sub.subsystem_id))
        item = BOMItem(comp.component_id)
        item.alternate_item_ids = (item.bom_item_id,)
        with self.assertRaises(ValueError):
            product.add_bom_item(item)
        self.assertEqual(product.bom_items, [])
        self.assertEqual(product.current_bom_revision, 0)

    def test_bom_rejects_string_supplier_sources(self):
        with self.assertRaises(TypeError):
            BOMItem("a" * 32, supplier_sources="not-a-supplier-list")

    def test_bom_json_round_trip_and_workspace_persistence(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = TactoWorkspace.create(Path(temporary) / "workspace")
            product = Product("Device", "embedded")
            sub = product.add_subsystem(ProductSubsystem("Compute", "compute"))
            comp = product.add_architecture_component(ArchitectureComponent(
                "MCU", "hardware", "microcontroller", sub.subsystem_id))
            product.add_bom_item(BOMItem(comp.component_id, quantity=3,
                supplier_sources=(BOMSupplier("Supplier", unit_cost=4, currency="INR"),)))
            workspace.save_product(product)
            restored = workspace.load_product(product.product_id)
            self.assertEqual(restored.to_dict(), product.to_dict())
            self.assertEqual(restored.current_bom_revision, 1)

    def test_bom_revision_history_validation(self):
        data = Product("Device", "other").to_dict()
        data["bom_revisions"] = [{"revision_id": "a" * 32, "revision": 2,
            "summary": "Bad", "changed_item_ids": ["b" * 32], "created_at": "2026-01-01T00:00:00Z"}]
        with self.assertRaises(ValueError):
            Product.from_dict(data)

    def test_invalid_product_update_is_transactional(self):
        product = Product("Device", "other")
        with self.assertRaises(ValueError):
            product.update_details(name="Changed", status="invalid", change_summary="Bad update")
        self.assertEqual(product.name, "Device")
        self.assertEqual(product.current_revision, 0)

    def test_empty_change_summary_does_not_mutate_product(self):
        product = Product("Device", "other")
        requirement = ProductRequirement("Power", "The device shall power on.")
        with self.assertRaises(ValueError):
            product.add_requirement(requirement, change_summary=" ")
        self.assertEqual(product.requirements, [])
        self.assertEqual(product.current_revision, 0)

    def test_architecture_rejects_unknown_requirement_and_subsystem(self):
        product = Product("Device", "other")
        with self.assertRaises(ValueError):
            product.add_subsystem(ProductSubsystem("Power", "power", requirement_ids=("f" * 32,)))
        subsystem = product.add_subsystem(ProductSubsystem("Power", "power"))
        with self.assertRaises(ValueError):
            product.add_architecture_component(ArchitectureComponent(
                "Battery controller", "hardware", "pmic", subsystem.subsystem_id,
                requirement_ids=("e" * 32,),
            ))
        with self.assertRaises(ValueError):
            product.add_architecture_component(ArchitectureComponent(
                "Unknown parent", "software", "service", "a" * 32,
            ))

    def test_architecture_validates_discipline_and_attributes(self):
        with self.assertRaises(ValueError):
            ArchitectureComponent("X", "mechanical", "part", "a" * 32)
        with self.assertRaises(TypeError):
            ArchitectureComponent("X", "hardware", "part", "a" * 32, attributes={"bad": []})

    def test_architecture_serialization_round_trip(self):
        product = Product("Tablet", "tablet")
        req = product.add_requirement(ProductRequirement("Connectivity", "The device shall support Wi-Fi."))
        subsystem = product.add_subsystem(ProductSubsystem("Connectivity", "connectivity"))
        product.add_architecture_component(ArchitectureComponent(
            "Wi-Fi stack", "software", "network_stack", subsystem.subsystem_id,
            version="1.0", requirement_ids=(req.requirement_id,),
        ))
        restored = Product.from_dict(json.loads(json.dumps(product.to_dict())))
        self.assertEqual(restored.to_dict(), product.to_dict())

    def test_nonempty_workspace_target_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "occupied"
            root.mkdir()
            marker = root / "keep.txt"
            marker.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                TactoWorkspace.create(root)
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_path_traversal_ids_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = TactoWorkspace.create(Path(temporary) / "workspace")
            for value in ("../escape", "A" * 32, "f" * 31):
                with self.assertRaises(ValueError):
                    workspace.load_product(value)

    def test_manifest_contract_validated(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "workspace"
            workspace = TactoWorkspace.create(root)
            manifest = json.loads(workspace.manifest_path.read_text(encoding="utf-8"))
            manifest["workspace_type"] = "other"
            workspace.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                TactoWorkspace.open(root)


    def test_verification_run_records_outcome_and_evidence_append_only(self):
        product, requirement, subsystem, component, item = self._verification_product()
        case = VerificationCase("Battery test", "test", "Confirm runtime.",
            (requirement.requirement_id,), procedure_steps=("Run profile",),
            acceptance_criteria=("At least 12 hours",))
        product.add_verification_case(case)
        evidence = VerificationEvidence("Bench log", "artifacts/run-001.log",
            evidence_type="log", checksum_sha256="a" * 64)
        run = VerificationRun(case.verification_case_id, "failed",
            "At least 12 hours", "Measured 10.5 hours", "operator-1", 1,
            environment="Bench A", evidence=(evidence,))
        product.add_verification_run(run)
        self.assertEqual(product.runs_for_case(case.verification_case_id), (run,))
        self.assertEqual(product.requirements[0].status, "proposed")
        passed = VerificationRun(case.verification_case_id, "passed",
            "At least 12 hours", "Measured 12.2 hours", "operator-1", 1)
        product.add_verification_run(passed)
        self.assertEqual(len(product.runs_for_case(case.verification_case_id)), 2)
        self.assertEqual(product.verification_runs[0].outcome, "failed")

    def test_verification_run_rejects_unknown_case_revision_and_duplicate_id(self):
        product, requirement, subsystem, component, item = self._verification_product()
        case = VerificationCase("Battery test", "test", "Confirm runtime.",
            (requirement.requirement_id,), procedure_steps=("Run",),
            acceptance_criteria=("At least 12 hours",))
        product.add_verification_case(case)
        with self.assertRaises(ValueError):
            product.add_verification_run(VerificationRun("f" * 32, "passed",
                "Expected", "Actual", "operator", 1))
        with self.assertRaises(ValueError):
            product.add_verification_run(VerificationRun(case.verification_case_id,
                "passed", "Expected", "Actual", "operator", 2))
        run = VerificationRun(case.verification_case_id, "passed",
            "Expected", "Actual", "operator", 1)
        product.add_verification_run(run)
        with self.assertRaises(ValueError):
            product.add_verification_run(run)

    def test_verification_evidence_validates_reference_and_checksum(self):
        with self.assertRaises(ValueError):
            VerificationEvidence("Log", "run.log", checksum_sha256="ABC")
        with self.assertRaises(ValueError):
            VerificationEvidence("Log", "run.log", evidence_type="unknown")
        with self.assertRaises(TypeError):
            VerificationRun("a" * 32, "passed", "Expected", "Actual",
                "operator", 1, evidence="not-a-list")

    def test_verification_runs_persist_and_legacy_documents_default_empty(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = TactoWorkspace.create(Path(temporary) / "workspace")
            product, requirement, subsystem, component, item = self._verification_product()
            case = VerificationCase("Battery test", "test", "Confirm runtime.",
                (requirement.requirement_id,), procedure_steps=("Run",),
                acceptance_criteria=("At least 12 hours",))
            product.add_verification_case(case)
            product.add_verification_run(VerificationRun(case.verification_case_id,
                "passed", "At least 12 hours", "Measured 12.4 hours", "operator", 1))
            workspace.save_product(product)
            restored = workspace.load_product(product.product_id)
            self.assertEqual(restored.to_dict(), product.to_dict())
            legacy = product.to_dict()
            legacy.pop("verification_runs")
            self.assertEqual(Product.from_dict(legacy).verification_runs, [])


    def _lifecycle_product(self):
        product = Product("Lifecycle device", "embedded")
        entry = LifecycleCriterion("Approved product brief", "entry")
        exit_criterion = LifecycleCriterion("Feasibility risks reviewed", "exit")
        gate = LifecycleGate("concept", "Concept review", (entry,), (exit_criterion,))
        product.add_lifecycle_gate(gate)
        return product, gate, entry, exit_criterion

    def test_lifecycle_gate_definition_and_approval(self):
        product, gate, entry, exit_criterion = self._lifecycle_product()
        review = LifecycleGateReview(gate.gate_id, "approved", "reviewer-1",
            "All concept criteria satisfied.", (entry.criterion_id, exit_criterion.criterion_id))
        product.add_lifecycle_gate_review(review)
        self.assertEqual(product.reviews_for_gate(gate.gate_id), (review,))
        self.assertEqual(product.current_revision, 2)


    def test_approved_lifecycle_gate_is_final_and_cannot_be_reopened(self):
        product, gate, entry, exit_criterion = self._lifecycle_product()
        approved = LifecycleGateReview(gate.gate_id, "approved", "reviewer",
            "All required criteria met.", (entry.criterion_id, exit_criterion.criterion_id))
        product.add_lifecycle_gate_review(approved)
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate_review(LifecycleGateReview(
                gate.gate_id, "rejected", "reviewer-2", "Attempted reversal."))

    def test_lifecycle_gate_rejects_approval_with_unmet_required_criteria(self):
        product, gate, entry, exit_criterion = self._lifecycle_product()
        review = LifecycleGateReview(gate.gate_id, "approved", "reviewer-1",
            "Incomplete review.", (entry.criterion_id,))
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate_review(review)
        self.assertEqual(product.lifecycle_gate_reviews, [])

    def test_lifecycle_gate_requires_previous_stage_approval(self):
        product, gate, entry, exit_criterion = self._lifecycle_product()
        feasibility = LifecycleGate("feasibility", "Feasibility review")
        product.add_lifecycle_gate(feasibility)
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate_review(LifecycleGateReview(
                feasibility.gate_id, "approved", "reviewer", "Premature approval."))
        product.add_lifecycle_gate_review(LifecycleGateReview(
            gate.gate_id, "approved", "reviewer", "Concept accepted.",
            (entry.criterion_id, exit_criterion.criterion_id)))
        product.add_lifecycle_gate_review(LifecycleGateReview(
            feasibility.gate_id, "approved", "reviewer", "Feasibility accepted."))

    def test_lifecycle_gate_rejects_unknown_refs_duplicate_stages_and_ids(self):
        product, gate, entry, exit_criterion = self._lifecycle_product()
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate(LifecycleGate("concept", "Duplicate concept"))
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate_review(LifecycleGateReview(
                gate.gate_id, "conditional", "reviewer", "Review.",
                ("f" * 32,)))
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate_review(LifecycleGateReview(
                "f" * 32, "blocked", "reviewer", "Unknown gate."))

    def test_lifecycle_gate_review_validates_verification_and_evidence_refs(self):
        product, requirement, subsystem, component, item = self._verification_product()
        case = VerificationCase("Battery test", "test", "Confirm runtime.",
            (requirement.requirement_id,), procedure_steps=("Run",),
            acceptance_criteria=("At least 12 hours",))
        product.add_verification_case(case)
        evidence = VerificationEvidence("Bench log", "artifacts/run.log", evidence_type="log")
        run = VerificationRun(case.verification_case_id, "passed", "12 hours",
            "12.5 hours", "operator", 1, evidence=(evidence,))
        product.add_verification_run(run)
        gate = LifecycleGate("concept", "Concept gate")
        product.add_lifecycle_gate(gate)
        with self.assertRaises(ValueError):
            product.add_lifecycle_gate_review(LifecycleGateReview(
                gate.gate_id, "conditional", "reviewer", "Bad run reference.",
                verification_run_ids=("f" * 32,)))
        product.add_lifecycle_gate_review(LifecycleGateReview(
            gate.gate_id, "approved", "reviewer", "Supported by run.",
            verification_run_ids=(run.run_id,), evidence_ids=(evidence.evidence_id,)))

    def test_lifecycle_gate_records_persist_and_legacy_documents_load(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = TactoWorkspace.create(Path(temporary) / "workspace")
            product, gate, entry, exit_criterion = self._lifecycle_product()
            product.add_lifecycle_gate_review(LifecycleGateReview(
                gate.gate_id, "approved", "reviewer", "Accepted.",
                (entry.criterion_id, exit_criterion.criterion_id)))
            workspace.save_product(product)
            restored = workspace.load_product(product.product_id)
            self.assertEqual(restored.to_dict(), product.to_dict())
            legacy = product.to_dict()
            legacy.pop("lifecycle_gates")
            legacy.pop("lifecycle_gate_reviews")
            restored_legacy = Product.from_dict(legacy)
            self.assertEqual(restored_legacy.lifecycle_gates, [])
            self.assertEqual(restored_legacy.lifecycle_gate_reviews, [])



    def _manufacturing_product(self):
        product = Product("Manufacturing device", "embedded")
        product.add_requirement(ProductRequirement("Assembly", "The device shall be assemblable."))
        subsystem = ProductSubsystem("Power", "power")
        product.add_subsystem(subsystem)
        component = ArchitectureComponent("Controller", "hardware", "controller", subsystem.subsystem_id)
        product.add_architecture_component(component)
        bom = BOMItem(component.component_id, quantity=1)
        product.add_bom_item(bom)
        return product, component, bom

    def test_manufacturing_assessment_process_and_work_instruction_traceability(self):
        product, component, bom = self._manufacturing_product()
        assessment = ManufacturingAssessment("dfm", "Connector access", "Connector is difficult to reach.",
            "Move connector to board edge.", component_ids=(component.component_id,), bom_item_ids=(bom.bom_item_id,))
        product.add_manufacturing_assessment(assessment)
        op = ManufacturingOperation(10, "PCB assembly", "SMT line", bom_item_ids=(bom.bom_item_id,))
        product.add_manufacturing_operation(op)
        instruction = WorkInstruction(op.operation_id, "PCB assembly work instruction", 1,
            ("Load PCB", "Place components", "Inspect joints"), document_uri="docs/wi-001.pdf")
        product.add_work_instruction(instruction)
        self.assertEqual(product.manufacturing_operations[0].sequence, 10)
        self.assertEqual(product.work_instructions[0].operation_id, op.operation_id)
        self.assertEqual(product.current_revision, 7)

    def test_manufacturing_rejects_invalid_refs_duplicate_sequences_and_instruction_revisions(self):
        product, component, bom = self._manufacturing_product()
        with self.assertRaises(ValueError):
            product.add_manufacturing_assessment(ManufacturingAssessment(
                "dfa", "Bad ref", "Finding", "Fix it", component_ids=("f" * 32,)))
        op = ManufacturingOperation(1, "Assembly", "Line A")
        product.add_manufacturing_operation(op)
        with self.assertRaises(ValueError):
            product.add_manufacturing_operation(ManufacturingOperation(1, "Inspect", "QA"))
        with self.assertRaises(ValueError):
            product.add_work_instruction(WorkInstruction("f" * 32, "Unknown op", 1, ("Step",)))
        wi = WorkInstruction(op.operation_id, "WI", 1, ("Step",))
        product.add_work_instruction(wi)
        with self.assertRaises(ValueError):
            product.add_work_instruction(WorkInstruction(op.operation_id, "WI duplicate", 1, ("Step",)))

    def test_tooling_and_pilot_lot_revision_traceability(self):
        product, component, bom = self._manufacturing_product()
        tooling = ToolingRecord("Assembly fixture", "fixture", "FIX-001", status="available")
        product.add_tooling_record(tooling)
        lot = PilotLot("PILOT-001", 10, product.current_revision, product.current_bom_revision,
            status="completed", outcome="10 units assembled")
        product.add_pilot_lot(lot)
        with self.assertRaises(ValueError):
            product.add_pilot_lot(PilotLot("PILOT-BAD", 2, 999, 999))
        self.assertEqual(product.pilot_lots[0].bom_revision, 1)

    def test_production_readiness_requires_all_mandatory_criteria_and_blocks_open_critical_findings(self):
        product, component, bom = self._manufacturing_product()
        critical = ManufacturingAssessment("dfm", "Thermal clearance", "Critical interference.",
            "Redesign bracket.", severity="critical", disposition="open",
            component_ids=(component.component_id,))
        product.add_manufacturing_assessment(critical)
        criterion = ManufacturingReadinessCriterion("Pilot build reviewed")
        review = ProductionReadinessReview("approved", "reviewer", "Ready",
            criteria=(criterion,), met_criterion_ids=(criterion.criterion_id,),
            assessment_ids=(critical.assessment_id,))
        with self.assertRaises(ValueError):
            product.add_production_readiness_review(review)
        with self.assertRaises(ValueError):
            product.add_production_readiness_review(ProductionReadinessReview(
                "approved", "reviewer", "Attempt to omit the open finding.",
                criteria=(criterion,), met_criterion_ids=(criterion.criterion_id,)))
        critical.disposition = "mitigated"
        product.add_production_readiness_review(ProductionReadinessReview(
            "approved", "reviewer", "Critical finding mitigated.",
            criteria=(criterion,), met_criterion_ids=(criterion.criterion_id,),
            assessment_ids=(critical.assessment_id,)))
        with self.assertRaises(ValueError):
            product.add_production_readiness_review(ProductionReadinessReview(
                "approved", "reviewer", "Missing criteria.",
                criteria=(ManufacturingReadinessCriterion("Required check"),)))

    def test_manufacturing_records_round_trip_and_legacy_compatibility(self):
        product, component, bom = self._manufacturing_product()
        operation = ManufacturingOperation(1, "Final assembly", "Assembly line")
        product.add_manufacturing_operation(operation)
        product.add_work_instruction(WorkInstruction(operation.operation_id, "Final assembly WI", 1, ("Assemble",)))
        tooling = ToolingRecord("Torque fixture", "fixture", "FIX-002")
        product.add_tooling_record(tooling)
        lot = PilotLot("PILOT-002", 5, product.current_revision, product.current_bom_revision)
        product.add_pilot_lot(lot)
        criterion = ManufacturingReadinessCriterion("Process documented")
        product.add_production_readiness_review(ProductionReadinessReview(
            "conditional", "reviewer", "Pending pilot completion.", criteria=(criterion,)))
        restored = Product.from_dict(json.loads(json.dumps(product.to_dict())))
        self.assertEqual(restored.to_dict(), product.to_dict())
        with tempfile.TemporaryDirectory() as temporary:
            workspace = TactoWorkspace.create(Path(temporary) / "manufacturing-workspace")
            workspace.save_product(product)
            persisted = workspace.load_product(product.product_id)
            self.assertEqual(persisted.to_dict(), product.to_dict())
        legacy = product.to_dict()
        for key in ("manufacturing_assessments", "manufacturing_operations", "work_instructions",
                    "tooling_records", "pilot_lots", "production_readiness_reviews"):
            legacy.pop(key)
        restored_legacy = Product.from_dict(legacy)
        self.assertEqual(restored_legacy.manufacturing_operations, [])
        self.assertEqual(restored_legacy.production_readiness_reviews, [])


if __name__ == "__main__":
    unittest.main()
