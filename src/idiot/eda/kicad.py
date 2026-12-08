"""KiCad IPC-first adapter for UEIF.

Opt-in adapter. Hosts supply artifact resolution, output storage, and optionally a
trusted KiCad IPC client factory and fixed CLI executable path.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

from .contracts import ArtifactRef, EDARequest, EDAResult, ToolCapabilities


_ADAPTER_ID = "kicad.ipc"
_ADAPTER_VERSION = "0.1.0"
_MAX_REPORT_BYTES = 10 * 1024 * 1024
_MAX_OUTPUT_FILES = 128
_MEDIA = {
    ".kicad_pcb": "application/vnd.kicad.pcb",
    ".kicad_sch": "application/vnd.kicad.schematic",
    ".kicad_pro": "application/vnd.kicad.project",
}


class KiCadAdapterError(RuntimeError):
    """A bounded, non-secret KiCad adapter failure."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class KiCadIPCAdapter:
    """Run read/export workflows through KiCad IPC, with fixed CLI validation fallback.

    artifact_resolver is trusted host code mapping an ArtifactRef to a local file.
    client_factory is trusted host code returning a kicad-python KiCad client for
    the supplied source path. If omitted, the official package is imported lazily
    and a KiCad 11 headless IPC session is created.
    """

    def __init__(
        self, output_root, artifact_resolver, cli_path=None, client_factory=None,
        timeout_seconds=120, max_output_bytes=_MAX_REPORT_BYTES, runner=None,
    ):
        if not callable(artifact_resolver):
            raise TypeError("artifact_resolver must be a trusted callable")
        if client_factory is not None and not callable(client_factory):
            raise TypeError("client_factory must be callable")
        if runner is not None and not callable(runner):
            raise TypeError("runner must be callable")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if isinstance(max_output_bytes, bool) or not isinstance(max_output_bytes, int) or max_output_bytes < 1:
            raise ValueError("max_output_bytes must be a positive integer")
        self.output_root = Path(output_root).expanduser().resolve()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.artifact_resolver = artifact_resolver
        self.cli_path = str(Path(cli_path).expanduser().resolve()) if cli_path else None
        self.client_factory = client_factory
        self.timeout_seconds = float(timeout_seconds)
        self.max_output_bytes = min(max_output_bytes, _MAX_REPORT_BYTES)
        self.runner = runner or subprocess.run
        operations = ["board.inspect", "board.export_gerbers", "schematic.export_netlist"]
        if self.cli_path:
            operations.extend(("board.drc", "schematic.erc"))
        self._capabilities = ToolCapabilities(
            _ADAPTER_ID, _ADAPTER_VERSION, "KiCad IPC / CLI", "host-configured",
            tuple(operations), tuple(sorted(set(_MEDIA.values()))),
            ("application/json", "application/vnd.kicad.report", "application/x-gerber"),
            limits={"timeout_seconds": self.timeout_seconds,
                    "max_output_bytes": self.max_output_bytes,
                    "max_output_files": _MAX_OUTPUT_FILES},
            metadata={"integration": "IPC-first", "cli_fallback": bool(self.cli_path)},
        )
        self._runs = {}
        self._artifacts = {}

    @property
    def capabilities(self):
        return self._capabilities

    def _resolve_input(self, artifact):
        raw_path = Path(self.artifact_resolver(artifact)).expanduser()
        if raw_path.is_symlink():
            raise ValueError("resolved KiCad input must not be a symbolic link")
        path = raw_path.resolve()
        if not path.is_file():
            raise ValueError("resolved KiCad input must be a regular file")
        return path

    def validate(self, request):
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if request.operation not in self.capabilities.operations:
            raise ValueError("unsupported KiCad operation")
        expected = {
            "board.inspect": ".kicad_pcb",
            "board.export_gerbers": ".kicad_pcb",
            "board.drc": ".kicad_pcb",
            "schematic.export_netlist": ".kicad_sch",
            "schematic.erc": ".kicad_sch",
        }[request.operation]
        if len(request.input_artifacts) != 1:
            raise ValueError("KiCad operations require exactly one native input artifact")
        artifact = request.input_artifacts[0]
        path = self._resolve_input(artifact)
        if path.suffix.lower() != expected:
            raise ValueError("KiCad operation requires a {} input".format(expected))
        if artifact.media_type not in self.capabilities.input_formats:
            raise ValueError("input artifact media type is not supported by KiCad")
        if request.options:
            raise ValueError("this KiCad operation does not accept caller-supplied options")
        return None

    def _client(self, source_path):
        if self.client_factory is not None:
            return self.client_factory(str(source_path))
        try:
            from kipy import KiCad
        except ImportError as exc:
            raise KiCadAdapterError(
                "kicad_dependency_missing",
                "Install the optional kicad extra to use the KiCad IPC adapter.",
            ) from exc
        return KiCad(headless=True, kicad_cli_path=self.cli_path, file_path=str(source_path))

    @staticmethod
    def _version(client):
        try:
            return str(client.get_version())
        except Exception:
            return "unknown"

    def _output_dir(self, request):
        key = hashlib.sha256(request.digest().encode("ascii")).hexdigest()[:24]
        destination = self.output_root / key
        destination.mkdir(parents=True, exist_ok=True)
        if destination.is_symlink() or destination.resolve().parent != self.output_root:
            raise KiCadAdapterError("unsafe_output_path", "KiCad output directory is unsafe.")
        return destination

    def _register_outputs(self, output_dir):
        found = []
        total = 0
        for path in sorted(output_dir.rglob("*")):
            if path.is_symlink():
                raise KiCadAdapterError("unsafe_output", "KiCad produced a symbolic-link output.")
            if not path.is_file():
                continue
            resolved = path.resolve()
            if output_dir.resolve() not in resolved.parents:
                raise KiCadAdapterError("unsafe_output", "KiCad output escaped its workspace.")
            size = resolved.stat().st_size
            total += size
            if len(found) >= _MAX_OUTPUT_FILES or total > self.max_output_bytes:
                raise KiCadAdapterError("output_limit", "KiCad output exceeded configured limits.")
            digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
            artifact_id = "kicad-" + digest[:24]
            media = "application/vnd.kicad.report"
            if resolved.suffix.lower() in (".gbr", ".ger", ".pho"):
                media = "application/x-gerber"
            elif resolved.suffix.lower() == ".json":
                media = "application/json"
            ref = ArtifactRef(
                artifact_id, "report", media,
                "artifact://kicad/" + artifact_id, digest, size,
            )
            self._artifacts[artifact_id] = resolved
            found.append(ref)
        return tuple(found)

    def _run_cli(self, request, source_path, output_dir):
        report = output_dir / ("erc.rpt" if request.operation == "schematic.erc" else "drc.rpt")
        if request.operation == "schematic.erc":
            argv = [self.cli_path, "sch", "erc", "--exit-code-violations", "-o", str(report), str(source_path)]
        else:
            argv = [self.cli_path, "pcb", "drc", "--exit-code-violations", "-o", str(report), str(source_path)]
        try:
            with tempfile.TemporaryFile() as stdout_stream, tempfile.TemporaryFile() as stderr_stream:
                completed = self.runner(
                    argv, shell=False, check=False, stdout=stdout_stream,
                    stderr=stderr_stream, timeout=self.timeout_seconds,
                    cwd=str(output_dir),
                )
        except subprocess.TimeoutExpired as exc:
            raise KiCadAdapterError("kicad_timeout", "KiCad CLI exceeded its time limit.") from exc
        except OSError as exc:
            raise KiCadAdapterError("kicad_cli_unavailable", "Configured KiCad CLI could not be started.") from exc
        if not report.is_file():
            raise KiCadAdapterError(
                "kicad_cli_failed",
                "KiCad CLI did not produce a validation report (exit {}).".format(completed.returncode),
            )
        return {
            "tool_version": "cli-configured",
            "exit_code": int(completed.returncode),
        }

    def submit(self, request):
        self.validate(request)
        source_path = self._resolve_input(request.input_artifacts[0])
        output_dir = self._output_dir(request)
        run_id = uuid.uuid4().hex
        metadata = {}
        version = "unknown"
        try:
            if request.operation in ("board.drc", "schematic.erc"):
                metadata = self._run_cli(request, source_path, output_dir)
                version = metadata.pop("tool_version", "unknown")
                summary = "KiCad validation completed; inspect the report for violations."
            else:
                client = self._client(source_path)
                try:
                    version = self._version(client)
                    if request.operation == "board.inspect":
                        board = client.get_board()
                        summary_data = {
                            "footprints": len(board.get_footprints()),
                            "tracks": len(board.get_tracks()),
                            "vias": len(board.get_vias()),
                            "zones": len(board.get_zones()),
                            "nets": len(board.get_nets()),
                            "copper_layers": board.get_copper_layer_count(),
                        }
                        report = output_dir / "board-inspection.json"
                        report.write_text(
                            json.dumps(summary_data, sort_keys=True, indent=2) + "\n",
                            encoding="utf-8",
                        )
                        summary = "KiCad board inspection completed."
                        metadata = {"inspection": summary_data}
                    elif request.operation == "board.export_gerbers":
                        result = client.get_board().export_gerbers(str(output_dir))
                        if not getattr(result, "succeeded", False):
                            raise KiCadAdapterError("kicad_export_failed", "KiCad Gerber export did not succeed.")
                        summary = "KiCad Gerber export completed."
                    elif request.operation == "schematic.export_netlist":
                        report = output_dir / "schematic.net"
                        result = client.get_schematic().export_netlist(str(report))
                        if not getattr(result, "succeeded", False):
                            raise KiCadAdapterError("kicad_export_failed", "KiCad netlist export did not succeed.")
                        summary = "KiCad schematic netlist export completed."
                finally:
                    close = getattr(client, "close", None)
                    if callable(close):
                        close()
            outputs = self._register_outputs(output_dir)
            if not outputs:
                raise KiCadAdapterError("missing_output", "KiCad operation produced no output artifacts.")
            result = EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "KiCad IPC / CLI", version, "succeeded", summary,
                outputs, provider_metadata=metadata,
            )
            self._runs[run_id] = {"state": "succeeded", "result": result}
        except Exception as exc:
            code = getattr(exc, "code", "kicad_operation_failed")
            message = str(exc) if isinstance(exc, KiCadAdapterError) else "KiCad operation failed; inspect trusted host diagnostics."
            self._runs[run_id] = {
                "state": "failed", "error_code": code,
                "error_message": message[:512], "request": request, "version": version,
            }
        return run_id

    def status(self, job_id):
        run = self._runs.get(job_id)
        return run["state"] if run else "unknown"

    def cancel(self, job_id):
        # IPC and CLI calls are synchronous; an already-running call cannot be cancelled.
        return False

    def result(self, job_id):
        run = self._runs.get(job_id)
        if run is None:
            raise KeyError(job_id)
        if run["state"] == "failed":
            request = run["request"]
            return EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "KiCad IPC / CLI", run["version"], "failed",
                run["error_message"], error_code=run["error_code"],
            )
        return run["result"]

    def read_artifact(self, artifact):
        if not isinstance(artifact, ArtifactRef):
            raise TypeError("artifact must be an ArtifactRef")
        path = self._artifacts.get(artifact.artifact_id)
        if path is None or not path.is_file() or path.is_symlink():
            raise FileNotFoundError("KiCad artifact is unavailable")
        content = path.read_bytes()
        if len(content) != artifact.size_bytes or hashlib.sha256(content).hexdigest() != artifact.sha256:
            raise KiCadAdapterError("artifact_integrity_failed", "KiCad artifact changed after registration.")
        if len(content) > self.max_output_bytes:
            raise KiCadAdapterError("output_limit", "KiCad artifact exceeds configured limits.")
        return content


__all__ = ["KiCadAdapterError", "KiCadIPCAdapter"]
