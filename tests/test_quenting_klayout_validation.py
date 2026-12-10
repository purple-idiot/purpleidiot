import json
import subprocess
import unittest
from pathlib import Path

from idiot.quenting.chip_spec import build_two_qubit_transmon_reference
from idiot.quenting.layout_engine import compile_physical_layout
from idiot.quenting.pdk import PDKManifest, TechnologyLayer
from idiot.quenting.gdsii_writer import PhysicalLayerBinding, build_chip_spec_gdsii_export
from idiot.quenting.klayout_validation import inspect_gdsii_with_klayout


def _export():
    spec = build_two_qubit_transmon_reference()
    layout = compile_physical_layout(spec)
    pdk = PDKManifest(
        "test-process", "r1", "um",
        (TechnologyLayer("METAL", 1, 0, "conductor"),
         TechnologyLayer("JUNCTION", 2, 0, "junction")),
        "synthetic-test-fixture",
    )
    bindings = (
        PhysicalLayerBinding("metal", "METAL", "conductor"),
        PhysicalLayerBinding("junction", "JUNCTION", "junction"),
    )
    return layout, build_chip_spec_gdsii_export(layout, pdk, bindings)


class KLayoutReadbackAdapterTests(unittest.TestCase):
    def test_uses_external_klayout_and_checks_cells_layers_and_shapes(self):
        layout, exported = _export()
        calls = []

        def fake_runner(argv, **kwargs):
            calls.append(argv)
            if argv[1] == "-v":
                return subprocess.CompletedProcess(argv, 0, stdout="KLayout 0.30.0", stderr="")
            report_arg = next(item for item in argv if item.startswith("report="))
            report_path = Path(report_arg.split("=", 1)[1])
            report_path.write_text(json.dumps({
                "dbu": 0.001,
                "cell_count": 1,
                "top_cells": [exported.cell_name],
                "layers": [
                    {"layer": 1, "datatype": 0, "shape_count": 10},
                    {"layer": 2, "datatype": 0, "shape_count": 2},
                ],
            }), encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        report = inspect_gdsii_with_klayout(
            exported, layout, executable="klayout", runner=fake_runner,
        )
        self.assertTrue(report.passed)
        self.assertEqual(report.tool_version, "KLayout 0.30.0")
        self.assertEqual(report.shape_count, layout.geometry_count)
        self.assertEqual(len(calls), 2)

    def test_rejects_wrong_klayout_shape_count(self):
        layout, exported = _export()

        def fake_runner(argv, **kwargs):
            if argv[1] == "-v":
                return subprocess.CompletedProcess(argv, 0, stdout="KLayout 0.30.0", stderr="")
            report_arg = next(item for item in argv if item.startswith("report="))
            report_path = Path(report_arg.split("=", 1)[1])
            report_path.write_text(json.dumps({
                "dbu": 0.001, "cell_count": 1,
                "top_cells": [exported.cell_name],
                "layers": [{"layer": 1, "datatype": 0, "shape_count": 11}],
            }), encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        with self.assertRaisesRegex(ValueError, "shape count"):
            inspect_gdsii_with_klayout(exported, layout, runner=fake_runner)


if __name__ == "__main__":
    unittest.main()
