import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from idiot.eda import ArtifactRef, DesignRef, EDARequest, NgspiceBatchAdapter


class NgspiceBatchAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.netlist = self.root / "divider.cir"
        self.netlist.write_text(
            "Voltage divider\nV1 in 0 DC 10\nR1 in out 1k\nR2 out 0 1k\n.op\n.end\n",
            encoding="utf-8",
        )
        self.artifact = ArtifactRef(
            "netlist", "input", "application/x-spice-netlist",
            "workspace://divider.cir", hashlib.sha256(self.netlist.read_bytes()).hexdigest(),
            self.netlist.stat().st_size,
        )

    def tearDown(self):
        self.temp.cleanup()

    def request(self, artifact=None):
        return EDARequest(
            "simulation-request", "project-1",
            DesignRef("quenting.circuit", "divider", "revision-1"),
            "simulation.run", (artifact or self.artifact,), options={},
        )

    def adapter(self, runner, resolver=None):
        return NgspiceBatchAdapter(
            self.root / "ngspice", self.root / "outputs",
            resolver or (lambda artifact: self.netlist), runner=runner,
        )

    def test_batch_simulation_uses_fixed_args_and_registers_raw_and_log(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            Path(argv[argv.index("-r") + 1]).write_bytes(b"ngspice raw data")
            Path(argv[argv.index("-o") + 1]).write_text("Simulation completed\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0)

        adapter = self.adapter(runner)
        run_id = adapter.submit(self.request())
        self.assertEqual(adapter.status(run_id), "succeeded")
        argv, kwargs = calls[0]
        self.assertEqual(argv[1:3], ["-n", "-b"])
        self.assertIn("-r", argv)
        self.assertIn("-o", argv)
        self.assertFalse(kwargs.get("shell", True))
        result = adapter.result(run_id)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(len(result.output_artifacts), 2)
        raw = next(item for item in result.output_artifacts if item.role == "output")
        self.assertEqual(adapter.read_artifact(raw), b"ngspice raw data")

    def test_control_blocks_and_external_includes_are_rejected(self):
        for payload in (
            "test\n.control\nshell echo unsafe\n.endc\n.end\n",
            "test\n.include /etc/passwd\n.end\n",
            "test\n.lib /tmp/models.lib\n.end\n",
        ):
            self.netlist.write_text(payload, encoding="utf-8")
            adapter = self.adapter(lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0))
            with self.assertRaisesRegex(ValueError, "forbidden"):
                adapter.validate(self.request())

    def test_netlist_requires_end_card_and_valid_native_type(self):
        self.netlist.write_text("test\nR1 a 0 1k\n", encoding="utf-8")
        adapter = self.adapter(lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0))
        with self.assertRaisesRegex(ValueError, "final .end"):
            adapter.validate(self.request())

    def test_symlink_input_is_rejected(self):
        link = self.root / "linked.cir"
        link.symlink_to(self.netlist)
        adapter = self.adapter(
            lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0),
            resolver=lambda artifact: link,
        )
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            adapter.validate(self.request())

    def test_timeout_returns_failed_provider_result(self):
        def runner(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

        adapter = self.adapter(runner)
        run_id = adapter.submit(self.request())
        result = adapter.result(run_id)
        self.assertEqual(adapter.status(run_id), "failed")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error_code, "ngspice_timeout")

    def test_nonzero_exit_or_missing_raw_data_is_failure(self):
        def runner(argv, **kwargs):
            Path(argv[argv.index("-o") + 1]).write_text("Error: convergence failed\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 1)

        adapter = self.adapter(runner)
        run_id = adapter.submit(self.request())
        result = adapter.result(run_id)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error_code, "ngspice_missing_output")


if __name__ == "__main__":
    unittest.main()
