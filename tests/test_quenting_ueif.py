import unittest

from idiot.eda import PayloadRef
from idiot.quenting.netlist import (
    NetConnection, Netlist, NetlistComponent, NetlistNet, NetlistPin,
)
from idiot.quenting.ueif import (
    QUENTING_DOMAIN,
    build_quenting_eda_request,
    build_quenting_project_manifest,
    serialize_quenting_netlist,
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


if __name__ == "__main__":
    unittest.main()
