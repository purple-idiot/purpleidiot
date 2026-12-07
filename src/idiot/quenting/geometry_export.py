"""Validated, technology-mapped layout geometry and optional export contracts.

This module validates Quenting's current circular qubit footprints and straight
coupler centerlines against an explicitly supplied PDK layer map. It defines
an adapter boundary for GDSII/OASIS export but ships no writer and performs no
foundry DRC/LVS, mask verification, or manufacturing qualification.
"""
import hashlib
import json
import math
import re
from dataclasses import dataclass

from .design_rules import DesignRuleDeck, validate_design_rule_deck
from .layout import QuantumChipLayout
from .pdk import PDKManifest, validate_pdk_manifest


GEOMETRY_EXPORT_SCHEMA_VERSION = "1.0"
_SUPPORTED_FORMATS = frozenset({"gdsii", "oasis"})
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_MEDIA_TYPES = {
    "gdsii": "application/vnd.gdsii",
    "oasis": "application/vnd.oasis.opendocument.graphics",
}


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _digest(value, label):
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


@dataclass(frozen=True)
class GeometryLayerBinding:
    """Explicit mapping from one Quenting geometry kind to a PDK layer."""

    geometry_kind: str
    layer_name: str
    purpose: str

    def __post_init__(self):
        for name in ("geometry_kind", "layer_name", "purpose"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.geometry_kind not in ("qubit", "coupler"):
            raise ValueError("geometry_kind must be qubit or coupler")

    def as_dict(self):
        return {"geometry_kind": self.geometry_kind,
                "layer_name": self.layer_name, "purpose": self.purpose}


@dataclass(frozen=True)
class GeometryValidationIssue:
    code: str
    message: str
    objects: tuple = ()

    def as_dict(self):
        return {"code": self.code, "message": self.message,
                "objects": list(self.objects)}


@dataclass(frozen=True)
class GeometryValidationReport:
    passed: bool
    design_id: str
    design_revision: str
    pdk_id: str
    pdk_revision: str
    pdk_manifest_digest: str
    layout_digest: str
    layer_bindings: tuple
    geometry: tuple
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed, "design_id": self.design_id,
            "design_revision": self.design_revision, "pdk_id": self.pdk_id,
            "pdk_revision": self.pdk_revision,
            "pdk_manifest_digest": self.pdk_manifest_digest,
            "layout_digest": self.layout_digest,
            "layer_bindings": [item.as_dict() for item in self.layer_bindings],
            "geometry": list(self.geometry),
            "errors": [item.as_dict() for item in self.errors],
            "warnings": list(self.warnings),
            "scope": "technology_layer_mapping_and_parametric_geometry_only",
        }


def _layout_payload(layout):
    return {
        "schema_version": 1, "units": "um",
        "chip_outline": {"width_um": layout.width_um,
                         "height_um": layout.height_um},
        "min_spacing_um": layout.min_spacing_um,
        "qubits": [
            {"identifier": item.identifier, "x_um": item.x_um,
             "y_um": item.y_um, "diameter_um": item.diameter_um,
             "kind": item.kind}
            for item in sorted(layout.qubits.values(), key=lambda item: item.identifier)
        ],
        "couplers": [
            {"identifier": item.identifier, "source": item.source,
             "target": item.target, "width_um": item.width_um}
            for item in sorted(layout.couplers.values(), key=lambda item: item.identifier)
        ],
        "scope": "parametric_layout_preview_not_fabrication_ready",
    }


def validate_layout_geometry(design_id, design_revision, layout, pdk_manifest,
                             layer_bindings, design_rule_deck=None):
    """Validate explicit layer mapping and generic geometry; never runs DRC."""
    design_id = _text(design_id, "design_id")
    design_revision = _text(design_revision, "design_revision")
    if not isinstance(layout, QuantumChipLayout):
        raise TypeError("layout must be a QuantumChipLayout")
    if not isinstance(pdk_manifest, PDKManifest):
        raise TypeError("pdk_manifest must be a PDKManifest")
    try:
        bindings = tuple(layer_bindings)
    except TypeError as exc:
        raise TypeError("layer_bindings must be iterable") from exc
    if any(not isinstance(item, GeometryLayerBinding) for item in bindings):
        raise TypeError("layer_bindings must contain GeometryLayerBinding values")
    if design_rule_deck is not None and not isinstance(design_rule_deck, DesignRuleDeck):
        raise TypeError("design_rule_deck must be a DesignRuleDeck or None")

    errors = []
    warnings = []
    pdk_report = validate_pdk_manifest(pdk_manifest)
    if not pdk_report.passed:
        errors.append(GeometryValidationIssue(
            "invalid_pdk_manifest", "PDK manifest failed schema/layer validation",
            (pdk_manifest.pdk_id, pdk_manifest.revision)))
    if pdk_manifest.units != "um":
        errors.append(GeometryValidationIssue(
            "unit_mismatch", "layout units are um; PDK units must match exactly (no conversion is inferred)",
            ("um", pdk_manifest.units)))

    layers = {item.name: item for item in pdk_manifest.layers}
    binding_by_kind = {}
    seen_layers = set()
    for binding in bindings:
        if binding.geometry_kind in binding_by_kind:
            errors.append(GeometryValidationIssue(
                "duplicate_geometry_kind_mapping", "geometry kind has more than one layer mapping",
                (binding.geometry_kind,)))
        else:
            binding_by_kind[binding.geometry_kind] = binding
        layer = layers.get(binding.layer_name)
        if layer is None:
            errors.append(GeometryValidationIssue(
                "unknown_pdk_layer", "mapping references a layer absent from the PDK manifest",
                (binding.geometry_kind, binding.layer_name)))
        elif layer.purpose != binding.purpose:
            errors.append(GeometryValidationIssue(
                "layer_purpose_mismatch", "mapping purpose does not match the PDK layer purpose",
                (binding.geometry_kind, binding.layer_name, binding.purpose, layer.purpose)))
        key = (binding.layer_name, binding.purpose)
        if key in seen_layers:
            errors.append(GeometryValidationIssue(
                "duplicate_layer_assignment", "multiple geometry kinds map to the same layer/purpose",
                key))
        seen_layers.add(key)

    required = set()
    if layout.qubits:
        required.add("qubit")
    if layout.couplers:
        required.add("coupler")
    for kind in sorted(required - set(binding_by_kind)):
        errors.append(GeometryValidationIssue(
            "missing_layer_mapping", "geometry kind has no explicit PDK layer mapping", (kind,)))
    for kind in sorted(set(binding_by_kind) - required):
        warnings.append("Layer mapping for unused geometry kind '{}' is retained.".format(kind))

    layout_report = layout.check()
    for violation in layout_report.violations:
        errors.append(GeometryValidationIssue(
            "layout:" + violation.code, violation.message, violation.objects))

    # Coupler centerlines are represented as straight segments. Require the
    # declared width to remain inside the chip outline; no routing/spacing DRC.
    for link in layout.couplers.values():
        half = link.width_um / 2.0
        first = layout.qubits.get(link.source)
        second = layout.qubits.get(link.target)
        if first is None or second is None:
            errors.append(GeometryValidationIssue(
                "unknown_coupler_endpoint", "coupler references an absent qubit",
                (link.identifier, link.source, link.target)))
            continue
        if (min(first.x_um, second.x_um) - half < 0
                or min(first.y_um, second.y_um) - half < 0
                or max(first.x_um, second.x_um) + half > layout.width_um
                or max(first.y_um, second.y_um) + half > layout.height_um):
            errors.append(GeometryValidationIssue(
                "coupler_out_of_bounds", "coupler centerline width exceeds chip outline",
                (link.identifier,)))

    if design_rule_deck is not None:
        deck_report = validate_design_rule_deck(design_rule_deck, pdk_manifest)
        if not deck_report.passed:
            errors.append(GeometryValidationIssue(
                "invalid_design_rule_binding",
                "design-rule metadata failed PDK identity/digest/layer validation",
                (design_rule_deck.deck_id, design_rule_deck.revision)))
        warnings.append(
            "Design-rule metadata is provenance only; its numeric rules are not evaluated against geometry.")
    else:
        warnings.append("No design-rule deck supplied; no PDK-specific rule checks are available.")

    warnings.extend((
        "Geometry is limited to circular qubit footprints and straight coupler centerlines.",
        "No polygonization, routing, enclosure, spacing, antenna, electrical or foundry DRC is performed.",
        "PDK identity and source provenance are caller-declared and are not authenticated.",
    ))
    payload = _layout_payload(layout)
    layout_digest = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
    ordered_bindings = tuple(sorted(
        bindings, key=lambda item: (item.geometry_kind, item.layer_name, item.purpose)))
    geometry = []
    for item in payload["qubits"]:
        binding = binding_by_kind.get("qubit")
        geometry.append(dict(item, geometry_kind="qubit",
                             layer_name=binding.layer_name if binding else None,
                             layer_purpose=binding.purpose if binding else None))
    for item in payload["couplers"]:
        binding = binding_by_kind.get("coupler")
        geometry.append(dict(item, geometry_kind="coupler",
                             layer_name=binding.layer_name if binding else None,
                             layer_purpose=binding.purpose if binding else None))
    geometry.sort(key=lambda item: (item["geometry_kind"], item["identifier"]))
    errors.sort(key=lambda item: (item.code, item.objects, item.message))
    return GeometryValidationReport(
        not errors, design_id, design_revision, pdk_manifest.pdk_id,
        pdk_manifest.revision, pdk_manifest.digest(), layout_digest,
        ordered_bindings, tuple(geometry), tuple(errors),
        tuple(dict.fromkeys(warnings)))


@dataclass(frozen=True)
class GeometryExportRequest:
    """Immutable export intent created only from a passing validation report."""

    export_id: str
    output_format: str
    validation_report: GeometryValidationReport
    schema_version: str = GEOMETRY_EXPORT_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "export_id", _text(self.export_id, "export_id"))
        if self.output_format not in _SUPPORTED_FORMATS:
            raise ValueError("output_format must be gdsii or oasis")
        if self.schema_version != GEOMETRY_EXPORT_SCHEMA_VERSION:
            raise ValueError("unsupported geometry export schema version")
        if not isinstance(self.validation_report, GeometryValidationReport):
            raise TypeError("validation_report must be a GeometryValidationReport")
        if not self.validation_report.passed:
            raise ValueError("geometry export requires a passing validation report")

    def as_dict(self):
        return {"schema_version": self.schema_version, "export_id": self.export_id,
                "output_format": self.output_format,
                "validation_report": self.validation_report.as_dict()}

    def digest(self):
        return hashlib.sha256(_canonical(self.as_dict()).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class GeometryExportCapabilities:
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    supported_formats: tuple

    def __post_init__(self):
        for name in ("adapter_id", "adapter_version", "tool_name", "tool_version"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        formats = tuple(self.supported_formats)
        if not formats or any(item not in _SUPPORTED_FORMATS for item in formats):
            raise ValueError("supported_formats must contain gdsii and/or oasis")
        if len(set(formats)) != len(formats):
            raise ValueError("supported_formats must be unique")
        object.__setattr__(self, "supported_formats", formats)


@dataclass(frozen=True)
class GeometryExportArtifact:
    name: str
    location: str
    media_type: str
    sha256: str

    def __post_init__(self):
        for name in ("name", "location", "media_type"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        _digest(self.sha256, "artifact sha256")


@dataclass(frozen=True)
class GeometryExportResult:
    output_format: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    request_digest: str
    status: str
    artifact: object = None
    summary: str = ""

    def __post_init__(self):
        for name in ("output_format", "adapter_id", "adapter_version", "tool_name",
                     "tool_version", "status"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        _digest(self.request_digest, "request_digest")
        if self.output_format not in _SUPPORTED_FORMATS:
            raise ValueError("unsupported output format")
        if self.status not in ("exported", "failed", "unknown"):
            raise ValueError("status must be exported, failed or unknown")
        if self.status == "exported":
            if not isinstance(self.artifact, GeometryExportArtifact):
                raise ValueError("exported result requires a GeometryExportArtifact")
            if self.artifact.media_type != _MEDIA_TYPES[self.output_format]:
                raise ValueError("artifact media type does not match requested format")
        elif self.artifact is not None:
            raise ValueError("non-exported result must not include an artifact")


@dataclass(frozen=True)
class GeometryExportReport:
    accepted: bool
    exported: bool
    status: str
    request_digest: str
    artifact: object
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "accepted": self.accepted, "exported": self.exported,
            "status": self.status, "request_digest": self.request_digest,
            "artifact": (None if self.artifact is None else {
                "name": self.artifact.name, "location": self.artifact.location,
                "media_type": self.artifact.media_type, "sha256": self.artifact.sha256}),
            "errors": [{"code": code, "message": message} for code, message in self.errors],
            "warnings": list(self.warnings),
            "scope": "explicit_export_adapter_report_not_artifact_or_foundry_verification",
        }


class GeometryExportRunner:
    """Invoke exactly one caller-supplied adapter; never discover or select tools."""

    def run(self, request, adapter):
        if not isinstance(request, GeometryExportRequest):
            raise TypeError("request must be a GeometryExportRequest")
        digest = request.digest()
        errors = []
        warnings = [
            "Adapter-reported export does not authenticate the tool or verify artifact bytes.",
            "Export output is not a foundry mask set, DRC/LVS pass or manufacturing authorization.",
        ]
        capabilities = getattr(adapter, "capabilities", None)
        if not isinstance(capabilities, GeometryExportCapabilities):
            return GeometryExportReport(False, False, "failed", digest, None,
                                        (("invalid_adapter", "adapter capabilities are missing or invalid"),),
                                        tuple(warnings))
        if request.output_format not in capabilities.supported_formats:
            return GeometryExportReport(False, False, "failed", digest, None,
                                        (("unsupported_format", "explicit adapter does not support requested format"),),
                                        tuple(warnings))
        try:
            result = adapter.run(request)
        except Exception as exc:
            return GeometryExportReport(False, False, "failed", digest, None,
                                        (("adapter_execution_failed", str(exc)),), tuple(warnings))
        if not isinstance(result, GeometryExportResult):
            return GeometryExportReport(False, False, "failed", digest, None,
                                        (("invalid_result", "adapter returned an invalid result object"),),
                                        tuple(warnings))
        expected = (request.output_format, capabilities.adapter_id,
                    capabilities.adapter_version, capabilities.tool_name,
                    capabilities.tool_version, digest)
        actual = (result.output_format, result.adapter_id, result.adapter_version,
                  result.tool_name, result.tool_version, result.request_digest)
        if actual != expected:
            errors.append(("result_identity_mismatch",
                           "adapter result does not match the exact request and declared tool identity"))
        if result.status != "exported":
            errors.append(("export_not_completed", "adapter did not report a completed export"))
        return GeometryExportReport(
            not errors, not errors and result.status == "exported",
            result.status if not errors else "failed", digest,
            result.artifact if not errors else None, tuple(errors), tuple(warnings))
