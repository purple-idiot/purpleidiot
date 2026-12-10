import unittest

from idiot.quenting import QuantumChipLayout


class LayoutCrossingTests(unittest.TestCase):
    def crossing_layout(self, reverse=False):
        layout = QuantumChipLayout(100, 100, min_spacing_um=2)
        sites = [("Q0", 10, 10), ("Q1", 90, 90),
                 ("Q2", 10, 90), ("Q3", 90, 10)]
        for identifier, x, y in sites:
            layout.place_qubit(identifier, x, y, diameter_um=4)
        links = [("C0", "Q0", "Q1"), ("C1", "Q2", "Q3")]
        for identifier, source, target in reversed(links) if reverse else links:
            layout.connect(identifier, source, target)
        return layout

    def test_reports_crossing_unrelated_coupler_centerlines(self):
        report = self.crossing_layout().check()
        crossings = [item for item in report.violations
                     if item.code == "COUPLER_CROSSING"]
        self.assertEqual(len(crossings), 1)
        self.assertEqual(crossings[0].objects, ("C0", "C1"))
        self.assertFalse(report.passed)

    def test_report_is_stable_under_insertion_order(self):
        first = self.crossing_layout().check().as_dict()
        second = self.crossing_layout(reverse=True).check().as_dict()
        self.assertEqual(first, second)

    def test_shared_logical_endpoint_is_not_flagged_as_crossing(self):
        layout = QuantumChipLayout(100, 100, min_spacing_um=2)
        layout.place_qubit("Q0", 50, 50, diameter_um=4)
        layout.place_qubit("Q1", 10, 10, diameter_um=4)
        layout.place_qubit("Q2", 90, 10, diameter_um=4)
        layout.connect("C0", "Q0", "Q1")
        layout.connect("C1", "Q0", "Q2")
        report = layout.check()
        self.assertFalse(any(item.code == "COUPLER_CROSSING"
                             for item in report.violations))


if __name__ == "__main__":
    unittest.main()
