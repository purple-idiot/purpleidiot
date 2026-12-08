"""ngspice batch adapter for UEIF.

The simulator is invoked as a fixed, separate process. No Python ngspice binding
or caller-supplied command/control script is used.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

from .contracts import ArtifactRef, EDARequest, EDAResult, ToolCapabilities


_ADAPTER_ID = "ngspice.batch"
_ADAPTER_VERSION = "0.1.0"
_MAX_NETLIST_BYTES = 5 * 1024 * 1024
_MAX_OUTPUT_BYTES = 64 * 1024 * 1024
_FORBIDDEN_CARDS = re.compile(
    r"^\s*(?:\.control\b|\.endc\b|\.include\b|\.inc\b|\.lib\b|"
    r"\.exec\b|\.shell\b|\.source\b|source\b|shell\b)",
    re.IGNORECASE,
)


class NgspiceAdapterError(RuntimeError):
    """A bounded ngspice adapter failure."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class NgspiceBatchAdapter:
    """Run one bounded SPICE netlist in ngspice batch mode.

    The executable, artifact resolver and output root are trusted host settings.
    The first adapter version rejects control blocks and external includes to
    avoid arbitrary simulator commands and unbounded file loading.
    """

    def __init__(
        self, executable, output_root, artifact_resolver,
        timeout_seconds=120, max_netlist_bytes=_MAX_NETLIST_BYTES,
        max_output_bytes=_MAX_OUTPUT_BYTES, runner=None,
    ):
        if not executable:
            raise ValueError("executable must be configured by the host")
        if not callable(artifact_resolver):
            raise TypeError("artifact_resolver must be a trusted callable")
        if runner is not None and not callable(runner):
            raise TypeError("runner must be callable")
        for value, label in ((timeout_seconds, "timeout_seconds"),
                             (max_netlist_bytes, "max_netlist_bytes"),
                             (max_output_bytes, "max_output_bytes")):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ValueError("{} must be positive".format(label))
        self.executable = str(Path(executable).expanduser().resolve())
        self.output_root = Path(output_root).expanduser().resolve()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.artifact_resolver = artifact_resolver
        self.timeout_seconds = float(timeout_seconds)
        self.max_netlist_bytes = min(int(max_netlist_bytes), _MAX_NETLIST_BYTES)
        self.max_output_bytes = min(int(max_output_bytes), _MAX_OUTPUT_BYTES)
        self.runner = runner or subprocess.run
        self._capabilities = ToolCapabilities(
            _ADAPTER_ID, _ADAPTER_VERSION, "ngspice batch", "host-configured",
            ("simulation.run",), ("application/x-spice-netlist",),
            ("application/x-ngspice-raw", "text/plain"),
            limits={"timeout_seconds": self.timeout_seconds,
                    "max_netlist_bytes": self.max_netlist_bytes,
                    "max_output_bytes": self.max_output_bytes},
            metadata={"integration": "separate-process-batch",
                      "control_blocks": "rejected",
                      "external_includes": "rejected"},
        )
        self._runs = {}
        self._artifacts = {}

    @property
    def capabilities(self):
        return self._capabilities

    def _resolve_input(self, artifact):
        raw_path = Path(self.artifact_resolver(artifact)).expanduser()
        if raw_path.is_symlink():
            raise ValueError("SPICE netlist must not be a symbolic link")
        path = raw_path.resolve()
        if not path.is_file() or path.suffix.lower() not in (".cir", ".sp", ".spice", ".ckt"):
            raise ValueError("simulation input must be a regular SPICE netlist")
        if artifact.media_type != "application/x-spice-netlist":
            raise ValueError("simulation input must use application/x-spice-netlist")
        if path.stat().st_size > self.max_netlist_bytes:
            raise ValueError("SPICE netlist exceeds configured size limit")
        return path

    def _validate_netlist(self, path):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("SPICE netlist must be UTF-8 text") from exc
        if len(text.encode("utf-8")) > self.max_netlist_bytes:
            raise ValueError("SPICE netlist exceeds configured size limit")
        has_end = False
        for number, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("*"):
                continue
            if len(line) > 10000:
                raise ValueError("SPICE line {} exceeds the maximum line length".format(number))
            if _FORBIDDEN_CARDS.match(line):
                raise ValueError(
                    "SPICE line {} uses a forbidden control or external-include directive".format(number)
                )
            if stripped.lower() == ".end":
                has_end = True
        if not has_end:
            raise ValueError("SPICE netlist must contain a final .end card")
        return None

    def validate(self, request):
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if request.operation != "simulation.run":
            raise ValueError("unsupported ngspice operation")
        if len(request.input_artifacts) != 1:
            raise ValueError("simulation requires exactly one SPICE netlist artifact")
        if request.options:
            raise ValueError("ngspice batch adapter does not accept caller-supplied options")
        path = self._resolve_input(request.input_artifacts[0])
        self._validate_netlist(path)
        return None

    def _output_dir(self, request):
        key = hashlib.sha256(request.digest().encode("ascii")).hexdigest()[:24]
        destination = self.output_root / key
        destination.mkdir(parents=True, exist_ok=True)
        if destination.is_symlink() or destination.resolve().parent != self.output_root:
            raise NgspiceAdapterError("unsafe_output_path", "ngspice output directory is unsafe.")
        return destination

    def _run(self, argv, cwd):
        try:
            with tempfile.TemporaryFile() as stdout_stream, tempfile.TemporaryFile() as stderr_stream:
                completed = self.runner(
                    argv, shell=False, check=False, stdout=stdout_stream,
                    stderr=stderr_stream, timeout=self.timeout_seconds, cwd=str(cwd),
                )
        except subprocess.TimeoutExpired as exc:
            raise NgspiceAdapterError("ngspice_timeout", "ngspice exceeded its execution time limit.") from exc
        except OSError as exc:
            raise NgspiceAdapterError("ngspice_unavailable", "Configured ngspice executable could not be started.") from exc
        return int(completed.returncode)

    def _register_outputs(self, output_dir):
        found = []
        total = 0
        for path in sorted(output_dir.iterdir()):
            if path.is_symlink():
                raise NgspiceAdapterError("unsafe_output", "ngspice produced a symbolic-link output.")
            if not path.is_file():
                continue
            resolved = path.resolve()
            if resolved.parent != output_dir.resolve():
                raise NgspiceAdapterError("unsafe_output", "ngspice output escaped its workspace.")
            size = resolved.stat().st_size
            total += size
            if total > self.max_output_bytes or len(found) >= 8:
                raise NgspiceAdapterError("output_limit", "ngspice output exceeded configured limits.")
            digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
            artifact_id = "ngspice-" + digest[:24]
            if resolved.suffix.lower() == ".raw":
                role, media = "output", "application/x-ngspice-raw"
            else:
                role, media = "log", "text/plain"
            artifact = ArtifactRef(
                artifact_id, role, media, "artifact://ngspice/" + artifact_id,
                digest, size,
            )
            self._artifacts[artifact_id] = resolved
            found.append(artifact)
        return tuple(found)

    def submit(self, request):
        self.validate(request)
        source_path = self._resolve_input(request.input_artifacts[0])
        output_dir = self._output_dir(request)
        run_id = uuid.uuid4().hex
        raw_path = output_dir / "simulation.raw"
        log_path = output_dir / "simulation.log"
        try:
            argv = [
                self.executable, "-n", "-b",
                "-r", str(raw_path), "-o", str(log_path), str(source_path),
            ]
            return_code = self._run(argv, output_dir)
            if not log_path.is_file() or not raw_path.is_file():
                raise NgspiceAdapterError(
                    "ngspice_missing_output",
                    "ngspice did not produce both the expected raw data and log files.",
                )
            if log_path.stat().st_size > self.max_output_bytes or raw_path.stat().st_size > self.max_output_bytes:
                raise NgspiceAdapterError("output_limit", "ngspice output exceeded configured limits.")
            log_text = log_path.read_text(encoding="utf-8", errors="replace")
            if return_code != 0 or re.search(r"(?im)^\s*(?:fatal\s+)?error\s*:", log_text):
                raise NgspiceAdapterError(
                    "ngspice_simulation_failed",
                    "ngspice reported a simulation error (exit {}).".format(return_code),
                )
            outputs = self._register_outputs(output_dir)
            result = EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "ngspice batch", "host-configured", "succeeded",
                "ngspice batch simulation completed.",
                outputs, provider_metadata={"exit_code": return_code},
            )
            self._runs[run_id] = {"state": "succeeded", "result": result}
        except Exception as exc:
            code = getattr(exc, "code", "ngspice_simulation_failed")
            message = str(exc) if isinstance(exc, NgspiceAdapterError) else "ngspice simulation failed; inspect trusted host diagnostics."
            self._runs[run_id] = {
                "state": "failed", "error_code": code,
                "error_message": message[:512], "request": request,
            }
        return run_id

    def status(self, job_id):
        run = self._runs.get(job_id)
        return run["state"] if run else "unknown"

    def cancel(self, job_id):
        # The initial batch adapter is synchronous and cannot cancel after launch.
        return False

    def result(self, job_id):
        run = self._runs.get(job_id)
        if run is None:
            raise KeyError(job_id)
        if run["state"] == "failed":
            request = run["request"]
            return EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "ngspice batch", "unknown", "failed",
                run["error_message"], error_code=run["error_code"],
            )
        return run["result"]

    def read_artifact(self, artifact):
        if not isinstance(artifact, ArtifactRef):
            raise TypeError("artifact must be an ArtifactRef")
        path = self._artifacts.get(artifact.artifact_id)
        if path is None or not path.is_file() or path.is_symlink():
            raise FileNotFoundError("ngspice artifact is unavailable")
        if path.stat().st_size > self.max_output_bytes:
            raise NgspiceAdapterError("output_limit", "ngspice artifact exceeds configured limits.")
        content = path.read_bytes()
        if len(content) != artifact.size_bytes or hashlib.sha256(content).hexdigest() != artifact.sha256:
            raise NgspiceAdapterError("artifact_integrity_failed", "ngspice artifact changed after registration.")
        return content


__all__ = ["NgspiceAdapterError", "NgspiceBatchAdapter"]
