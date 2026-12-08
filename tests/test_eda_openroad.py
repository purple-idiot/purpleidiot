import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from idiot.eda import (
    ArtifactRef, DesignRef, EDARequest, OpenROADFlowAdapter,
)


class OpenROADFlowAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.platform = self.root / "platform"
        (self.platform / "tech").mkdir(parents=True)
        (self.platform / "cells").mkdir()
        (self.platform / "lib").mkdir()
        for rel in ("tech/tech.lef", "cells/stdcells.lef", "lib/stdcells.lib"):
            (self.platform / rel).write_text("fixture\n", encoding="utf-8")
        self.manifest = self.platform / "platform.json"
        self.manifest.write_text(json.dumps({
            "top": "top",
            "site": "core",
            "tech_lef": "tech/tech.lef",
            "cell_lefs": ["cells/stdcells.lef"],
            "liberty_files": ["lib/stdcells.lib"],
            "die_area": [0, 0, 1000, 1000],
            "core_area": [10, 10, 990, 990],
        }), encoding="utf-8")
        self.verilog = self.root / "top.v"
        self.verilog.write_text("module top(input a, output y); assign y = a; endmodule\n", encoding="utf-8")
        self.sdc = self.root / "top.sdc"
        self.sdc.write_text("create_clock -period 10 [get_ports a]\n", encoding="utf-8")
        self.artifacts = (
            ArtifactRef("v", "input", "application/vnd.yosys.verilog",
                        "workspace://top.v", hashlib.sha256(self.verilog.read_bytes()).hexdigest(),
                        self.verilog.stat().st_size),
            ArtifactRef("sdc", "input", "application/vnd.openroad.sdc",
                        "workspace://top.sdc", hashlib.sha256(self.sdc.read_bytes()).hexdigest(),
                        self.sdc.stat().st_size),
        )

    def tearDown(self):
        self.temp.cleanup()

    def request(self, artifacts=None, options=None):
        return EDARequest(
            "openroad-request", "project-1",
            DesignRef("quenting.digital_asic", "design-1", "rev-1"),
            "physical_design.run", artifacts or self.artifacts, options=options or {},
        )

    def adapter(self, runner, resolver=None, manifest=None):
        lookup = {"v": self.verilog, "sdc": self.sdc}
        return OpenROADFlowAdapter(
            self.root / "openroad", self.platform, manifest or self.manifest,
            self.root / "outputs", resolver or (lambda artifact: lookup[artifact.artifact_id]),
            runner=runner,
        )

    def test_fixed_flow_script_and_artifacts(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            work = Path(kwargs["cwd"])
            (work / "design.def").write_text("VERSION 5.8 ;\n", encoding="utf-8")
            (work / "design.v").write_text("module top; endmodule\n", encoding="utf-8")
            (work / "timing.rpt").write_text("slack 0.1\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0)

        adapter = self.adapter(runner)
        job = adapter.submit(self.request())
        self.assertEqual(adapter.status(job), "succeeded")
        argv, kwargs = calls[0]
        self.assertEqual(argv[1], "-exit")
        self.assertFalse(kwargs.get("shell", True))
        script = (Path(kwargs["cwd"]) / "run.tcl").read_text(encoding="utf-8")
        self.assertIn("read_verilog", script)
        self.assertIn("make_tracks", script)
        self.assertIn("global_placement", script)
        self.assertIn("check_placement", script)
        self.assertIn("timing.rpt", script)
        self.assertIn("detailed_route", script)
        self.assertIn("estimate_parasitics -global_routing", script)
        self.assertNotIn("exec ", script)
        result = adapter.result(job)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(len(result.output_artifacts), 3)
        output = next(item for item in result.output_artifacts if item.media_type == "application/vnd.openroad.def")
        self.assertIn(b"VERSION", adapter.read_artifact(output))

    def test_request_options_and_missing_inputs_fail_closed(self):
        adapter = self.adapter(lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0))
        with self.assertRaisesRegex(ValueError, "does not accept"):
            adapter.validate(self.request(options={"tcl": "exec touch /tmp/pwned"}))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            adapter.validate(self.request(artifacts=self.artifacts[:1]))

    def test_platform_manifest_rejects_unknown_keys_and_bad_paths(self):
        bad = self.platform / "bad.json"
        data = json.loads(self.manifest.read_text())
        data["script"] = "unsafe.tcl"
        bad.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exactly"):
            self.adapter(lambda argv, **kwargs: None, manifest=bad)
        data.pop("script")
        data["tech_lef"] = "../../outside.lef"
        bad.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "escapes"):
            self.adapter(lambda argv, **kwargs: None, manifest=bad)

    def test_timeout_is_reported_as_failure(self):
        def runner(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        adapter = self.adapter(runner)
        job = adapter.submit(self.request())
        self.assertEqual(adapter.status(job), "failed")
        self.assertEqual(adapter.result(job).error_code, "openroad_timeout")

    def test_input_digest_mismatch_is_rejected(self):
        bad = ArtifactRef("v", "input", "application/vnd.yosys.verilog",
                          "workspace://top.v", "0" * 64, self.verilog.stat().st_size)
        adapter = self.adapter(lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0))
        with self.assertRaisesRegex(Exception, "digest/size mismatch"):
            adapter.validate(self.request(artifacts=(bad, self.artifacts[1])))

    def test_nonzero_exit_and_missing_outputs_fail(self):
        failed = self.adapter(lambda argv, **kwargs: subprocess.CompletedProcess(argv, 3))
        job = failed.submit(self.request())
        self.assertEqual(failed.result(job).error_code, "openroad_flow_failed")
        empty = self.adapter(lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0))
        job = empty.submit(self.request())
        self.assertEqual(empty.result(job).error_code, "openroad_missing_output")

    def test_symlink_inputs_and_platform_files_are_rejected(self):
        link = self.root / "linked.v"
        link.symlink_to(self.verilog)
        adapter = self.adapter(
            lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0),
            resolver=lambda artifact: link if artifact.artifact_id == "v" else self.sdc,
        )
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            adapter.validate(self.request())
        platform_link = self.platform / "linked.lef"
        platform_link.symlink_to(self.platform / "tech/tech.lef")
        data = json.loads(self.manifest.read_text())
        data["tech_lef"] = "linked.lef"
        bad = self.platform / "symlink.json"
        bad.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            self.adapter(lambda argv, **kwargs: None, manifest=bad)


if __name__ == "__main__":
    unittest.main()
