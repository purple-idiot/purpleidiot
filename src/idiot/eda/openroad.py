"""Controlled OpenROAD digital physical-design adapter for UEIF.

All executable/platform paths are trusted host configuration. Requests carry
only digest-bound native artifacts; Tcl is generated from fixed templates.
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


_ADAPTER_ID = "openroad.flow"
_ADAPTER_VERSION = "0.1.0"
_MAX_INPUT_BYTES = 64 * 1024 * 1024
_MAX_OUTPUT_BYTES = 128 * 1024 * 1024
_MAX_OUTPUT_FILES = 64
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_TOP = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*$")
_SAFE_SITE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


class OpenROADAdapterError(RuntimeError):
    """A bounded OpenROAD adapter failure."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def _safe_tcl_path(path):
    """Return a Tcl braced word; reject characters that break Tcl bracing."""
    value = str(path)
    if any(char in value for char in ("{", "}", "\\", "\n", "\r", "\x00")):
        raise ValueError("host path contains unsupported Tcl-special characters")
    return "{" + value + "}"


def _inside(root, path):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


class OpenROADFlowAdapter:
    """Run one fixed OpenROAD flow using host-approved platform collateral.

    Platform manifest schema:
      {
        "top": "top_module",
        "site": "site_name",
        "tech_lef": "tech/tech.lef",
        "cell_lefs": ["cells/stdcells.lef"],
        "liberty_files": ["lib/stdcells.lib"],
        "die_area": [0, 0, 1000, 1000],
        "core_area": [10, 10, 990, 990],
        "clock_period_ns": 10.0
      }

    All manifest paths are relative to the configured platform root.
    """

    def __init__(
        self, executable, platform_root, platform_manifest, output_root,
        artifact_resolver, timeout_seconds=900, max_input_bytes=_MAX_INPUT_BYTES,
        max_output_bytes=_MAX_OUTPUT_BYTES, runner=None,
    ):
        if not executable:
            raise ValueError("executable must be configured by the host")
        if not callable(artifact_resolver):
            raise TypeError("artifact_resolver must be a trusted callable")
        if runner is not None and not callable(runner):
            raise TypeError("runner must be callable")
        for value, label in (
            (timeout_seconds, "timeout_seconds"),
            (max_input_bytes, "max_input_bytes"),
            (max_output_bytes, "max_output_bytes"),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ValueError("{} must be positive".format(label))

        self.executable = str(Path(executable).expanduser().resolve())
        self.platform_root = Path(platform_root).expanduser().resolve()
        raw_manifest = Path(platform_manifest).expanduser()
        if raw_manifest.is_symlink():
            raise ValueError("platform manifest must not be a symbolic link")
        self.platform_manifest = raw_manifest.resolve()
        if not self.platform_manifest.is_file():
            raise ValueError("platform manifest must be a regular file")
        if not _inside(self.platform_root, self.platform_manifest):
            raise ValueError("platform manifest must be inside platform_root")
        self.output_root = Path(output_root).expanduser().resolve()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.artifact_resolver = artifact_resolver
        self.timeout_seconds = float(timeout_seconds)
        self.max_input_bytes = min(int(max_input_bytes), _MAX_INPUT_BYTES)
        self.max_output_bytes = min(int(max_output_bytes), _MAX_OUTPUT_BYTES)
        self.runner = runner or subprocess.run
        self._runs = {}
        self._artifacts = {}
        self._manifest = self._load_manifest()
        self._capabilities = ToolCapabilities(
            _ADAPTER_ID, _ADAPTER_VERSION, "OpenROAD", "host-configured",
            ("physical_design.run",),
            ("application/vnd.yosys.verilog", "text/x-verilog",
             "application/vnd.openroad.sdc", "text/x-sdc"),
            ("application/vnd.openroad.def", "application/vnd.openroad.report",
             "application/vnd.openroad.verilog", "text/plain"),
            limits={
                "timeout_seconds": self.timeout_seconds,
                "max_input_bytes": self.max_input_bytes,
                "max_output_bytes": self.max_output_bytes,
                "max_output_files": _MAX_OUTPUT_FILES,
            },
            metadata={
                "integration": "fixed-template-tcl-batch",
                "platform_manifest": "host-configured",
                "arbitrary_tcl": False,
            },
        )

    @property
    def capabilities(self):
        return self._capabilities

    def _platform_file(self, relative, label):
        if not isinstance(relative, str) or not relative.strip():
            raise ValueError("{} must be a non-empty relative path".format(label))
        candidate = self.platform_root / relative
        if candidate.is_symlink():
            raise ValueError("{} must not be a symbolic link".format(label))
        resolved = candidate.resolve()
        if not _inside(self.platform_root, resolved) or not resolved.is_file():
            raise ValueError("{} is missing or escapes the approved platform root".format(label))
        _safe_tcl_path(resolved)
        return resolved

    @staticmethod
    def _area(value, label):
        if (not isinstance(value, list) or len(value) != 4
                or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in value)):
            raise ValueError("{} must contain four numeric coordinates".format(label))
        x1, y1, x2, y2 = value
        if x2 <= x1 or y2 <= y1:
            raise ValueError("{} must have positive width and height".format(label))
        return tuple(float(x) for x in value)

    def _load_manifest(self):
        try:
            data = json.loads(self.platform_manifest.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise ValueError("platform manifest must be valid UTF-8 JSON") from exc
        if not isinstance(data, dict):
            raise ValueError("platform manifest must be a JSON object")
        required = {"top", "site", "tech_lef", "cell_lefs", "liberty_files",
                    "die_area", "core_area"}
        if set(data) != required:
            raise ValueError("platform manifest must contain exactly the documented fields")
        if not isinstance(data["top"], str) or not _TOP.fullmatch(data["top"]):
            raise ValueError("platform top must be a valid Verilog identifier")
        if not isinstance(data["site"], str) or not _SAFE_SITE.fullmatch(data["site"]):
            raise ValueError("platform site must be a valid site identifier")
        if not isinstance(data["cell_lefs"], list) or not data["cell_lefs"]:
            raise ValueError("cell_lefs must be a non-empty list")
        if not isinstance(data["liberty_files"], list) or not data["liberty_files"]:
            raise ValueError("liberty_files must be a non-empty list")
        die = self._area(data["die_area"], "die_area")
        core = self._area(data["core_area"], "core_area")
        if not (die[0] <= core[0] < core[2] <= die[2]
                and die[1] <= core[1] < core[3] <= die[3]):
            raise ValueError("core_area must be contained within die_area")
        tech = self._platform_file(data["tech_lef"], "tech_lef")
        cells = tuple(self._platform_file(p, "cell_lef") for p in data["cell_lefs"])
        libs = tuple(self._platform_file(p, "liberty_file") for p in data["liberty_files"])
        return {
            "top": data["top"], "site": data["site"], "tech_lef": tech,
            "cell_lefs": cells, "liberty_files": libs,
            "die_area": die, "core_area": core,
        }

    def _resolve_input(self, artifact, suffixes, label):
        raw_path = Path(self.artifact_resolver(artifact)).expanduser()
        if raw_path.is_symlink():
            raise ValueError("{} must not be a symbolic link".format(label))
        path = raw_path.resolve()
        if not path.is_file() or path.suffix.lower() not in suffixes:
            raise ValueError("{} must be a regular {} file".format(label, " or ".join(suffixes)))
        if path.stat().st_size > self.max_input_bytes:
            raise ValueError("{} exceeds the configured size limit".format(label))
        content = path.read_bytes()
        if (artifact.size_bytes is not None and len(content) != artifact.size_bytes) or (
            hashlib.sha256(content).hexdigest() != artifact.sha256
        ):
            raise OpenROADAdapterError("input_integrity_failed", "{} digest/size mismatch".format(label))
        return path

    def validate(self, request):
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if request.operation != "physical_design.run":
            raise ValueError("unsupported OpenROAD operation")
        if request.options:
            raise ValueError("OpenROAD flow does not accept caller-supplied options")
        if len(request.input_artifacts) != 2:
            raise ValueError("physical_design.run requires exactly one Verilog and one SDC artifact")
        by_media = {}
        for artifact in request.input_artifacts:
            if artifact.media_type in ("application/vnd.yosys.verilog", "text/x-verilog"):
                if artifact.artifact_id in by_media:
                    raise ValueError("duplicate Verilog input")
                by_media["verilog"] = artifact
            elif artifact.media_type in ("application/vnd.openroad.sdc", "text/x-sdc"):
                by_media["sdc"] = artifact
            else:
                raise ValueError("unsupported OpenROAD native input media type")
        if set(by_media) != {"verilog", "sdc"}:
            raise ValueError("inputs must include one Verilog and one SDC artifact")
        self._resolve_input(by_media["verilog"], (".v", ".sv"), "Verilog input")
        self._resolve_input(by_media["sdc"], (".sdc",), "SDC input")
        return None

    def _output_dir(self, request, run_id):
        key = hashlib.sha256(request.digest().encode("ascii")).hexdigest()[:16] + "-" + run_id[:12]
        destination = self.output_root / key
        destination.mkdir(parents=True, exist_ok=True)
        if destination.is_symlink() or destination.resolve().parent != self.output_root:
            raise OpenROADAdapterError("unsafe_output_path", "OpenROAD output directory is unsafe")
        return destination

    def _make_tcl(self, verilog, sdc, output_dir):
        p = self._manifest
        lines = [
            "read_lef {}".format(_safe_tcl_path(p["tech_lef"])),
        ]
        lines.extend("read_lef {}".format(_safe_tcl_path(item)) for item in p["cell_lefs"])
        lines.extend("read_liberty {}".format(_safe_tcl_path(item)) for item in p["liberty_files"])
        lines.extend([
            "read_verilog {}".format(_safe_tcl_path(verilog)),
            "link_design {}".format(p["top"]),
            "read_sdc {}".format(_safe_tcl_path(sdc)),
            "initialize_floorplan -die_area {{{} {} {} {}}} -core_area {{{} {} {} {}}} -site {}".format(
                *p["die_area"], *p["core_area"], p["site"]
            ),
            "make_tracks",
            "global_placement",
            "detailed_placement",
            "check_placement",
            "global_route",
            "detailed_route",
            "estimate_parasitics -global_routing",
            "write_def {}".format(_safe_tcl_path(output_dir / "design.def")),
            "write_verilog {}".format(_safe_tcl_path(output_dir / "design.v")),
            "report_checks -path_delay max > {}".format(_safe_tcl_path(output_dir / "timing.rpt")),
            "exit",
        ])
        return "\n".join(lines) + "\n"

    def _register_outputs(self, output_dir):
        found, total = [], 0
        for path in sorted(output_dir.iterdir()):
            if path.name in ("run.tcl", "input.v", "input.sdc"):
                continue
            if path.is_symlink():
                raise OpenROADAdapterError("unsafe_output", "OpenROAD produced a symbolic-link output")
            if not path.is_file():
                continue
            resolved = path.resolve()
            if resolved.parent != output_dir.resolve():
                raise OpenROADAdapterError("unsafe_output", "OpenROAD output escaped its workspace")
            size = resolved.stat().st_size
            total += size
            if total > self.max_output_bytes or len(found) >= _MAX_OUTPUT_FILES:
                raise OpenROADAdapterError("output_limit", "OpenROAD output exceeded configured limits")
            digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
            artifact_id = "openroad-" + digest[:24]
            suffix = resolved.suffix.lower()
            media = {
                ".def": "application/vnd.openroad.def",
                ".v": "application/vnd.openroad.verilog",
                ".rpt": "application/vnd.openroad.report",
                ".log": "text/plain",
            }.get(suffix, "application/octet-stream")
            role = "output" if suffix in (".def", ".v") else "report"
            artifact = ArtifactRef(
                artifact_id, role, media, "artifact://openroad/" + artifact_id,
                digest, size,
            )
            self._artifacts[artifact_id] = resolved
            found.append(artifact)
        return tuple(found)

    def submit(self, request):
        self.validate(request)
        run_id = uuid.uuid4().hex
        try:
            inputs = {}
            for artifact in request.input_artifacts:
                if artifact.media_type in ("application/vnd.yosys.verilog", "text/x-verilog"):
                    inputs["verilog"] = artifact
                else:
                    inputs["sdc"] = artifact
            verilog_source = self._resolve_input(
                inputs["verilog"], (".v", ".sv"), "Verilog input"
            )
            sdc_source = self._resolve_input(inputs["sdc"], (".sdc",), "SDC input")
            output_dir = self._output_dir(request, run_id)
            verilog = output_dir / "input.v"
            sdc = output_dir / "input.sdc"
            verilog.write_bytes(verilog_source.read_bytes())
            sdc.write_bytes(sdc_source.read_bytes())
            # Bind the exact staged bytes to the request digests before launching the tool.
            for staged, artifact in ((verilog, inputs["verilog"]), (sdc, inputs["sdc"])):
                payload = staged.read_bytes()
                if hashlib.sha256(payload).hexdigest() != artifact.sha256:
                    raise OpenROADAdapterError(
                        "input_integrity_failed", "staged input digest mismatch"
                    )
            script = output_dir / "run.tcl"
            script.write_text(self._make_tcl(verilog, sdc, output_dir), encoding="utf-8")
            argv = [self.executable, "-exit", str(script)]
            try:
                with tempfile.TemporaryFile() as stdout_stream, tempfile.TemporaryFile() as stderr_stream:
                    completed = self.runner(
                        argv, shell=False, check=False, stdout=stdout_stream,
                        stderr=stderr_stream, timeout=self.timeout_seconds,
                        cwd=str(output_dir),
                    )
            except subprocess.TimeoutExpired as exc:
                raise OpenROADAdapterError(
                    "openroad_timeout", "OpenROAD exceeded its execution time limit"
                ) from exc
            except OSError as exc:
                raise OpenROADAdapterError(
                    "openroad_unavailable", "Configured OpenROAD executable could not be started"
                ) from exc
            if int(completed.returncode) != 0:
                raise OpenROADAdapterError(
                    "openroad_flow_failed",
                    "OpenROAD flow exited with status {}".format(completed.returncode),
                )
            required = {"design.def", "design.v"}
            if not required.issubset({item.name for item in output_dir.iterdir()}):
                raise OpenROADAdapterError(
                    "openroad_missing_output", "OpenROAD did not produce DEF and Verilog outputs"
                )
            if any(not (output_dir / name).is_file()
                   or (output_dir / name).stat().st_size == 0 for name in required):
                raise OpenROADAdapterError(
                    "openroad_missing_output", "OpenROAD produced an empty DEF or Verilog output"
                )
            outputs = self._register_outputs(output_dir)
            result = EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "OpenROAD", "host-configured", "succeeded",
                "OpenROAD fixed-template physical-design flow completed.",
                outputs, provider_metadata={"exit_code": int(completed.returncode)},
            )
            self._runs[run_id] = {"state": "succeeded", "result": result}
        except Exception as exc:
            code = getattr(exc, "code", "openroad_flow_failed")
            message = str(exc) if isinstance(exc, OpenROADAdapterError) else (
                "OpenROAD flow failed; inspect trusted host diagnostics."
            )
            self._runs[run_id] = {
                "state": "failed", "error_code": code,
                "error_message": message[:512], "request": request,
            }
        return run_id

    def status(self, job_id):
        run = self._runs.get(job_id)
        return run["state"] if run else "unknown"

    def cancel(self, job_id):
        # This synchronous first version cannot cancel an already launched process.
        return False

    def result(self, job_id):
        run = self._runs.get(job_id)
        if run is None:
            raise KeyError(job_id)
        if run["state"] == "failed":
            request = run["request"]
            return EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "OpenROAD", "host-configured", "failed",
                run["error_message"], error_code=run["error_code"],
            )
        return run["result"]

    def read_artifact(self, artifact):
        if not isinstance(artifact, ArtifactRef):
            raise TypeError("artifact must be an ArtifactRef")
        path = self._artifacts.get(artifact.artifact_id)
        if path is None or not path.is_file() or path.is_symlink():
            raise FileNotFoundError("OpenROAD artifact is unavailable")
        content = path.read_bytes()
        if (len(content) != artifact.size_bytes
                or hashlib.sha256(content).hexdigest() != artifact.sha256):
            raise OpenROADAdapterError("artifact_integrity_failed", "OpenROAD artifact changed after registration")
        if len(content) > self.max_output_bytes:
            raise OpenROADAdapterError("output_limit", "OpenROAD artifact exceeds configured limits")
        return content


__all__ = ["OpenROADAdapterError", "OpenROADFlowAdapter"]
