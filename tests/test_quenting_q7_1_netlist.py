import unittest

from idiot.quenting import (
    NETLIST_SCHEMA_VERSION,
    NetConnection,
    Netlist,
    NetlistComponent,
    NetlistNet,
    NetlistPin,
    NetlistPort,
)


def _example_netlist():
    resistor = NetlistComponent(
        "R1", "resistor",
        (NetlistPin("A"), NetlistPin("B")),
        {"value_ohm": 1000, "tolerance": "1%"},
    )
    capacitor = NetlistComponent(
        "C1", "capacitor",
        (NetlistPin("1"), NetlistPin("2")),
        {"value_farad": 1e-9},
    )
    nets = (
        NetlistNet("input", (NetConnection("R1", "A"),), "signal"),
        NetlistNet("output", (
            NetConnection("R1", "B"), NetConnection("C1", "1")
        ), "signal"),
        NetlistNet("ground", (NetConnection("C1", "2"),), "ground"),
    )
    ports = (
        NetlistPort("IN", "input", "input"),
        NetlistPort("OUT", "output", "output"),
        NetlistPort("GND", "inout", "ground"),
    )
    return Netlist("resistor-capacitor-demo", (resistor, capacitor), nets, ports)


class TechnologyNeutralNetlistTests(unittest.TestCase):
    def test_valid_netlist_checks_component_pin_and_port_connectivity(self):
        netlist = _example_netlist()
        report = netlist.validate()
        self.assertTrue(report.passed)
        self.assertEqual(report.component_count, 2)
        self.assertEqual(report.net_count, 3)
        self.assertEqual(report.port_count, 3)
        self.assertEqual(report.errors, ())
        self.assertTrue(any("PDK" in warning for warning in report.warnings))

    def test_schema_roundtrip_and_digest_are_stable(self):
        netlist = _example_netlist()
        restored = Netlist.from_dict(netlist.as_dict())
        self.assertEqual(restored.name, netlist.name)
        self.assertEqual(restored.as_dict(), netlist.as_dict())
        self.assertEqual(restored.digest(), netlist.digest())
        self.assertEqual(len(netlist.digest()), 64)
        self.assertEqual(netlist.as_dict()["schema_version"], NETLIST_SCHEMA_VERSION)

    def test_canonical_representation_is_independent_of_insertion_order(self):
        first = _example_netlist()
        second = Netlist(
            first.name,
            tuple(reversed(first.components)),
            tuple(reversed(first.nets)),
            tuple(reversed(first.ports)),
        )
        self.assertEqual(first.canonical_json(), second.canonical_json())
        self.assertEqual(first.digest(), second.digest())

    def test_unknown_components_pins_ports_and_underconnected_nets_fail(self):
        netlist = Netlist(
            "invalid",
            (NetlistComponent("U1", "block", (NetlistPin("A"),)),),
            (
                NetlistNet("bad_component", (NetConnection("U404", "A"),)),
                NetlistNet("bad_pin", (NetConnection("U1", "MISSING"),)),
                NetlistNet("lonely", (NetConnection("U1", "A"),)),
            ),
            (NetlistPort("ORPHAN", "input", "missing_net"),),
        )
        report = netlist.validate()
        self.assertFalse(report.passed)
        codes = {issue.code for issue in report.errors}
        self.assertIn("unknown_component", codes)
        self.assertIn("unknown_pin", codes)
        self.assertIn("underconnected_net", codes)
        self.assertIn("unknown_port_net", codes)

    def test_duplicate_references_connections_and_multiple_net_assignments_fail(self):
        component = NetlistComponent(
            "U1", "block", (NetlistPin("A"), NetlistPin("B"))
        )
        netlist = Netlist(
            "duplicates",
            (component, component),
            (
                NetlistNet("N1", (
                    NetConnection("U1", "A"),
                    NetConnection("U1", "A"),
                    NetConnection("U1", "B"),
                )),
                NetlistNet("N1", (NetConnection("U1", "A"),)),
                NetlistNet("N2", (NetConnection("U1", "A"), NetConnection("U1", "B"))),
            ),
            (
                NetlistPort("P1", "input", "N1"),
                NetlistPort("P1", "output", "N1"),
            ),
        )
        codes = {issue.code for issue in netlist.validate().errors}
        self.assertIn("duplicate_component", codes)
        self.assertIn("duplicate_net", codes)
        self.assertIn("duplicate_port", codes)
        self.assertIn("duplicate_connection", codes)
        self.assertIn("pin_multiple_nets", codes)

    def test_invalid_properties_and_schema_documents_are_rejected(self):
        with self.assertRaises(ValueError):
            NetlistComponent("U1", "block", (), {"bad": float("nan")})
        with self.assertRaises(ValueError):
            NetlistPin("A", "tri_state")
        with self.assertRaises(ValueError):
            NetlistPort("P", "passive", "N")
        with self.assertRaises(ValueError):
            Netlist("bad", (), (), schema_version="99.0")
        with self.assertRaises(ValueError):
            Netlist.from_dict({"name": "missing-schema", "components": [],
                               "nets": [], "ports": []})
        with self.assertRaises(ValueError):
            Netlist.from_dict({
                "schema_version": "1.0", "name": "extra",
                "components": [], "nets": [], "ports": [], "unknown": True,
            })


if __name__ == "__main__":
    unittest.main()
