import unittest

from idiot.eda import PayloadRef
from idiot.quenting.geometry_export import (
    GeometryExportArtifact, GeometryExportCapabilities, GeometryExportReport,
    GeometryExportRequest, GeometryExportResult, GeometryExportRunner,
    GeometryValidationReport,
)
from idiot.quenting.netlist import (
    NetConnection, Netlist, NetlistComponent, NetlistNet, NetlistPin,
)
from idiot.quenting.ueif import (
    QUENTING_DOMAIN,
    build_quenting_eda_request,
    build_quenting_project_manifest,
    serialize_quenting_netlist,
    attach_quenting_geometry_export,
)


def make_netlist():
    return Netlist(
        "Two-qubit logical netlist",
        (
            NetlistComponent("q0", "qubit", (NetlistPin("out", "output"),)),
            NetlistComponent("q1", "qubit", (NetlistPin("in", "input"),)),
        ),
        (
            NetlistNet("coupling-0", (
                NetConnection("q0", "out"),
                NetConnection("q1", "in"),
            )),
        ),
    )


class QuentingUEIFBridgeTests(unittest.TestCase):
    def test_builds_project_from_validated_netlist(self):
        netlist = make_netlist()
        manifest = build_quenting_project_manifest(
            netlist,
            "quantum-project-1",
            "chip-01",
            "layout-r3",
            PayloadRef("quenting.logical-netlist.v1", "workspace://chip-01/netlist.json"),
            metadata={"workspace": "local"},
        )
        self.assertEqual(manifest.project_id, "quantum-project-1")
        self.assertEqual(manifest.design_ref.domain, QUENTING_DOMAIN)
        self.assertEqual(manifest.design_ref.design_id, "chip-01")
        self.assertEqual(manifest.design_ref.revision, "layout-r3")
        self.assertEqual(manifest.design_ref.content_digest, netlist.digest())
        self.assertEqual(
            serialize_quenting_netlist(netlist),
            netlist.canonical_json().encode("utf-8"),
        )
        self.assertEqual(manifest.metadata["quenting"]["logical_validation_scope"], "logical_connectivity_only")
        self.assertEqual(manifest.metadata["host"]["workspace"], "local")

    def test_builds_request_from_quenting_manifest(self):
        manifest = build_quenting_project_manifest(
            make_netlist(), "project-1", "chip-01", "r1",
            PayloadRef("quenting.logical-netlist.v1", "workspace://chip-01/netlist.json"),
        )
        request = build_quenting_eda_request(
            manifest, "request-1", "drc", options={"rule_deck": "caller-selected"}
        )
        self.assertEqual(request.design_ref, manifest.design_ref)
        self.assertEqual(request.operation, "drc")

    def test_rejects_invalid_logical_netlist(self):
        invalid = Netlist(
            "Invalid",
            (NetlistComponent("q0", "qubit", (NetlistPin("out", "output"),)),),
            (NetlistNet("dangling", (NetConnection("q0", "out"),)),),
        )
        with self.assertRaisesRegex(ValueError, "logical connectivity"):
            build_quenting_project_manifest(
                invalid, "p", "chip", "r1",
                PayloadRef("quenting.logical-netlist.v1", "workspace://chip/netlist.json"),
            )

    def test_rejects_wrong_domain_manifest_and_wrong_input_type(self):
        from idiot.eda import DesignRef, ProjectManifest
        other = ProjectManifest(
            "p", "other", DesignRef("tacto.product", "p", "r1"),
            PayloadRef("tacto.product-definition.v1", "workspace://p/product.json"),
        )
        with self.assertRaisesRegex(ValueError, "not a Quenting"):
            build_quenting_eda_request(other, "r", "drc")
        with self.assertRaisesRegex(TypeError, "Netlist"):
            build_quenting_project_manifest(
                {"name": "not a netlist"}, "p", "chip", "r1",
                PayloadRef("quenting.logical-netlist.v1", "workspace://chip/netlist.json"),
            )



    def test_verified_geometry_export_is_attached_to_matching_quenting_project(self):
        import hashlib

        content = b"synthetic-gds-export-fixture-not-a-real-mask-layout"
        validation = GeometryValidationReport(
            True, "chip-01", "layout-r3", "test-pdk", "r1",
            "a" * 64, "b" * 64, (), (), (), (),
        )
        request = GeometryExportRequest("export-01", "gdsii", validation)
        artifact = GeometryExportArtifact(
            "chip-layout.gds", "trusted-export-store://chip-layout.gds",
            "application/octet-stream", hashlib.sha256(content).hexdigest(),
        )
        capabilities = GeometryExportCapabilities(
            "test.geometry-export", "1.0", "Test Geometry Writer", "2026.1",
            ("gdsii",),
        )

        class FakeGeometryExportAdapter:
            @property
            def capabilities(self):
                return capabilities

            def run(self, submitted):
                return GeometryExportResult(
                    submitted.output_format, capabilities.adapter_id,
                    capabilities.adapter_version, capabilities.tool_name,
                    capabilities.tool_version, submitted.digest(),
                    "exported", artifact,
                )

        report = GeometryExportRunner().run(request, FakeGeometryExportAdapter())
        self.assertTrue(report.accepted)
        self.assertTrue(report.exported)

        class FakeUEIFWorkspace:
            def __init__(self):
                self.attached = None

            def get_project(self, project_id):
                return {
                    "project_id": project_id,
                    "domain": QUENTING_DOMAIN,
                    "manifest": {"design_ref": {
                        "domain": QUENTING_DOMAIN,
                        "design_id": "chip-01",
                        "revision": "layout-r3",
                    }},
                }

            def attach_native_artifact(self, project_id, artifact_id, media_type, data, suffix):
                self.attached = (project_id, artifact_id, media_type, data, suffix)
                return {"artifact_id": artifact_id, "sha256": hashlib.sha256(data).hexdigest()}

        workspace = FakeUEIFWorkspace()
        attached = attach_quenting_geometry_export(
            workspace, "quenting-project-01", request, report,
            lambda exported: content,
        )
        self.assertEqual(attached["sha256"], artifact.sha256)
        self.assertEqual(workspace.attached[0], "quenting-project-01")
        self.assertEqual(workspace.attached[2], "application/octet-stream")
        self.assertEqual(workspace.attached[3], content)
        self.assertEqual(workspace.attached[4], "gds")
        self.assertTrue(workspace.attached[1].startswith("quenting-geometry-"))

    def test_geometry_export_handoff_rejects_digest_and_design_mismatches(self):
        import hashlib

        content = b"synthetic-oasis-fixture"
        validation = GeometryValidationReport(
            True, "chip-01", "layout-r3", "test-pdk", "r1",
            "a" * 64, "b" * 64, (), (), (), (),
        )
        request = GeometryExportRequest("export-02", "oasis", validation)
        artifact = GeometryExportArtifact(
            "chip-layout.oas", "trusted-export-store://chip-layout.oas",
            "application/octet-stream", hashlib.sha256(content).hexdigest(),
        )
        report = GeometryExportReport(
            True, True, "exported", request.digest(), artifact, (), (),
        )

        class FakeWorkspace:
            def __init__(self, design_id="chip-01", domain=QUENTING_DOMAIN):
                self.domain = domain
                self.design_id = design_id

            def get_project(self, project_id):
                return {"domain": self.domain, "manifest": {"design_ref": {
                    "domain": self.domain, "design_id": self.design_id,
                    "revision": "layout-r3",
                }}}

            def attach_native_artifact(self, *args):
                raise AssertionError("mismatched handoff must not attach")

        with self.assertRaisesRegex(ValueError, "SHA-256"):
            attach_quenting_geometry_export(
                FakeWorkspace(), "p", request, report, lambda exported: b"tampered",
            )
        with self.assertRaisesRegex(ValueError, "identity"):
            attach_quenting_geometry_export(
                FakeWorkspace(design_id="different-chip"), "p", request, report,
                lambda exported: content,
            )
        with self.assertRaisesRegex(ValueError, "does not match its request"):
            wrong_report = GeometryExportReport(
                True, True, "exported", "c" * 64, artifact, (), (),
            )
            attach_quenting_geometry_export(
                FakeWorkspace(), "p", request, wrong_report, lambda exported: content,
            )

if __name__ == "__main__":
    unittest.main()
