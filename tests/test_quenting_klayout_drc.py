import base64
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from idiot.quenting.chip_spec import build_two_qubit_transmon_reference
from idiot.quenting.layout_engine import compile_physical_layout
from idiot.quenting.pdk import PDKManifest, TechnologyLayer
from idiot.quenting.gdsii_writer import PhysicalLayerBinding, build_chip_spec_gdsii_export
from idiot.quenting.klayout_drc import run_klayout_drc


def _build():
    spec = build_two_qubit_transmon_reference()
    layout = compile_physical_layout(spec)
    pdk = PDKManifest(
        "test-process", "r1", "um",
        (TechnologyLayer("METAL", 1, 0, "conductor"),
         TechnologyLayer("JUNCTION", 2, 0, "junction")),
        "synthetic-test-fixture",
    )
    export = build_chip_spec_gdsii_export(
        layout, pdk,
        (PhysicalLayerBinding("metal", "METAL", "conductor"),
         PhysicalLayerBinding("junction", "JUNCTION", "junction")),
    )
    return layout, pdk, export


class KLayoutDRCExecutionTests(unittest.TestCase):
    def test_runs_host_configured_deck_and_binds_provenance(self):
        layout, pdk, export = _build()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            deck = root / "trusted.lydrc"
            deck.write_text("<klayout-macro/>", encoding="utf-8")
            output = root / "outputs"

            def fake_runner(argv, **kwargs):
                report_arg = next(item for item in argv if item.startswith("report="))
                Path(report_arg.split("=", 1)[1]).write_text("test-report", encoding="utf-8")
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

            result = run_klayout_drc(
                export, layout, pdk, deck, "klayout", output, runner=fake_runner,
            )
            self.assertEqual(result.status, "succeeded")
            self.assertEqual(result.provider_metadata["pdk_digest"], pdk.digest())
            self.assertEqual(result.provider_metadata["layout_digest"], layout.digest)
            self.assertEqual(result.provider_metadata["gdsii_byte_digest"], export.byte_digest)
            self.assertEqual(result.provider_metadata["drc_deck_sha256"], hashlib.sha256(deck.read_bytes()).hexdigest())
            self.assertTrue(result.output_artifacts)
            reports = result.provider_metadata["report_artifacts"]
            self.assertEqual(len(reports), 1)
            self.assertEqual(base64.b64decode(reports[0]["content_base64"]), b"test-report")
            self.assertEqual(reports[0]["sha256"], hashlib.sha256(b"test-report").hexdigest())

    def test_nonzero_deck_exit_is_failed_even_when_report_exists(self):
        layout, pdk, export = _build()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            deck = root / "trusted.lydrc"
            deck.write_text("<klayout-macro/>", encoding="utf-8")
            output = root / "outputs"

            def fake_runner(argv, **kwargs):
                report_arg = next(item for item in argv if item.startswith("report="))
                Path(report_arg.split("=", 1)[1]).write_text("partial-report", encoding="utf-8")
                return subprocess.CompletedProcess(argv, 1, stdout="", stderr="deck error")

            result = run_klayout_drc(
                export, layout, pdk, deck, "klayout", output, runner=fake_runner,
            )
            self.assertEqual(result.status, "failed")
            self.assertEqual(result.error_code, "klayout_drc_nonzero_exit")
            self.assertEqual(result.provider_metadata["exit_code"], 1)
            self.assertEqual(
                base64.b64decode(result.provider_metadata["report_artifacts"][0]["content_base64"]),
                b"partial-report",
            )

    def test_rejects_mismatched_pdk_before_running_tool(self):
        layout, pdk, export = _build()
        other = PDKManifest(
            "other-process", "r1", "um",
            (TechnologyLayer("METAL", 1, 0, "conductor"),
             TechnologyLayer("JUNCTION", 2, 0, "junction")),
            "different",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            deck = root / "trusted.lydrc"
            deck.write_text("<klayout-macro/>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "do not match"):
                run_klayout_drc(export, layout, other, deck, "klayout", root / "out")


if __name__ == "__main__":
    unittest.main()
