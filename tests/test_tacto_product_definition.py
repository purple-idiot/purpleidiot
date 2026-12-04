import json
import tempfile
import unittest
from pathlib import Path

from idiot.tacto.models import Product, ProductRequirement, ProductSpecification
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
