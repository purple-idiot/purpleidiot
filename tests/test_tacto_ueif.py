import hashlib
import unittest

from idiot.eda import PayloadRef
from idiot.tacto.models import Product, ProductRequirement, ProductRevision
from idiot.tacto.ueif import (
    TACTO_DOMAIN,
    build_tacto_eda_request,
    build_tacto_project_manifest,
    serialize_tacto_product_document,
    attach_tacto_native_artifact,
)
from idiot.eda import MemoryArtifactRegistry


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


    def test_attaches_native_artifact_to_exact_tacto_revision_and_registers_provenance(self):
        product = self.make_product(with_revision=True)
        payload = serialize_tacto_product_document(product)
        payload_ref = PayloadRef(
            "tacto.product-definition.v1",
            "workspace://eda/payloads/{}.json".format(hashlib.sha256(payload).hexdigest()),
        )
        manifest = build_tacto_project_manifest(product, payload_ref)
        class Workspace:
            def get_project(self, project_id):
                return {
                    "project_id": project_id, "domain": TACTO_DOMAIN,
                    "manifest": manifest.as_dict(),
                }
            def attach_native_artifact(self, project_id, artifact_id, media_type, content, suffix):
                digest = hashlib.sha256(content).hexdigest()
                return {
                    "artifact_id": artifact_id, "role": "input",
                    "media_type": media_type,
                    "location": "workspace://eda/artifacts/{}.{}".format(digest, suffix),
                    "sha256": digest, "size_bytes": len(content),
                }

        registry = MemoryArtifactRegistry()
        native_bytes = b"TACTO-host-owned-native-cad-fixture"
        record = attach_tacto_native_artifact(
            Workspace(), product.product_id, product, "board-r1",
            "application/vnd.kicad.pcb", native_bytes, "kicad_pcb",
            "TACTO CAD", "host-2026.1", "kicad_pcb", "20250114",
            "2026-12-09T12:00:00Z", registry,
        )
        self.assertEqual(record.design_ref, manifest.design_ref)
        self.assertEqual(record.artifact_ref.sha256, hashlib.sha256(native_bytes).hexdigest())
        self.assertEqual(registry.get("board-r1"), record)

    def test_native_artifact_handoff_rejects_wrong_domain_before_attaching(self):
        product = self.make_product(with_revision=True)
        payload = serialize_tacto_product_document(product)
        payload_ref = PayloadRef(
            "tacto.product-definition.v1",
            "workspace://eda/payloads/{}.json".format(hashlib.sha256(payload).hexdigest()),
        )
        manifest = build_tacto_project_manifest(product, payload_ref)
        class Workspace:
            def get_project(self, project_id):
                return {
                    "project_id": project_id, "domain": "quenting.quantum",
                    "manifest": manifest.as_dict(),
                }
            def attach_native_artifact(self, *args):
                raise AssertionError("must reject before attaching bytes")
        with self.assertRaisesRegex(ValueError, "identity or immutable revision"):
            attach_tacto_native_artifact(
                Workspace(), product.product_id, product, "board-r1",
                "application/octet-stream", b"native", "gds",
                "TACTO CAD", "1.0", "gdsii", "1", "2026-12-09T12:00:00Z",
                MemoryArtifactRegistry(),
            )


if __name__ == "__main__":
    unittest.main()
