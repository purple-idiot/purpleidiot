import unittest

from idiot.quenting.chip_spec import build_two_qubit_transmon_reference
from idiot.quenting.layout_engine import compile_physical_layout, validate_physical_geometry


class PhysicalLayoutCompilerTests(unittest.TestCase):
    def test_compiles_deterministic_json_and_svg(self):
        spec = build_two_qubit_transmon_reference()
        first = compile_physical_layout(spec)
        second = compile_physical_layout(spec)
        self.assertEqual(first.canonical_json, second.canonical_json)
        self.assertEqual(first.svg, second.svg)
        self.assertEqual(first.digest, second.digest)
        self.assertIn("Q0", first.svg)
        self.assertGreater(first.geometry_count, 10)

    def test_report_binds_exact_specification_digest(self):
        spec = build_two_qubit_transmon_reference()
        report = validate_physical_geometry(spec)
        self.assertTrue(report.passed)
        self.assertEqual(report.specification_digest, spec.digest())
        self.assertIn("not_pdk_drc", report.as_dict()["scope"])

    def test_rejects_self_intersecting_polygon(self):
        from idiot.quenting.chip_spec import ChipComponent, ChipSpecification, PhysicalPrimitive
        shape = PhysicalPrimitive(
            "bowtie", "polygon", "metal",
            ((10, 10), (30, 30), (10, 30), (30, 10)),
        )
        spec = ChipSpecification("bad", "r1", "bad polygon", 100, 100,
                                 (ChipComponent("C", "other", (shape,)),), ())
        with self.assertRaisesRegex(ValueError, "valid structural geometry"):
            compile_physical_layout(spec)

    def test_rejects_zero_area_polygon(self):
        from idiot.quenting.chip_spec import ChipComponent, ChipSpecification, PhysicalPrimitive
        shape = PhysicalPrimitive(
            "flat", "polygon", "metal",
            ((10, 10), (20, 20), (30, 30)),
        )
        spec = ChipSpecification("bad", "r1", "flat polygon", 100, 100,
                                 (ChipComponent("C", "other", (shape,)),), ())
        self.assertFalse(validate_physical_geometry(spec).passed)


if __name__ == "__main__":
    unittest.main()
