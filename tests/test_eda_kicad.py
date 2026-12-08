import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from idiot.eda import (
    AdapterRegistry, ArtifactRef, DesignRef, EDARequest, EDAService,
    KiCadIPCAdapter, MemoryJobStore,
)


class FakeBoard:
    def get_footprints(self):
        return [1, 2]

    def get_tracks(self):
        return [1, 2, 3]

    def get_vias(self):
        return [1]

    def get_zones(self):
        return []

    def get_nets(self):
        return [1, 2]

    def get_copper_layer_count(self):
        return 2


class FakeClient:
    def __init__(self, path):
        self.path = path
        self.closed = False

    def get_version(self):
        return "11.0-test"

    def get_board(self):
        return FakeBoard()

    def close(self):
        self.closed = True


class KiCadIPCAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.board_file = self.root / "design.kicad_pcb"
        self.board_file.write_text("(kicad_pcb (version 20260101))", encoding="utf-8")
        self.schematic_file = self.root / "design.kicad_sch"
        self.schematic_file.write_text("(kicad_sch (version 20250114))", encoding="utf-8")
        self.artifacts = {
            "board": ArtifactRef(
                "board", "input", "application/vnd.kicad.pcb",
                "workspace://board", hashlib.sha256(self.board_file.read_bytes()).hexdigest(),
                self.board_file.stat().st_size,
            ),
            "schematic": ArtifactRef(
                "schematic", "input", "application/vnd.kicad.schematic",
                "workspace://schematic", hashlib.sha256(self.schematic_file.read_bytes()).hexdigest(),
                self.schematic_file.stat().st_size,
            ),
        }

    def tearDown(self):
        self.temp.cleanup()

    def resolver(self, artifact):
        return {"board": self.board_file, "schematic": self.schematic_file}[artifact.artifact_id]

    def request(self, operation, artifact="board"):
        return EDARequest(
            "request-" + operation, "project-1",
            DesignRef("tacto.electronics", "design-1", "revision-1"),
            operation, (self.artifacts[artifact],), options={},
        )

    def test_ipc_board_inspection_creates_digest_bound_report(self):
        adapter = KiCadIPCAdapter(
            self.root / "outputs", self.resolver,
            client_factory=lambda path: FakeClient(path),
        )
        registry = AdapterRegistry()
        registry.register(adapter)
        service = EDAService(registry, MemoryJobStore())
        job = service.submit(self.request("board.inspect"), adapter.capabilities.adapter_id, "job-1")
        self.assertEqual(service.refresh("job-1").state, "succeeded")
        result = adapter.result(job.provider_job_id)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.tool_version, "11.0-test")
        self.assertEqual(result.provider_metadata["inspection"]["footprints"], 2)
        report = result.output_artifacts[0]
        payload = adapter.read_artifact(report)
        self.assertIn(b'"tracks": 3', payload)
        self.assertEqual(hashlib.sha256(payload).hexdigest(), report.sha256)

    def test_cli_drc_uses_fixed_argv_and_preserves_violation_exit_code(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            report = Path(argv[argv.index("-o") + 1])
            report.write_text("1 clearance violation", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 5, stdout="DRC completed", stderr="")

        cli = self.root / "kicad-cli"
        adapter = KiCadIPCAdapter(
            self.root / "outputs", self.resolver, cli_path=cli, runner=runner,
        )
        job_id = adapter.submit(self.request("board.drc"))
        self.assertEqual(adapter.status(job_id), "succeeded")
        self.assertEqual(calls[0][0][1:3], ["pcb", "drc"])
        self.assertFalse(calls[0][1].get("shell", True))
        self.assertEqual(calls[0][1]["timeout"], 120.0)
        result = adapter.result(job_id)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.provider_metadata["exit_code"], 5)
        self.assertIn(b"clearance violation", adapter.read_artifact(result.output_artifacts[0]))

    def test_cli_without_report_is_a_failed_provider_result(self):
        def runner(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 2, stdout="", stderr="missing input")

        adapter = KiCadIPCAdapter(
            self.root / "outputs", self.resolver,
            cli_path=self.root / "kicad-cli", runner=runner,
        )
        job_id = adapter.submit(self.request("board.drc"))
        self.assertEqual(adapter.status(job_id), "failed")
        result = adapter.result(job_id)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error_code, "kicad_cli_failed")

    def test_drc_is_not_advertised_without_trusted_cli_path(self):
        adapter = KiCadIPCAdapter(
            self.root / "outputs", self.resolver,
            client_factory=lambda path: FakeClient(path),
        )
        self.assertNotIn("board.drc", adapter.capabilities.operations)
        with self.assertRaisesRegex(ValueError, "unsupported"):
            adapter.validate(self.request("board.drc"))

    def test_native_artifact_type_and_count_are_enforced(self):
        adapter = KiCadIPCAdapter(
            self.root / "outputs", self.resolver,
            client_factory=lambda path: FakeClient(path),
        )
        with self.assertRaisesRegex(ValueError, "requires a .kicad_pcb"):
            adapter.validate(self.request("board.inspect", "schematic"))
        extra = ArtifactRef(
            "board-extra", "input", "application/vnd.kicad.pcb",
            "workspace://board-extra", self.artifacts["board"].sha256,
            self.artifacts["board"].size_bytes,
        )
        bad = EDARequest(
            "two-inputs", "project-1",
            DesignRef("tacto.electronics", "design-1", "revision-1"),
            "board.inspect", (self.artifacts["board"], extra),
        )
        with self.assertRaisesRegex(ValueError, "exactly one"):
            adapter.validate(bad)

    def test_symlinked_native_input_is_rejected(self):
        link = self.root / "linked.kicad_pcb"
        link.symlink_to(self.board_file)
        artifact = ArtifactRef(
            "linked", "input", "application/vnd.kicad.pcb",
            "workspace://linked", hashlib.sha256(self.board_file.read_bytes()).hexdigest(),
            self.board_file.stat().st_size,
        )
        adapter = KiCadIPCAdapter(
            self.root / "outputs", lambda item: link,
            client_factory=lambda path: FakeClient(path),
        )
        request = EDARequest(
            "symlink-input", "project-1",
            DesignRef("tacto.electronics", "design-1", "revision-1"),
            "board.inspect", (artifact,),
        )
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            adapter.validate(request)

    def test_timeout_is_bounded_and_reported_as_failure(self):
        def runner(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

        adapter = KiCadIPCAdapter(
            self.root / "outputs", self.resolver,
            cli_path=self.root / "kicad-cli", runner=runner,
        )
        job_id = adapter.submit(self.request("board.drc"))
        result = adapter.result(job_id)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error_code, "kicad_timeout")


if __name__ == "__main__":
    unittest.main()
