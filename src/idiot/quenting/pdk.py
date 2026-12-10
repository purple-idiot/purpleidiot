"""Versioned, provenance-aware PDK manifest import contract.

This module imports caller-supplied technology and layer metadata. It does not
authenticate foundry sources, load rule decks, run DRC/LVS or imply sign-off.
"""
import hashlib
import json
from dataclasses import dataclass, field


PDK_MANIFEST_SCHEMA_VERSION = "1.0"
_SUPPORTED_UNITS = frozenset({"nm", "um", "mm"})


def _text(value, label, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _metadata(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


@dataclass(frozen=True)
class TechnologyLayer:
    """One technology layer with explicit numeric mapping and purpose."""

    name: str
    layer_number: int
    datatype: int
    purpose: str
    description: str = ""
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "name", _text(self.name, "layer name"))
        object.__setattr__(self, "purpose", _text(self.purpose, "layer purpose"))
        object.__setattr__(self, "description", _text(
            self.description, "layer description", allow_empty=True
        ))
        for label, value in (("layer_number", self.layer_number), ("datatype", self.datatype)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("{} must be a non-negative integer".format(label))
        object.__setattr__(self, "metadata", _metadata(self.metadata, "layer metadata"))

    def as_dict(self):
        return {
            "name": self.name,
            "layer_number": self.layer_number,
            "datatype": self.datatype,
            "purpose": self.purpose,
            "description": self.description,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class PDKManifest:
    """Caller-provided PDK identity, units, layer map and source provenance."""

    pdk_id: str
    revision: str
    units: str
    layers: tuple
    source_provenance: str
    foundry: str = ""
    metadata: dict = field(default_factory=dict)
    schema_version: str = PDK_MANIFEST_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "pdk_id", _text(self.pdk_id, "pdk_id"))
        object.__setattr__(self, "revision", _text(self.revision, "revision"))
        object.__setattr__(self, "source_provenance", _text(
            self.source_provenance, "source_provenance"
        ))
        object.__setattr__(self, "foundry", _text(self.foundry, "foundry", allow_empty=True))
        if self.schema_version != PDK_MANIFEST_SCHEMA_VERSION:
            raise ValueError("unsupported PDK manifest schema version")
        if not isinstance(self.units, str) or self.units not in _SUPPORTED_UNITS:
            raise ValueError("units must be one of nm, um or mm")
        layers = tuple(self.layers)
        if any(not isinstance(layer, TechnologyLayer) for layer in layers):
            raise TypeError("layers must contain TechnologyLayer values")
        object.__setattr__(self, "layers", layers)
        object.__setattr__(self, "metadata", _metadata(self.metadata, "PDK metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "pdk_id": self.pdk_id,
            "revision": self.revision,
            "foundry": self.foundry,
            "units": self.units,
            "source_provenance": self.source_provenance,
            "layers": [
                item.as_dict() for item in sorted(
                    self.layers, key=lambda item: (item.layer_number, item.datatype, item.name)
                )
            ],
            "metadata": self.metadata,
        }

    def canonical_json(self):
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)

    def digest(self):
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict):
            raise TypeError("PDK manifest document must be a mapping")
        expected = {
            "schema_version", "pdk_id", "revision", "foundry", "units",
            "source_provenance", "layers", "metadata",
        }
        if set(value) != expected:
            raise ValueError("PDK manifest fields do not match the schema")
        if not isinstance(value["layers"], list):
            raise TypeError("PDK layers must be a list")
        layers = []
        layer_fields = {
            "name", "layer_number", "datatype", "purpose", "description", "metadata"
        }
        for item in value["layers"]:
            if not isinstance(item, dict) or set(item) != layer_fields:
                raise ValueError("technology layer fields do not match the schema")
            layers.append(TechnologyLayer(
                item["name"], item["layer_number"], item["datatype"],
                item["purpose"], item["description"], item["metadata"],
            ))
        return cls(
            value["pdk_id"], value["revision"], value["units"], tuple(layers),
            value["source_provenance"], value["foundry"], value["metadata"],
            value["schema_version"],
        )


@dataclass(frozen=True)
class PDKImportIssue:
    code: str
    message: str
    objects: tuple = ()

    def as_dict(self):
        return {"code": self.code, "message": self.message, "objects": list(self.objects)}


@dataclass(frozen=True)
class PDKImportReport:
    passed: bool
    pdk_id: str
    revision: str
    layer_count: int
    source_provenance: str
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "pdk_id": self.pdk_id,
            "revision": self.revision,
            "layer_count": self.layer_count,
            "source_provenance": self.source_provenance,
            "errors": [item.as_dict() for item in self.errors],
            "warnings": list(self.warnings),
            "scope": "declared_pdk_manifest_and_layer_metadata_only",
        }


@dataclass(frozen=True)
class PDKImportResult:
    manifest: PDKManifest
    report: PDKImportReport

    def as_dict(self):
        return {
            "manifest": self.manifest.as_dict(),
            "manifest_digest": self.manifest.digest(),
            "report": self.report.as_dict(),
        }


def validate_pdk_manifest(manifest):
    """Validate schema-level layer identity; does not validate a foundry rule deck."""
    if not isinstance(manifest, PDKManifest):
        raise TypeError("manifest must be a PDKManifest")
    errors = []
    if not manifest.layers:
        errors.append(PDKImportIssue(
            "empty_layer_map", "PDK manifest must declare at least one technology layer"
        ))

    names = set()
    numeric_pairs = set()
    for layer in manifest.layers:
        if layer.name in names:
            errors.append(PDKImportIssue(
                "duplicate_layer_name", "technology layer name is duplicated",
                (layer.name,),
            ))
        names.add(layer.name)
        pair = (layer.layer_number, layer.datatype)
        if pair in numeric_pairs:
            errors.append(PDKImportIssue(
                "duplicate_layer_mapping", "layer number/datatype pair is duplicated",
                (str(layer.layer_number), str(layer.datatype), layer.name),
            ))
        numeric_pairs.add(pair)

    errors.sort(key=lambda item: (item.code, item.objects, item.message))
    warnings = (
        "PDK identity, revision and source provenance are caller-declared and are not independently authenticated.",
        "Layer metadata is not a DRC/LVS rule deck and does not establish geometry, electrical limits or foundry sign-off.",
        "No default technology, layer map, unit conversion or manufacturing flow is inferred.",
    )
    return PDKImportReport(
        not errors, manifest.pdk_id, manifest.revision, len(manifest.layers),
        manifest.source_provenance, tuple(errors), warnings,
    )


def import_pdk_manifest(document):
    """Import a strict manifest mapping or JSON document and return its validation report."""
    if isinstance(document, str):
        try:
            document = json.loads(document)
        except (TypeError, ValueError) as exc:
            raise ValueError("PDK manifest text must be valid JSON") from exc
    manifest = PDKManifest.from_dict(document)
    return PDKImportResult(manifest, validate_pdk_manifest(manifest))


def build_synthetic_reference_pdk_manifest():
    """Return an explicitly illustrative two-layer map, never a foundry PDK."""
    return PDKManifest(
        pdk_id="quenting-synthetic-transmon-reference",
        revision="1.0",
        units="um",
        layers=(
            TechnologyLayer(
                "metal", 1, 0, "metal",
                "Illustrative metal drawing layer; not a foundry layer definition.",
            ),
            TechnologyLayer(
                "junction", 2, 0, "junction",
                "Illustrative junction intent layer; not a foundry layer definition.",
            ),
        ),
        source_provenance=(
            "Quenting synthetic reference layer map; not supplied or authenticated by a foundry."
        ),
        foundry="",
        metadata={
            "classification": "synthetic_reference_layer_map",
            "not_for_fabrication": True,
        },
    )
