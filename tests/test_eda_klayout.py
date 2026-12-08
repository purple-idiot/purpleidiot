import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from idiot.eda import (
    ArtifactRef, DesignRef, EDARequest, KLayoutBatchAdapter,
)


class KLayoutBatchAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.gds = self.root / "chip.gds"
        self.gds.write_bytes(b"GDSII fixture")
        self.input = ArtifactRef(
            "layout-input", "input", "application/octet-stream",
            "workspace://chip.gds", hashlib.sha256(self.gds.read_bytes()).hexdigest(),
            self.gds.stat().st_size,
        )
        self.deck = self.root / "trusted.drc"
        self.deck.write_text('source($input)\nreport("UEIF DRC", $report)\n', encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def resolver(self, artifact):
        return self.gds

    def request(self, operation, options=None, artifacts=None):
        return EDARequest(
            "request-" + operation, "project-1",
            DesignRef("tacto.silicon", "chip-1", "rev-1"),
            operation, tuple(artifacts or (self.input,)), options=options or {},
        )

    def test_inspect_runs_fixed_batch_script_and_registers_report(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            (Path(kwargs["cwd"]) / "layout-summary.json").write_text(
                '{"cell_count":2,"dbu":0.001}', encoding="utf-8"
            )
            return subprocess.CompletedProcess(argv, 0)

        adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out", self.resolver, runner=runner,
        )
        run_id = adapter.submit(self.request("layout.inspect"))
        self.assertEqual(adapter.status(run_id), "succeeded")
        self.assertIn("-b", calls[0][0])
        self.assertIn("-r", calls[0][0])
        self.assertFalse(calls[0][1].get("shell", True))
        result = adapter.result(run_id)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.output_artifacts[0].media_type, "application/json")
        self.assertIn(b'"cell_count":2', adapter.read_artifact(result.output_artifacts[0]))

    def test_convert_accepts_only_fixed_gds_or_oasis_target(self):
        def runner(argv, **kwargs):
            work = Path(kwargs["cwd"])
            (work / "converted.oas").write_bytes(b"OASIS output")
            (work / "layout-summary.json").write_text('{"output_format":".oas"}', encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0)

        adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out", self.resolver, runner=runner,
        )
        run_id = adapter.submit(self.request("layout.convert", {"format": "oasis"}))
        self.assertEqual(adapter.status(run_id), "succeeded")
        result = adapter.result(run_id)
        self.assertTrue(any(item.role == "output" for item in result.output_artifacts))
        bad = self.request("layout.convert", {"format": "python"})
        with self.assertRaisesRegex(ValueError, "format=gds or format=oasis"):
            adapter.validate(bad)

    def test_drc_uses_only_trusted_deck_and_treats_reported_violations_as_completed(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            report_arg = next(item for item in argv if item.startswith("report="))
            Path(report_arg.split("=", 1)[1]).write_bytes(b"DRC findings")
            return subprocess.CompletedProcess(argv, 1)

        adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out", self.resolver,
            drc_deck_path=self.deck, runner=runner,
        )
        run_id = adapter.submit(self.request("layout.drc"))
        self.assertEqual(adapter.status(run_id), "succeeded")
        argv, kwargs = calls[0]
        self.assertEqual(argv[1:4], ["-b", "-r", str(self.deck.resolve())])
        self.assertTrue(any(item.startswith("input=") for item in argv))
        self.assertTrue(any(item.startswith("report=") for item in argv))
        self.assertFalse(kwargs.get("shell", True))
        self.assertEqual(adapter.result(run_id).provider_metadata["exit_code"], 1)

    def test_drc_is_not_advertised_without_trusted_deck(self):
        adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out", self.resolver,
        )
        self.assertNotIn("layout.drc", adapter.capabilities.operations)
        with self.assertRaisesRegex(ValueError, "unsupported"):
            adapter.validate(self.request("layout.drc"))

    def test_native_input_count_and_extension_are_enforced(self):
        adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out", self.resolver,
        )
        bad_extension = self.root / "layout.txt"
        bad_extension.write_text("not a layout", encoding="utf-8")
        bad_artifact = ArtifactRef(
            "bad", "input", "application/octet-stream", "workspace://bad",
            hashlib.sha256(b"not a layout").hexdigest(), len(b"not a layout"),
        )
        bad_adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out2",
            lambda artifact: bad_extension,
        )
        with self.assertRaisesRegex(ValueError, "GDSII or OASIS"):
            bad_adapter.validate(self.request("layout.inspect", artifacts=(bad_artifact,)))
        second = ArtifactRef(
            "layout-input-2", "input", "application/octet-stream", "workspace://second",
            self.input.sha256, self.input.size_bytes,
        )
        with self.assertRaisesRegex(ValueError, "exactly one"):
            adapter.validate(self.request("layout.inspect", artifacts=(self.input, second)))

    def test_symlink_input_and_timeout_are_rejected(self):
        link = self.root / "link.gds"
        link.symlink_to(self.gds)
        adapter = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out", lambda artifact: link,
        )
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            adapter.validate(self.request("layout.inspect"))

        def timeout_runner(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

        timed = KLayoutBatchAdapter(
            self.root / "klayout", self.root / "out-timeout", self.resolver,
            drc_deck_path=self.deck, runner=timeout_runner,
        )
        run_id = timed.submit(self.request("layout.drc"))
        result = timed.result(run_id)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error_code, "klayout_timeout")


if __name__ == "__main__":
    unittest.main()
