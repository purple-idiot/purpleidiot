"""Independent integration checks for layout crossing/connectivity handling."""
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


def _crossing_fixture(reverse=False):
    layout = QuantumChipLayout(100, 100, min_spacing_um=2)
    sites = (("Q0", 10, 10), ("Q1", 90, 90),
             ("Q2", 10, 90), ("Q3", 90, 10))
    links = (("C0", "Q0", "Q1"), ("C1", "Q2", "Q3"))
    for reference, x, y in reversed(sites) if reverse else sites:
        layout.place_qubit(reference, x, y, diameter_um=4,
                           kind="transmon")
    for reference, source, target in reversed(links) if reverse else links:
        layout.connect(reference, source, target, width_um=1)

    components = tuple(
        [NetlistComponent("Q{}".format(index), "transmon",
                          (NetlistPin("coupling"),)) for index in range(4)]
        + [NetlistComponent("C{}".format(index), "coupler",
                            (NetlistPin("a"), NetlistPin("b")))
           for index in range(2)]
    )
    nets = tuple(
        NetlistNet("net-{}-{}".format(index, endpoint), (
            NetConnection(qubit, "coupling"), NetConnection("C{}".format(index), endpoint)
        ))
        for index, (source, target) in enumerate((("Q0", "Q1"), ("Q2", "Q3")))
        for qubit, endpoint in ((source, "a"), (target, "b"))
    )
    netlist = Netlist("independent-crossing-fixture", components, nets)
    bindings = tuple(
        [NetlistLayoutBinding("Q{}".format(index), "qubit", "Q{}".format(index))
         for index in range(4)]
        + [NetlistLayoutBinding("C{}".format(index), "coupler", "C{}".format(index))
           for index in range(2)]
    )
    return layout, netlist, bindings


class IndependentLayoutConnectivityTests(unittest.TestCase):
    def test_unrelated_centerline_crossing_blocks_netlist_placement(self):
        layout, netlist, bindings = _crossing_fixture()
        report = validate_netlist_placement(netlist, layout, bindings)
        self.assertFalse(report.passed)
        crossing_errors = [item for item in report.errors
                           if item.code == "layout:COUPLER_CROSSING"]
        self.assertEqual(len(crossing_errors), 1)
        self.assertEqual(crossing_errors[0].objects, ("C0", "C1"))

    def test_crossing_report_is_stable_under_input_order(self):
        first_layout, first_netlist, first_bindings = _crossing_fixture()
        second_layout, second_netlist, second_bindings = _crossing_fixture(reverse=True)
        first = validate_netlist_placement(first_netlist, first_layout,
                                           first_bindings).as_dict()
        second = validate_netlist_placement(second_netlist, second_layout,
                                            second_bindings).as_dict()
        self.assertEqual(first, second)

    def test_shared_logical_qubit_endpoint_is_not_a_false_crossing(self):
        layout = QuantumChipLayout(100, 100, min_spacing_um=2)
        for reference, x, y in (("Q0", 50, 50), ("Q1", 10, 10),
                                ("Q2", 90, 10)):
            layout.place_qubit(reference, x, y, diameter_um=4)
        layout.connect("C0", "Q0", "Q1")
        layout.connect("C1", "Q0", "Q2")
        report = layout.check()
        self.assertFalse(any(item.code == "COUPLER_CROSSING"
                             for item in report.violations))


if __name__ == "__main__":
    unittest.main()
