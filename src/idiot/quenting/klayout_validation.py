"""Optional external KLayout read-back for generated Quenting GDSII.

This adapter uses the host-installed KLayout executable in batch mode and does
not import the standalone KLayout Python package into Quenting.
"""
import hashlib
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class KLayoutReadbackReport:
    passed: bool
    tool_version: str
    cell_names: tuple
    cell_count: int
    shape_count: int
    layers: tuple
    database_unit_um: float
    byte_digest: str
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "tool": "KLayout",
            "tool_version": self.tool_version,
            "cell_names": list(self.cell_names),
            "cell_count": self.cell_count,
            "shape_count": self.shape_count,
            "layers": [
                {"layer": item[0], "datatype": item[1], "shape_count": item[2]}
                for item in self.layers
            ],
            "database_unit_um": self.database_unit_um,
            "byte_digest": self.byte_digest,
            "warnings": list(self.warnings),
            "scope": "external_klayout_readback_not_pdk_drc_or_foundry_signoff",
        }


def _klayout_script():
    return (
        "import json\n"
        "import klayout.db as db\n"
        "layout = db.Layout()\n"
        "layout.read(input)\n"
        "cells = list(layout.each_cell())\n"
        "top_indices = list(layout.each_top_cell())\n"
        "layers = []\n"
        "for index, info in zip(layout.layer_indexes, layout.layer_infos):\n"
        "    count = 0\n"
        "    for cell_index in top_indices:\n"
        "        count += int(layout.cell(cell_index).shapes(index).size())\n"
        "    layers.append({'layer': int(info.layer), 'datatype': int(info.datatype), "
        "'shape_count': count})\n"
        "summary = {'dbu': float(layout.dbu), 'cell_count': len(cells), "
        "'top_cells': [str(layout.cell(index).name) for index in top_indices], "
        "'layers': layers}\n"
        "with open(report, 'w', encoding='utf-8') as stream:\n"
        "    json.dump(summary, stream, sort_keys=True)\n"
    )


def inspect_gdsii_with_klayout(export_bundle, layout_artifact, executable=None,
                               timeout_seconds=60, runner=None):
    """Read a generated GDSII file using the host-installed KLayout CLI."""
    from .gdsii_validation import verify_chip_gdsii_export

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    if runner is None:
        selected = shutil.which(executable or "klayout")
        if selected is None:
            raise FileNotFoundError("KLayout executable was not found on PATH")
        runner = subprocess.run
    else:
        selected = str(executable or "klayout")
    in_process = verify_chip_gdsii_export(export_bundle, layout_artifact)
    version_result = runner(
        [selected, "-v"], capture_output=True, text=True,
        timeout=timeout_seconds, check=False,
    )
    if version_result.returncode != 0:
        raise RuntimeError("KLayout version probe failed: {}".format(
            (version_result.stderr or version_result.stdout or "").strip()))
    version = (version_result.stdout or version_result.stderr or "").strip()
    if not version:
        raise RuntimeError("KLayout version probe returned no version text")

    with tempfile.TemporaryDirectory(prefix="quenting-klayout-") as temporary:
        root = Path(temporary)
        source = root / "quenting-layout.gds"
        script = root / "inspect_gdsii.py"
        report_path = root / "readback.json"
        source.write_bytes(export_bundle.content)
        script.write_text(_klayout_script(), encoding="utf-8")
        command = [
            selected, "-b", "-r", str(script),
            "-rd", "input=" + str(source),
            "-rd", "report=" + str(report_path),
        ]
        result = runner(
            command, capture_output=True, text=True,
            timeout=timeout_seconds, check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("KLayout GDSII read-back failed: {}".format(
                (result.stderr or result.stdout or "").strip()))
        if not report_path.is_file():
            raise RuntimeError("KLayout did not produce its read-back report")
        summary = json.loads(report_path.read_text(encoding="utf-8"))

    cell_names = tuple(summary.get("top_cells", ()))
    if summary.get("cell_count") != 1 or cell_names != (export_bundle.cell_name,):
        raise ValueError("KLayout cell read-back does not match the export manifest")
    layers = tuple(sorted(
        (int(item["layer"]), int(item["datatype"]), int(item["shape_count"]))
        for item in summary.get("layers", ())
    ))
    if sum(item[2] for item in layers) != layout_artifact.geometry_count:
        raise ValueError("KLayout shape count does not match the source layout")
    if {(item[0], item[1]) for item in layers} != set(in_process.layers):
        raise ValueError("KLayout layer/datatype read-back does not match GDSII stream")
    dbu = float(summary.get("dbu", 0.0))
    if abs(dbu - 0.001) > 1e-12:
        raise ValueError("KLayout database unit does not match the GDSII writer's 1 nm grid")
    return KLayoutReadbackReport(
        True, version, cell_names, 1, sum(item[2] for item in layers),
        layers, dbu, hashlib.sha256(export_bundle.content).hexdigest(),
        ("KLayout independently parsed the generated GDSII stream.",
         "This read-back does not execute a PDK rule deck or certify fabrication readiness."),
    )


__all__ = ["KLayoutReadbackReport", "inspect_gdsii_with_klayout"]
