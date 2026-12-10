"""Strict structural reader for the subset of GDSII emitted by Quenting.

This reader is deliberately separate from the writer implementation. It checks
record framing, library/structure boundaries, supported element records,
coordinate payloads and layer/datatype assignments. It is not a substitute for
an independent EDA tool such as KLayout or for foundry verification.
"""
import hashlib
import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class GDSIIReadbackReport:
    passed: bool
    library_name: str
    cell_names: tuple
    boundary_count: int
    path_count: int
    layers: tuple
    database_unit_meters: float
    user_unit_meters: float
    byte_count: int
    byte_digest: str
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "library_name": self.library_name,
            "cell_names": list(self.cell_names),
            "boundary_count": self.boundary_count,
            "path_count": self.path_count,
            "layers": [{"layer": layer, "datatype": datatype}
                       for layer, datatype in self.layers],
            "database_unit_meters": self.database_unit_meters,
            "user_unit_meters": self.user_unit_meters,
            "byte_count": self.byte_count,
            "byte_digest": self.byte_digest,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "scope": "in_process_gdsii_subset_structural_readback_not_external_eda_signoff",
        }


def _real8(payload):
    if len(payload) != 8:
        raise ValueError("GDSII REAL8 payload must be exactly eight bytes")
    sign = -1.0 if payload[0] & 0x80 else 1.0
    exponent = (payload[0] & 0x7F) - 64
    mantissa = int.from_bytes(payload[1:], "big")
    if mantissa == 0:
        return 0.0
    return sign * (mantissa / float(1 << 56)) * (16.0 ** exponent)


def read_gdsii_stream(content):
    """Parse and validate one single-cell Quenting GDSII stream."""
    if not isinstance(content, (bytes, bytearray, memoryview)):
        raise TypeError("content must be bytes-like")
    content = bytes(content)
    if not content:
        raise ValueError("GDSII stream is empty")

    records = []
    offset = 0
    while offset < len(content):
        if offset + 4 > len(content):
            raise ValueError("truncated GDSII record header")
        length, record_type, data_type = struct.unpack(">HBB", content[offset:offset + 4])
        if length < 4 or length % 2:
            raise ValueError("GDSII record length must be even and at least four")
        end = offset + length
        if end > len(content):
            raise ValueError("GDSII record extends beyond stream boundary")
        records.append((record_type, data_type, content[offset + 4:end]))
        offset = end
    if offset != len(content):
        raise ValueError("GDSII stream has trailing partial data")

    expected_types = {
        0x00: 2, 0x01: 2, 0x02: 6, 0x03: 5, 0x04: 0,
        0x05: 2, 0x06: 6, 0x07: 0, 0x08: 0, 0x09: 0,
        0x0D: 2, 0x0E: 2, 0x0F: 3, 0x10: 3, 0x11: 0,
    }
    for record_type, data_type, payload in records:
        if record_type not in expected_types:
            raise ValueError("unsupported GDSII record type: 0x{:02x}".format(record_type))
        if data_type != expected_types[record_type]:
            raise ValueError("unexpected GDSII data type for record 0x{:02x}".format(record_type))

    if not records or records[0][0] != 0x00 or len(records[0][2]) != 2:
        raise ValueError("GDSII stream must begin with one HEADER record")
    if records[-1][0] != 0x04 or records[-1][2]:
        raise ValueError("GDSII stream must end with ENDLIB")
    if sum(1 for item in records if item[0] == 0x04) != 1:
        raise ValueError("GDSII stream must contain exactly one ENDLIB")

    library_name = None
    user_unit = None
    database_unit = None
    cell_names = []
    cell_open = False
    element_kind = None
    element_layer = None
    element_datatype = None
    element_width = None
    element_xy = None
    boundaries = 0
    paths = 0
    layers = set()
    library_open = False

    for index, (record_type, data_type, payload) in enumerate(records):
        if index == 0:
            continue
        if record_type == 0x01:
            if library_open or len(payload) != 24:
                raise ValueError("invalid BGNLIB placement or payload")
            library_open = True
        elif record_type == 0x02:
            if not library_open or library_name is not None or not payload:
                raise ValueError("invalid LIBNAME placement or payload")
            library_name = payload.rstrip(b"\0").decode("ascii")
        elif record_type == 0x03:
            if not library_open or user_unit is not None or len(payload) != 16:
                raise ValueError("invalid UNITS placement or payload")
            user_unit = _real8(payload[:8])
            database_unit = _real8(payload[8:])
            if user_unit <= 0 or database_unit <= 0:
                raise ValueError("GDSII units must be positive")
        elif record_type == 0x05:
            if not library_open or cell_open or len(payload) != 24:
                raise ValueError("invalid BGNSTR placement or payload")
            cell_open = True
        elif record_type == 0x06:
            if not cell_open or element_kind is not None or not payload:
                raise ValueError("invalid STRNAME placement or payload")
            cell_names.append(payload.rstrip(b"\0").decode("ascii"))
        elif record_type in (0x08, 0x09):
            if not cell_open or element_kind is not None:
                raise ValueError("nested or out-of-cell GDSII element")
            element_kind = record_type
            element_layer = None
            element_datatype = None
            element_width = None
            element_xy = None
        elif record_type == 0x0D:
            if element_kind is None or element_layer is not None or len(payload) != 2:
                raise ValueError("invalid LAYER record")
            element_layer = struct.unpack(">h", payload)[0]
            if element_layer < 0:
                raise ValueError("negative GDSII layer number")
        elif record_type == 0x0E:
            if element_kind is None or element_datatype is not None or len(payload) != 2:
                raise ValueError("invalid DATATYPE record")
            element_datatype = struct.unpack(">h", payload)[0]
            if element_datatype < 0:
                raise ValueError("negative GDSII datatype")
        elif record_type == 0x0F:
            if element_kind != 0x09 or element_width is not None or len(payload) != 4:
                raise ValueError("invalid WIDTH record")
            element_width = struct.unpack(">i", payload)[0]
            if element_width <= 0:
                raise ValueError("GDSII PATH width must be positive")
        elif record_type == 0x10:
            if element_kind is None or element_xy is not None or len(payload) < 16 or len(payload) % 8:
                raise ValueError("invalid XY record")
            values = struct.unpack(">" + "i" * (len(payload) // 4), payload)
            element_xy = tuple(zip(values[0::2], values[1::2]))
        elif record_type == 0x11:
            if element_kind is None or element_layer is None or element_datatype is None or element_xy is None:
                raise ValueError("incomplete GDSII element before ENDEL")
            if element_kind == 0x08:
                if len(element_xy) < 4 or element_xy[0] != element_xy[-1]:
                    raise ValueError("BOUNDARY must be closed and contain at least four points")
                boundaries += 1
            else:
                if len(element_xy) < 2 or element_width is None:
                    raise ValueError("PATH must contain two points and a positive width")
                paths += 1
            layers.add((element_layer, element_datatype))
            element_kind = None
        elif record_type == 0x07:
            if not cell_open or element_kind is not None or len(payload) != 0:
                raise ValueError("invalid ENDSTR placement")
            cell_open = False
        elif record_type == 0x04:
            if cell_open or not library_open or element_kind is not None:
                raise ValueError("ENDLIB encountered before closing structure")
            library_open = False

    if library_open or cell_open or element_kind is not None:
        raise ValueError("GDSII stream ended with an open library, structure or element")
    if not library_name or user_unit is None or database_unit is None:
        raise ValueError("GDSII library metadata is incomplete")
    if len(cell_names) != 1 or not cell_names[0]:
        raise ValueError("expected exactly one named GDSII structure")
    if boundaries + paths == 0:
        raise ValueError("GDSII structure contains no supported geometry elements")
    return GDSIIReadbackReport(
        True, library_name, tuple(cell_names), boundaries, paths,
        tuple(sorted(layers)), database_unit, user_unit, len(content),
        hashlib.sha256(content).hexdigest(), (),
        ("Reader supports the subset emitted by Quenting: BOUNDARY and PATH in one structure.",),
    )


def verify_chip_gdsii_export(export_bundle, layout_artifact):
    """Read back an export and bind counts and identities to its source layout."""
    from .gdsii_writer import ChipGDSIIExport
    from .layout_engine import PhysicalLayoutArtifact

    if not isinstance(export_bundle, ChipGDSIIExport):
        raise TypeError("export_bundle must be a ChipGDSIIExport")
    if not isinstance(layout_artifact, PhysicalLayoutArtifact):
        raise TypeError("layout_artifact must be a PhysicalLayoutArtifact")
    if export_bundle.layout_digest != layout_artifact.digest:
        raise ValueError("GDSII export is bound to a different layout artifact")
    if export_bundle.specification_digest != layout_artifact.specification_digest:
        raise ValueError("GDSII export is bound to a different chip specification")
    report = read_gdsii_stream(export_bundle.content)
    if report.byte_digest != export_bundle.byte_digest:
        raise ValueError("GDSII export byte digest does not match read-back")
    if report.cell_names != (export_bundle.cell_name,):
        raise ValueError("GDSII read-back cell name does not match export manifest")
    if report.boundary_count + report.path_count != layout_artifact.geometry_count:
        raise ValueError("GDSII read-back geometry count does not match source layout")
    return report


__all__ = ["GDSIIReadbackReport", "read_gdsii_stream", "verify_chip_gdsii_export"]
