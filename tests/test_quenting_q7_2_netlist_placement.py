import unittest

from idiot.quenting import (
    NetConnection,
    Netlist,
    NetlistComponent,
    NetlistLayoutBinding,
    NetlistNet,
    NetlistPin,
    QuantumChipLayout,
    validate_netlist_placement,
)


def _netlist():
    components = (
        NetlistComponent("Q0", "transmon", (NetlistPin("coupling"),)),
        NetlistComponent("Q1", "transmon", (NetlistPin("coupling"),)),
        NetlistComponent("C01", "coupler", (
            NetlistPin("a"), NetlistPin("b")
        )),
    )
    nets = (
        NetlistNet("q0-c01", (
            NetConnection("Q0", "coupling"), NetConnection("C01", "a")
        )),
        NetlistNet("q1-c01", (
            NetConnection("Q1", "coupling"), NetConnection("C01", "b")
        )),
    )
    return Netlist("two-qubit-cell", components, nets)


def _layout():
    layout = QuantumChipLayout(100, 100, min_spacing_um=5)
    layout.place_qubit("Q0", 20, 50, diameter_um=20, kind="transmon")
    layout.place_qubit("Q1", 80, 50, diameter_um=20, kind="transmon")
    layout.connect("C01", "Q0", "Q1", width_um=3)
    return layout


def _bindings():
    return (
        NetlistLayoutBinding("Q0", "qubit", "Q0"),
        NetlistLayoutBinding("Q1", "qubit", "Q1"),
        NetlistLayoutBinding("C01", "coupler", "C01"),
    )


class NetlistPlacementBindingTests(unittest.TestCase):
    def test_complete_explicit_binding_resolves_existing_geometry(self):
        report = validate_netlist_placement(_netlist(), _layout(), _bindings())
        self.assertTrue(report.passed)
        self.assertEqual(len(report.bindings), 3)
        self.assertEqual(len(report.resolved_geometry), 3)
        resolved = {item["component_reference"]: item
                    for item in report.resolved_geometry}
        self.assertEqual(resolved["Q0"]["x_um"], 20.0)
        self.assertEqual(resolved["C01"]["source"], "Q0")
        self.assertEqual(resolved["C01"]["target"], "Q1")
        self.assertTrue(any("caller-declared" in warning for warning in report.warnings))

    def test_missing_and_unknown_component_bindings_fail_closed(self):
        bindings = (
            NetlistLayoutBinding("Q0", "qubit", "Q0"),
            NetlistLayoutBinding("Q404", "qubit", "Q1"),
        )
        report = validate_netlist_placement(_netlist(), _layout(), bindings)
        self.assertFalse(report.passed)
        codes = {item.code for item in report.errors}
        self.assertIn("unknown_component", codes)
        self.assertIn("missing_component_binding", codes)

    def test_unknown_geometry_and_duplicate_assignments_fail_closed(self):
        bindings = (
            NetlistLayoutBinding("Q0", "qubit", "Q0"),
            NetlistLayoutBinding("Q1", "qubit", "Q0"),
            NetlistLayoutBinding("C01", "coupler", "MISSING"),
            NetlistLayoutBinding("Q0", "qubit", "Q1"),
        )
        report = validate_netlist_placement(_netlist(), _layout(), bindings)
        self.assertFalse(report.passed)
        codes = {item.code for item in report.errors}
        self.assertIn("unknown_geometry", codes)
        self.assertIn("duplicate_geometry_binding", codes)
        self.assertIn("duplicate_component_binding", codes)

    def test_layout_geometry_violations_are_included(self):
        layout = QuantumChipLayout(30, 30, min_spacing_um=5)
        layout.place_qubit("Q0", 5, 5, diameter_um=20)
        layout.place_qubit("Q1", 8, 5, diameter_um=20)
        layout.connect("C01", "Q0", "Q1")
        report = validate_netlist_placement(_netlist(), layout, _bindings())
        self.assertFalse(report.passed)
        self.assertTrue(any(item.code.startswith("layout:") for item in report.errors))

    def test_netlist_connectivity_errors_block_placement_acceptance(self):
        invalid = Netlist(
            "broken",
            (NetlistComponent("Q0", "transmon", (NetlistPin("p"),)),),
            (NetlistNet("lonely", (NetConnection("Q0", "p"),)),),
        )
        layout = QuantumChipLayout(30, 30)
        layout.place_qubit("Q0", 15, 15)
        report = validate_netlist_placement(
            invalid, layout, (NetlistLayoutBinding("Q0", "qubit", "Q0"),)
        )
        self.assertFalse(report.passed)
        self.assertIn("invalid_netlist:underconnected_net",
                      {item.code for item in report.errors})

    def test_bindings_and_report_are_deterministic(self):
        first = validate_netlist_placement(_netlist(), _layout(), _bindings())
        second = validate_netlist_placement(
            _netlist(), _layout(), tuple(reversed(_bindings()))
        )
        self.assertEqual(first.as_dict(), second.as_dict())

    def test_invalid_binding_and_call_types_are_rejected(self):
        with self.assertRaises(ValueError):
            NetlistLayoutBinding("Q0", "pad", "P0")
        with self.assertRaises(TypeError):
            validate_netlist_placement(object(), _layout(), ())
        with self.assertRaises(TypeError):
            validate_netlist_placement(_netlist(), object(), ())
        with self.assertRaises(TypeError):
            validate_netlist_placement(_netlist(), _layout(), (object(),))


if __name__ == "__main__":
    unittest.main()
