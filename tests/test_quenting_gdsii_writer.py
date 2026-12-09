import hashlib
import struct
import unittest

from idiot.quenting import (
    GDSIIGeometryWriterAdapter, GeometryExportRequest, GeometryExportRunner,
    GeometryLayerBinding, PDKManifest, QuantumChipLayout, TechnologyLayer,
    validate_layout_geometry,
)
from idiot.quenting.gdsii_writer import build_gdsii_bytes


class GDSIIGeometryWriterTests(unittest.TestCase):
    def setUp(self):
        self.pdk = PDKManifest(
            "test-pdk", "r1", "um",
            (
                TechnologyLayer("qubit-metal", 1, 0, "drawing"),
                TechnologyLayer("coupler-metal", 2, 0, "drawing"),
            ),
            "test fixture only",
        )
        layout = QuantumChipLayout(100, 50, min_spacing_um=5)
        layout.place_qubit("Q0", 20, 25, 10)
        layout.place_qubit("Q1", 80, 25, 10)
        layout.connect("C0", "Q0", "Q1", 2)
        report = validate_layout_geometry(
            "design-1", "rev-1", layout, self.pdk,
            (
                GeometryLayerBinding("qubit", "qubit-metal", "drawing"),
                GeometryLayerBinding("coupler", "coupler-metal", "drawing"),
            ),
        )
        self.assertTrue(report.passed, report.as_dict())
        self.request = GeometryExportRequest("test-export", "gdsii", report)

    def test_emits_gdsii_stream_with_boundary_and_path_records(self):
        content = build_gdsii_bytes(self.request, self.pdk)
        self.assertGreater(len(content), 100)
        self.assertEqual(struct.unpack(">HBB", content[:4]), (6, 0x00, 2))
        records = []
        offset = 0
        while offset < len(content):
            length, record_type, data_type = struct.unpack(">HBB", content[offset:offset + 4])
            self.assertGreaterEqual(length, 4)
            self.assertEqual(length % 2, 0)
            records.append((record_type, data_type, content[offset + 4:offset + length]))
            offset += length
        self.assertEqual(offset, len(content))
        types = [item[0] for item in records]
        self.assertIn(0x08, types)  # BOUNDARY
        self.assertIn(0x09, types)  # PATH
        self.assertEqual(types[-2:], [0x07, 0x04])  # ENDSTR, ENDLIB
        self.assertEqual(types.count(0x08), 2)
        self.assertEqual(types.count(0x09), 1)
        units = next(payload for kind, _, payload in records if kind == 0x03)
        self.assertEqual(len(units), 16)
        self.assertEqual(hashlib.sha256(content).hexdigest(), hashlib.sha256(bytes(content)).hexdigest())

    def test_adapter_integrates_with_geometry_export_runner_and_host_sink(self):
        stored = {}
        def sink(name, content):
            stored[name] = content
            return "host-artifacts://" + name
        adapter = GDSIIGeometryWriterAdapter(self.pdk, sink)
        report = GeometryExportRunner().run(self.request, adapter)
        self.assertTrue(report.accepted, report.errors)
        self.assertTrue(report.exported)
        self.assertEqual(report.artifact.sha256, hashlib.sha256(stored["test-export.gds"]).hexdigest())
        self.assertEqual(report.artifact.location, "host-artifacts://test-export.gds")

    def test_rejects_mismatched_pdk_manifest(self):
        other = PDKManifest(
            "other-pdk", "r1", "um",
            (TechnologyLayer("qubit-metal", 1, 0, "drawing"),
             TechnologyLayer("coupler-metal", 2, 0, "drawing")),
            "different fixture",
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_gdsii_bytes(self.request, other)


if __name__ == "__main__":
    unittest.main()
