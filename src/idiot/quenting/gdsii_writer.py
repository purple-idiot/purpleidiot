"""Deterministic, minimal GDSII writer for Quenting's declared geometry.

This writer emits a real GDSII stream containing polygonal approximations of
circular qubit footprints and PATH records for straight couplers. It consumes
only an explicitly validated geometry report and the exact matching PDK layer
map. It is not a foundry DRC/LVS engine or manufacturing sign-off tool.
"""
import hashlib
import math
import re
import struct

from .geometry_export import (
    GeometryExportArtifact, GeometryExportCapabilities, GeometryExportResult,
    GeometryExportRequest,
)
from .pdk import PDKManifest


_GDS_MEDIA_TYPE = "application/octet-stream"
_DB_UNITS_PER_UM = 1000
_CIRCLE_SEGMENTS = 64
_INT32_MIN = -(2 ** 31)
_INT32_MAX = (2 ** 31) - 1


def _record(record_type, data_type, payload=b""):
    length = 4 + len(payload)
    if length > 65535 or length % 2:
        raise ValueError("GDSII record length must be even and no greater than 65535")
    return struct.pack(">HBB", length, record_type, data_type) + payload


def _int2(record_type, values):
    values = tuple(values)
    return _record(record_type, 2, struct.pack(">" + "h" * len(values), *values))


def _int4(record_type, values):
    values = tuple(values)
    return _record(record_type, 3, struct.pack(">" + "i" * len(values), *values))


def _ascii(record_type, value):
    raw = value.encode("ascii")
    if len(raw) % 2:
        raw += b"\0"
    return _record(record_type, 6, raw)


def _real8(value):
    """Encode one positive IBM base-16 GDSII REAL8 value."""
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("GDSII REAL8 value must be finite and positive")
    exponent = 0
    while value >= 1.0:
        value /= 16.0
        exponent += 1
    while value < (1.0 / 16.0):
        value *= 16.0
        exponent -= 1
    encoded_exponent = exponent + 64
    if not 0 <= encoded_exponent <= 127:
        raise ValueError("GDSII REAL8 exponent is out of range")
    mantissa = int(value * (1 << 56))
    return bytes((encoded_exponent,)) + mantissa.to_bytes(7, "big")


def _xy(points):
    flattened = []
    for x, y in points:
        xi = int(round(float(x) * _DB_UNITS_PER_UM))
        yi = int(round(float(y) * _DB_UNITS_PER_UM))
        if not (_INT32_MIN <= xi <= _INT32_MAX and _INT32_MIN <= yi <= _INT32_MAX):
            raise ValueError("layout coordinate exceeds GDSII signed 32-bit range")
        flattened.extend((xi, yi))
    if len(flattened) < 4 or len(flattened) % 2:
        raise ValueError("GDSII XY requires at least two coordinate pairs")
    return _int4(0x10, flattened)


def _element_layer(layer):
    number, datatype = layer
    if not (0 <= number <= 32767 and 0 <= datatype <= 32767):
        raise ValueError("PDK layer number and datatype must fit GDSII signed 16-bit fields")
    return _int2(0x0D, (number,)) + _int2(0x0E, (datatype,))


def _boundary(points, layer):
    return (
        _record(0x08, 0) + _element_layer(layer) + _xy(points)
        + _record(0x11, 0)
    )


def _path(points, width_um, layer):
    width = int(round(float(width_um) * _DB_UNITS_PER_UM))
    if width <= 0 or width > _INT32_MAX:
        raise ValueError("coupler width is outside GDSII path-width range")
    return (
        _record(0x09, 0) + _element_layer(layer) + _int4(0x0F, (width,))
        + _xy(points) + _record(0x11, 0)
    )


def build_gdsii_bytes(request, pdk_manifest):
    """Build a GDSII stream from a passing Quenting geometry export request."""
    if not isinstance(request, GeometryExportRequest):
        raise TypeError("request must be a GeometryExportRequest")
    if request.output_format != "gdsii":
        raise ValueError("the built-in writer supports GDSII only")
    if not isinstance(pdk_manifest, PDKManifest):
        raise TypeError("pdk_manifest must be a PDKManifest")
    report = request.validation_report
    if not report.passed:
        raise ValueError("GDSII export requires a passing geometry validation report")
    if report.pdk_manifest_digest != pdk_manifest.digest():
        raise ValueError("supplied PDK manifest does not match the validated report")
    if pdk_manifest.units != "um":
        raise ValueError("GDSII writer requires the validated layout units to be um")

    pdk_layers = {item.name: (item.layer_number, item.datatype)
                  for item in pdk_manifest.layers}
    bindings = {
        item.geometry_kind: pdk_layers[item.layer_name]
        for item in report.layer_bindings
        if item.layer_name in pdk_layers
    }
    geometry = tuple(report.geometry)
    qubits = {item["identifier"]: item for item in geometry
              if item.get("geometry_kind") == "qubit"}
    if any(item.get("geometry_kind") not in ("qubit", "coupler") for item in geometry):
        raise ValueError("geometry report contains an unsupported geometry kind")

    elements = []
    for item in sorted(qubits.values(), key=lambda value: value["identifier"]):
        layer = bindings.get("qubit")
        if layer is None or item.get("layer_name") is None:
            raise ValueError("validated report is missing a qubit layer binding")
        radius = float(item["diameter_um"]) / 2.0
        points = []
        for index in range(_CIRCLE_SEGMENTS):
            angle = (2.0 * math.pi * index) / _CIRCLE_SEGMENTS
            points.append((
                float(item["x_um"]) + radius * math.cos(angle),
                float(item["y_um"]) + radius * math.sin(angle),
            ))
        points.append(points[0])
        elements.append(_boundary(points, layer))

    for item in sorted(
        (value for value in geometry if value.get("geometry_kind") == "coupler"),
        key=lambda value: value["identifier"],
    ):
        layer = bindings.get("coupler")
        if layer is None or item.get("layer_name") is None:
            raise ValueError("validated report is missing a coupler layer binding")
        source = qubits.get(item["source"])
        target = qubits.get(item["target"])
        if source is None or target is None:
            raise ValueError("coupler endpoint is absent from the geometry report")
        elements.append(_path(
            ((source["x_um"], source["y_um"]),
             (target["x_um"], target["y_um"])),
            item["width_um"], layer,
        ))

    name = re.sub(r"[^A-Za-z0-9_?]", "_", request.export_id)[:32] or "UEIF_LAYOUT"
    if not name[0].isalpha():
        name = "L_" + name[:30]
    dates = (2000, 1, 1, 0, 0, 0) * 2
    stream = bytearray()
    stream += _int2(0x00, (600,))
    stream += _int2(0x01, dates)
    stream += _ascii(0x02, "UEIF")
    stream += _record(0x03, 5, _real8(0.001) + _real8(1e-9))
    stream += _int2(0x05, dates)
    stream += _ascii(0x06, name)
    for element in elements:
        stream += element
    stream += _record(0x07, 0)
    stream += _record(0x04, 0)
    return bytes(stream)


class GDSIIGeometryWriterAdapter:
    """Built-in deterministic writer; byte persistence is delegated to host code."""

    def __init__(self, pdk_manifest, artifact_writer):
        if not isinstance(pdk_manifest, PDKManifest):
            raise TypeError("pdk_manifest must be a PDKManifest")
        if not callable(artifact_writer):
            raise TypeError("artifact_writer must be a trusted host callback")
        self.pdk_manifest = pdk_manifest
        self.artifact_writer = artifact_writer
        self.capabilities = GeometryExportCapabilities(
            "quenting.gdsii.writer", "1.0", "UEIF GDSII writer", "1.0", ("gdsii",)
        )

    def run(self, request):
        if not isinstance(request, GeometryExportRequest):
            raise TypeError("request must be a GeometryExportRequest")
        content = build_gdsii_bytes(request, self.pdk_manifest)
        digest = hashlib.sha256(content).hexdigest()
        name = request.export_id + ".gds"
        location = self.artifact_writer(name, content)
        if not isinstance(location, str) or not location.strip():
            raise ValueError("artifact_writer must return a non-empty trusted location")
        artifact = GeometryExportArtifact(
            name, location, _GDS_MEDIA_TYPE, digest,
        )
        return GeometryExportResult(
            "gdsii", self.capabilities.adapter_id,
            self.capabilities.adapter_version, self.capabilities.tool_name,
            self.capabilities.tool_version, request.digest(), "exported",
            artifact, "Generated GDSII stream from validated Quenting parametric geometry.",
        )


__all__ = ["build_gdsii_bytes", "GDSIIGeometryWriterAdapter"]
