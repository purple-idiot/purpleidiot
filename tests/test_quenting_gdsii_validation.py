import unittest
from dataclasses import replace

from idiot.quenting.chip_spec import build_two_qubit_transmon_reference
from idiot.quenting.layout_engine import compile_physical_layout
from idiot.quenting.pdk import PDKManifest, TechnologyLayer
from idiot.quenting.gdsii_writer import PhysicalLayerBinding, build_chip_spec_gdsii_export
from idiot.quenting.gdsii_validation import read_gdsii_stream, verify_chip_gdsii_export


def _pdk():
    return PDKManifest(
        "test-process", "r1", "um",
        (
            TechnologyLayer("METAL", 1, 0, "conductor"),
            TechnologyLayer("JUNCTION", 2, 0, "junction"),
        ),
        "synthetic-test-fixture",
    )


def _export():
    spec = build_two_qubit_transmon_reference()
    layout = compile_physical_layout(spec)
    pdk = _pdk()
    bindings = (
        PhysicalLayerBinding("metal", "METAL", "conductor"),
        PhysicalLayerBinding("junction", "JUNCTION", "junction"),
    )
    return layout, build_chip_spec_gdsii_export(layout, pdk, bindings)


class GDSIIReadbackTests(unittest.TestCase):
    def test_readback_matches_export_manifest_and_source_geometry(self):
        layout, exported = _export()
        report = verify_chip_gdsii_export(exported, layout)
        self.assertTrue(report.passed)
        self.assertEqual(report.cell_names, (exported.cell_name,))
        self.assertEqual(report.boundary_count, 6)
        self.assertEqual(report.path_count, 6)
        self.assertEqual(report.byte_digest, exported.byte_digest)
        self.assertEqual(report.layers, ((1, 0), (2, 0)))

    def test_rejects_truncated_record(self):
        _, exported = _export()
        with self.assertRaisesRegex(ValueError, "extends beyond"):
            read_gdsii_stream(b"\\xff\\xfe" + exported.content[2:])

    def test_rejects_modified_export_bytes(self):
        layout, exported = _export()
        tampered = replace(exported, content=exported.content[:-1] + b"\x00")
        with self.assertRaises(ValueError):
            verify_chip_gdsii_export(tampered, layout)

    def test_rejects_export_bound_to_different_layout(self):
        layout, exported = _export()
        other = compile_physical_layout(build_two_qubit_transmon_reference(revision="r2"))
        with self.assertRaisesRegex(ValueError, "different layout"):
            verify_chip_gdsii_export(exported, other)


if __name__ == "__main__":
    unittest.main()
