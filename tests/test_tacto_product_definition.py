import json
import tempfile
import unittest
from pathlib import Path

from idiot.tacto.models import (ArchitectureComponent, Product, ProductRequirement, ProductSpecification, ProductSubsystem)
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


if __name__ == "__main__":
    unittest.main()
