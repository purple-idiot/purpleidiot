"""KLayout batch-mode adapter for UEIF.

Uses the KLayout executable as a separate process. It intentionally does not
install or import the standalone GPL-licensed klayout Python package.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import uuid

from .contracts import ArtifactRef, EDARequest, EDAResult, ToolCapabilities


_ADAPTER_ID = "klayout.batch"
_ADAPTER_VERSION = "0.1.0"
_MAX_OUTPUT_BYTES = 20 * 1024 * 1024
_MAX_OUTPUT_FILES = 128
_LAYOUT_SUFFIXES = frozenset((".gds", ".gdsii", ".oas", ".oasis"))


class KLayoutAdapterError(RuntimeError):
    """A bounded KLayout adapter failure."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class KLayoutBatchAdapter:
    """Inspect/convert layouts and run one host-configured DRC deck.

    The executable, DRC deck, artifact resolver and output root are trusted host
    configuration. Requests cannot supply scripts, executables, paths or flags.
    """

    def __init__(
        self, executable, output_root, artifact_resolver, drc_deck_path=None,
        timeout_seconds=180, max_output_bytes=_MAX_OUTPUT_BYTES, runner=None,
    ):
        if not executable:
            raise ValueError("executable must be configured by the host")
        if not callable(artifact_resolver):
            raise TypeError("artifact_resolver must be a trusted callable")
        if runner is not None and not callable(runner):
            raise TypeError("runner must be callable")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if isinstance(max_output_bytes, bool) or not isinstance(max_output_bytes, int) or max_output_bytes < 1:
            raise ValueError("max_output_bytes must be a positive integer")
        self.executable = str(Path(executable).expanduser().resolve())
        self.output_root = Path(output_root).expanduser().resolve()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.artifact_resolver = artifact_resolver
        self.drc_deck_path = None
        if drc_deck_path is not None:
            raw_deck = Path(drc_deck_path).expanduser()
            if raw_deck.is_symlink():
                raise ValueError("trusted DRC deck must not be a symbolic link")
            deck = raw_deck.resolve()
            if not deck.is_file():
                raise ValueError("trusted DRC deck must be a regular file")
            self.drc_deck_path = deck
        self.timeout_seconds = float(timeout_seconds)
        self.max_output_bytes = min(max_output_bytes, _MAX_OUTPUT_BYTES)
        self.runner = runner or subprocess.run
        operations = ["layout.inspect", "layout.convert"]
        if self.drc_deck_path is not None:
            operations.append("layout.drc")
        self._capabilities = ToolCapabilities(
            _ADAPTER_ID, _ADAPTER_VERSION, "KLayout batch", "host-configured",
            tuple(operations), ("application/octet-stream",),
            ("application/json", "application/vnd.klayout.layout", "application/vnd.klayout.report"),
            limits={"timeout_seconds": self.timeout_seconds,
                    "max_output_bytes": self.max_output_bytes,
                    "max_output_files": _MAX_OUTPUT_FILES},
            metadata={"integration": "separate-process-batch",
                      "python_binding_dependency": False,
                      "drc_deck_configured": self.drc_deck_path is not None},
        )
        self._runs = {}
        self._artifacts = {}

    @property
    def capabilities(self):
        return self._capabilities

    def _resolve_input(self, artifact):
        raw_path = Path(self.artifact_resolver(artifact)).expanduser()
        if raw_path.is_symlink():
            raise ValueError("resolved layout input must not be a symbolic link")
        path = raw_path.resolve()
        if not path.is_file() or path.suffix.lower() not in _LAYOUT_SUFFIXES:
            raise ValueError("layout input must be a regular GDSII or OASIS file")
        if artifact.media_type != "application/octet-stream":
            raise ValueError("layout input media type must be application/octet-stream")
        return path

    def validate(self, request):
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if request.operation not in self.capabilities.operations:
            raise ValueError("unsupported KLayout operation")
        if len(request.input_artifacts) != 1:
            raise ValueError("KLayout operations require exactly one native layout artifact")
        self._resolve_input(request.input_artifacts[0])
        if request.operation == "layout.convert":
            if set(request.options) != {"format"} or request.options.get("format") not in ("gds", "oasis"):
                raise ValueError("layout.convert requires format=gds or format=oasis")
        elif request.options:
            raise ValueError("this KLayout operation does not accept request options")
        return None

    def _output_dir(self, request):
        key = hashlib.sha256(request.digest().encode("ascii")).hexdigest()[:24]
        destination = self.output_root / key
        destination.mkdir(parents=True, exist_ok=True)
        if destination.is_symlink() or destination.resolve().parent != self.output_root:
            raise KLayoutAdapterError("unsafe_output_path", "KLayout output directory is unsafe.")
        return destination

    def _run(self, argv, cwd):
        try:
            with tempfile.TemporaryFile() as stdout_stream, tempfile.TemporaryFile() as stderr_stream:
                completed = self.runner(
                    argv, shell=False, check=False, stdout=stdout_stream,
                    stderr=stderr_stream, timeout=self.timeout_seconds, cwd=str(cwd),
                )
        except subprocess.TimeoutExpired as exc:
            raise KLayoutAdapterError("klayout_timeout", "KLayout exceeded its execution time limit.") from exc
        except OSError as exc:
            raise KLayoutAdapterError("klayout_unavailable", "Configured KLayout executable could not be started.") from exc
        return int(completed.returncode)

    @staticmethod
    def _inspection_script(source_path, report_path):
        source = json.dumps(str(source_path), ensure_ascii=True)
        report = json.dumps(str(report_path), ensure_ascii=True)
        return (
            "import json\n"
            "import klayout.db as db\n"
            "layout = db.Layout()\n"
            "layout.read(" + source + ")\n"
            "cells = list(layout.each_cell())\n"
            "layers = []\n"
            "for index, info in zip(layout.layer_indexes, layout.layer_infos):\n"
            "    layers.append({'index': int(index), 'layer': int(info.layer), "
            "'datatype': int(info.datatype), 'name': str(info.name)})\n"
            "summary = {'dbu': float(layout.dbu), 'cell_count': len(cells), "
            "'top_cells': [str(layout.cell(index).name) for index in layout.each_top_cell()], "
            "'layers': layers}\n"
            "with open(" + report + ", 'w', encoding='utf-8') as stream:\n"
            "    json.dump(summary, stream, sort_keys=True, indent=2)\n"
        )

    @staticmethod
    def _conversion_script(source_path, output_path, report_path):
        source = json.dumps(str(source_path), ensure_ascii=True)
        output = json.dumps(str(output_path), ensure_ascii=True)
        report = json.dumps(str(report_path), ensure_ascii=True)
        return (
            "import json\n"
            "import klayout.db as db\n"
            "layout = db.Layout()\n"
            "layout.read(" + source + ")\n"
            "layout.write(" + output + ")\n"
            "summary = {'dbu': float(layout.dbu), 'cell_count': len(list(layout.each_cell())), "
            "'output_format': " + json.dumps(output_path.suffix.lower()) + "}\n"
            "with open(" + report + ", 'w', encoding='utf-8') as stream:\n"
            "    json.dump(summary, stream, sort_keys=True, indent=2)\n"
        )

    def _register_outputs(self, output_dir):
        found = []
        total = 0
        for path in sorted(output_dir.rglob("*")):
            if path.is_symlink():
                raise KLayoutAdapterError("unsafe_output", "KLayout produced a symbolic-link output.")
            if not path.is_file():
                continue
            resolved = path.resolve()
            if output_dir.resolve() not in resolved.parents:
                raise KLayoutAdapterError("unsafe_output", "KLayout output escaped its workspace.")
            size = resolved.stat().st_size
            total += size
            if len(found) >= _MAX_OUTPUT_FILES or total > self.max_output_bytes:
                raise KLayoutAdapterError("output_limit", "KLayout output exceeded configured limits.")
            digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
            artifact_id = "klayout-" + digest[:24]
            if resolved.suffix.lower() in (".gds", ".gdsii", ".oas", ".oasis"):
                role, media = "output", "application/vnd.klayout.layout"
            elif resolved.suffix.lower() == ".lyrdb":
                role, media = "report", "application/vnd.klayout.report"
            else:
                role, media = "report", "application/json"
            ref = ArtifactRef(
                artifact_id, role, media, "artifact://klayout/" + artifact_id,
                digest, size,
            )
            self._artifacts[artifact_id] = resolved
            found.append(ref)
        return tuple(found)

    def submit(self, request):
        self.validate(request)
        source_path = self._resolve_input(request.input_artifacts[0])
        output_dir = self._output_dir(request)
        run_id = uuid.uuid4().hex
        try:
            if request.operation == "layout.drc":
                report_path = output_dir / "drc.lyrdb"
                argv = [
                    self.executable, "-b", "-r", str(self.drc_deck_path),
                    "-rd", "input=" + str(source_path),
                    "-rd", "report=" + str(report_path),
                ]
                return_code = self._run(argv, output_dir)
                if not report_path.is_file():
                    raise KLayoutAdapterError(
                        "klayout_drc_failed",
                        "Configured DRC deck did not produce its report (exit {}).".format(return_code),
                    )
                summary = "KLayout DRC deck completed; inspect the report for findings."
                metadata = {"exit_code": return_code, "deck": self.drc_deck_path.name}
            else:
                report_path = output_dir / "layout-summary.json"
                output_path = None
                with tempfile.TemporaryDirectory(prefix="ueif-klayout-") as script_root:
                    script_path = Path(script_root) / "ueif_layout_job.py"
                    if request.operation == "layout.inspect":
                        script = self._inspection_script(source_path, report_path)
                        summary = "KLayout layout inspection completed."
                        metadata = {}
                    else:
                        target_format = request.options["format"]
                        output_path = output_dir / (
                            "converted.gds" if target_format == "gds" else "converted.oas"
                        )
                        script = self._conversion_script(source_path, output_path, report_path)
                        summary = "KLayout layout conversion completed."
                        metadata = {"output_format": target_format}
                    script_path.write_text(script, encoding="utf-8")
                    argv = [self.executable, "-b", "-r", str(script_path)]
                    return_code = self._run(argv, output_dir)
                if return_code != 0 or not report_path.is_file():
                    raise KLayoutAdapterError(
                        "klayout_operation_failed",
                        "KLayout batch operation failed (exit {}).".format(return_code),
                    )
                metadata["exit_code"] = return_code
            outputs = self._register_outputs(output_dir)
            if not outputs:
                raise KLayoutAdapterError("missing_output", "KLayout operation produced no output artifacts.")
            result = EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "KLayout batch", "host-configured", "succeeded", summary,
                outputs, provider_metadata=metadata,
            )
            self._runs[run_id] = {"state": "succeeded", "result": result}
        except Exception as exc:
            code = getattr(exc, "code", "klayout_operation_failed")
            message = str(exc) if isinstance(exc, KLayoutAdapterError) else "KLayout operation failed; inspect trusted host diagnostics."
            self._runs[run_id] = {
                "state": "failed", "error_code": code,
                "error_message": message[:512], "request": request,
            }
        return run_id

    def status(self, job_id):
        run = self._runs.get(job_id)
        return run["state"] if run else "unknown"

    def cancel(self, job_id):
        # KLayout runs synchronously in the initial batch adapter.
        return False

    def result(self, job_id):
        run = self._runs.get(job_id)
        if run is None:
            raise KeyError(job_id)
        if run["state"] == "failed":
            request = run["request"]
            return EDAResult(
                request.digest(), _ADAPTER_ID, _ADAPTER_VERSION,
                "KLayout batch", "unknown", "failed",
                run["error_message"], error_code=run["error_code"],
            )
        return run["result"]

    def read_artifact(self, artifact):
        if not isinstance(artifact, ArtifactRef):
            raise TypeError("artifact must be an ArtifactRef")
        path = self._artifacts.get(artifact.artifact_id)
        if path is None or not path.is_file() or path.is_symlink():
            raise FileNotFoundError("KLayout artifact is unavailable")
        if path.stat().st_size > self.max_output_bytes:
            raise KLayoutAdapterError("output_limit", "KLayout artifact exceeds configured limits.")
        content = path.read_bytes()
        if len(content) != artifact.size_bytes or hashlib.sha256(content).hexdigest() != artifact.sha256:
            raise KLayoutAdapterError("artifact_integrity_failed", "KLayout artifact changed after registration.")
        return content


__all__ = ["KLayoutAdapterError", "KLayoutBatchAdapter"]
