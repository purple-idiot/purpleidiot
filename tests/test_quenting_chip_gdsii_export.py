import unittest

from idiot.quenting.chip_spec import (\n    ChipComponent, ChipSpecification, PhysicalPrimitive, build_two_qubit_transmon_reference,\n)
from idiot.quenting.layout_engine import compile_physical_layout
from idiot.quenting.pdk import PDKManifest, TechnologyLayer
from idiot.quenting.gdsii_writer import (
    PhysicalLayerBinding, build_chip_spec_gdsii_export,
)


def _pdk(units="um"):
    return PDKManifest(
        "test-process", "r1", units,
        (
            TechnologyLayer("METAL", 1, 0, "conductor"),
            TechnologyLayer("JUNCTION", 2, 0, "junction"),
        ),
        "synthetic-test-fixture",
    )


def _bindings():
    return (
        PhysicalLayerBinding("metal", "METAL", "conductor"),
        PhysicalLayerBinding("junction", "JUNCTION", "junction"),
    )


def _record_types(content):
    offset = 0
    types = []
    while offset < len(content):
        length = int.from_bytes(content[offset:offset + 2], "big")
        if length < 4 or length % 2 or offset + length > len(content):
            raise AssertionError("invalid GDSII record framing")
        types.append(content[offset + 2])
        offset += length
    if offset != len(content):
        raise AssertionError("GDSII stream ended between records")
    return types


class ChipSpecGDSIIExportTests(unittest.TestCase):
    def test_exports_all_reference_primitives_to_gdsii(self):
        spec = build_two_qubit_transmon_reference()
        layout = compile_physical_layout(spec)
        exported = build_chip_spec_gdsii_export(layout, _pdk(), _bindings())
        record_types = _record_types(exported.content)
        self.assertEqual(record_types[0], 0x00)  # HEADER
        self.assertEqual(record_types[-1], 0x04)  # ENDLIB
        self.assertEqual(record_types.count(0x08), 6)  # BOUNDARY
        self.assertEqual(record_types.count(0x09), 6)  # PATH
        self.assertEqual(exported.specification_digest, spec.digest())
        self.assertEqual(exported.pdk_digest, _pdk().digest())
        self.assertEqual(len(exported.byte_digest), 64)

    def test_exports_polygon_and_circle_primitives(self):
        spec = ChipSpecification(
            "primitive-fixture", "r1", "primitive export fixture", 100, 100,
            (ChipComponent("SHAPES", "other", (
                PhysicalPrimitive("triangle", "polygon", "metal",
                                  ((10, 10), (30, 10), (20, 30))),
                PhysicalPrimitive("round", "circle", "metal",
                                  ((60, 60),), radius_um=5),
            )),),
            (),
        )
        layout = compile_physical_layout(spec)
        exported = build_chip_spec_gdsii_export(
            layout, _pdk(), (PhysicalLayerBinding("metal", "METAL", "conductor"),)
        )
        self.assertEqual(_record_types(exported.content).count(0x08), 2)

    def test_requires_explicit_mapping_for_every_used_role(self):
        layout = compile_physical_layout(build_two_qubit_transmon_reference())
        with self.assertRaisesRegex(ValueError, "no explicit PDK layer binding"):
            build_chip_spec_gdsii_export(
                layout, _pdk(), (PhysicalLayerBinding("metal", "METAL", "conductor"),)
            )

    def test_rejects_mismatched_layer_purpose(self):
        layout = compile_physical_layout(build_two_qubit_transmon_reference())
        bindings = (
            PhysicalLayerBinding("metal", "METAL", "junction"),
            PhysicalLayerBinding("junction", "JUNCTION", "junction"),
        )
        with self.assertRaisesRegex(ValueError, "purpose does not match"):
            build_chip_spec_gdsii_export(layout, _pdk(), bindings)

    def test_rejects_non_micrometre_pdk_without_conversion(self):
        layout = compile_physical_layout(build_two_qubit_transmon_reference())
        with self.assertRaisesRegex(ValueError, "units to be um"):
            build_chip_spec_gdsii_export(layout, _pdk("nm"), _bindings())

    def test_rejects_tampered_layout_artifact(self):
        from dataclasses import replace
        layout = compile_physical_layout(build_two_qubit_transmon_reference())
        tampered = replace(layout, svg=layout.svg + " ")
        with self.assertRaisesRegex(ValueError, "digest does not match"):
            build_chip_spec_gdsii_export(tampered, _pdk(), _bindings())


if __name__ == "__main__":
    unittest.main()
