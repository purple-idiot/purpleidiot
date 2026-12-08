import hashlib
import unittest

from idiot.eda import PayloadRef
from idiot.tacto.models import Product, ProductRequirement, ProductRevision
from idiot.tacto.ueif import (
    TACTO_DOMAIN,
    build_tacto_eda_request,
    build_tacto_project_manifest,
    serialize_tacto_product_document,
)


class TactoUEIFBridgeTests(unittest.TestCase):
    def make_product(self, with_revision=False):
        revisions = [ProductRevision(1, "Initial definition", ("name",))] if with_revision else []
        return Product(
            name="Controller",
            product_type="embedded",
            family="industrial",
            requirements=[
                ProductRequirement("Input voltage", "The controller accepts 24 V DC.")
            ],
            revisions=revisions,
        )

    def test_builds_project_from_product_without_changing_product(self):
        product = self.make_product()
        before = product.to_dict()
        manifest = build_tacto_project_manifest(
            product,
            PayloadRef("tacto.product-definition.v1", "workspace://controller/product.json"),
            metadata={"workspace": "local"},
        )
        self.assertEqual(manifest.project_id, product.product_id)
        self.assertEqual(manifest.design_ref.domain, TACTO_DOMAIN)
        self.assertEqual(manifest.design_ref.revision, "unrevised")
        self.assertEqual(manifest.metadata["tacto"]["product_type"], "embedded")
        self.assertEqual(manifest.metadata["host"]["workspace"], "local")
        payload = serialize_tacto_product_document(product)
        self.assertIsInstance(payload, bytes)
        self.assertEqual(
            hashlib.sha256(payload).hexdigest(), manifest.design_ref.content_digest
        )
        self.assertEqual(product.to_dict(), before)

    def test_uses_latest_recorded_product_revision(self):
        product = self.make_product(with_revision=True)
        manifest = build_tacto_project_manifest(
            product, PayloadRef("tacto.product-definition.v1", "workspace://controller/product.json")
        )
        self.assertEqual(manifest.design_ref.revision, "1")
        self.assertEqual(manifest.metadata["tacto"]["recorded_revision_count"], 1)

    def test_builds_request_from_tacto_manifest(self):
        manifest = build_tacto_project_manifest(
            self.make_product(),
            PayloadRef("tacto.product-definition.v1", "workspace://controller/product.json"),
        )
        request = build_tacto_eda_request(
            manifest, "request-1", "export", options={"format": "ipc2581"}
        )
        self.assertEqual(request.project_id, manifest.project_id)
        self.assertEqual(request.design_ref, manifest.design_ref)
        self.assertEqual(request.operation, "export")

    def test_rejects_non_tacto_manifest_and_invalid_product(self):
        with self.assertRaisesRegex(TypeError, "Product"):
            build_tacto_project_manifest(
                {"product_id": "not-a-product"},
                PayloadRef("tacto.product-definition.v1", "workspace://product"),
            )
        from idiot.eda import DesignRef, ProjectManifest
        other = ProjectManifest(
            "p", "other", DesignRef("quenting.quantum", "q", "r1"),
            PayloadRef("quenting.netlist.v1", "workspace://q/netlist.json"),
        )
        with self.assertRaisesRegex(ValueError, "not a TACTO"):
            build_tacto_eda_request(other, "r", "drc")


if __name__ == "__main__":
    unittest.main()
