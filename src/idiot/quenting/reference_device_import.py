"""Explicit, provenance-preserving reference dataset imports into device twins.

Imports require caller-defined name/unit mappings and never convert units,
overwrite existing parameters, infer values, or validate physical accuracy.
"""
from dataclasses import dataclass

from .device_model import DeviceDigitalTwin, _non_empty
from .reference_data import ReferenceDataset, ReferenceParameterMapping
from .reference_manifest import ReferenceDatasetManifest

REFERENCE_DEVICE_IMPORT_SCHEMA_VERSION = "1.0"
_IMPORT_HISTORY_KEY = "quenting.reference_dataset_imports"


@dataclass(frozen=True)
class ReferenceDatasetDeviceImportResult:
    """Result and audit record for one explicit dataset-to-device import."""

    device: DeviceDigitalTwin
    dataset_id: str
    dataset_version: str
    dataset_source: str
    uncertainty_semantics: str
    coverage_factor: float
    evidence_classification: str
    manifest_digest: str
    mappings: tuple
    imported_parameters: tuple
    provenance: tuple

    def __post_init__(self):
        if not isinstance(self.device, DeviceDigitalTwin):
            raise TypeError("device must be a DeviceDigitalTwin")
        object.__setattr__(self, "dataset_id", _non_empty("dataset_id", self.dataset_id))
        object.__setattr__(self, "dataset_version", _non_empty("dataset_version", self.dataset_version))
        object.__setattr__(self, "dataset_source", _non_empty("dataset_source", self.dataset_source))
        if not isinstance(self.mappings, tuple) or any(
            not isinstance(item, ReferenceParameterMapping) for item in self.mappings
        ):
            raise TypeError("mappings must be a tuple of ReferenceParameterMapping values")
        if not isinstance(self.imported_parameters, tuple):
            raise TypeError("imported_parameters must be a tuple")
        object.__setattr__(self, "provenance", tuple(self.provenance))

    @property
    def imported_count(self):
        return len(self.imported_parameters)

    def as_dict(self):
        """Return a JSON-compatible audit record and resulting digital twin."""
        return {
            "schema_version": REFERENCE_DEVICE_IMPORT_SCHEMA_VERSION,
            "device": self.device.as_dict(),
            "dataset": {
                "dataset_id": self.dataset_id,
                "version": self.dataset_version,
                "source": self.dataset_source,
                "uncertainty_semantics": self.uncertainty_semantics,
                "coverage_factor": self.coverage_factor,
                "evidence_classification": self.evidence_classification,
                "manifest_digest": self.manifest_digest,
            },
            "mappings": [item.as_dict() for item in self.mappings],
            "imported_parameters": [item.as_dict() for item in self.imported_parameters],
            "provenance": {key: value for key, value in self.provenance},
        }


def import_reference_dataset_to_device(dataset_or_manifest, device, mappings):
    """Import a complete reference dataset using explicit exact-unit mappings.

    A ReferenceDatasetManifest is preferred when manifest provenance is
    available. A bare ReferenceDataset remains supported, but manifest-only
    provenance fields and a manifest digest remain explicitly absent.
    """
    if not isinstance(device, DeviceDigitalTwin):
        raise TypeError("device must be a DeviceDigitalTwin")

    if isinstance(dataset_or_manifest, ReferenceDatasetManifest):
        manifest = dataset_or_manifest
        dataset = manifest.dataset
        manifest_fields = {
            "manifest_schema_version": manifest.schema_version,
            "source_uri": manifest.source_uri,
            "citation": manifest.citation,
            "publisher": manifest.publisher,
            "license_terms": manifest.license_terms,
            "retrieved_at": manifest.retrieved_at,
            "evidence_classification": manifest.evidence_classification,
            "content_digest": manifest.content_digest,
        }
        evidence_classification = manifest.evidence_classification
        manifest_digest = manifest.content_digest
    elif isinstance(dataset_or_manifest, ReferenceDataset):
        dataset = dataset_or_manifest
        manifest_fields = {
            "manifest_schema_version": None,
            "source_uri": None,
            "citation": None,
            "publisher": None,
            "license_terms": None,
            "retrieved_at": None,
            "evidence_classification": "unspecified",
            "content_digest": None,
        }
        evidence_classification = "unspecified"
        manifest_digest = None
    else:
        raise TypeError("dataset_or_manifest must be a ReferenceDataset or ReferenceDatasetManifest")

    if dataset.platform != device.platform:
        raise ValueError(
            "platform mismatch: dataset is {}, device is {}".format(
                dataset.platform, device.platform
            )
        )

    mappings = tuple(mappings)
    if any(not isinstance(item, ReferenceParameterMapping) for item in mappings):
        raise TypeError("mappings must contain ReferenceParameterMapping values")

    mapped_parameters = dataset.map_parameters(mappings)
    existing_scopes = {(item.name, item.qubit) for item in device.parameters}
    imported_scopes = {(item.name, item.qubit) for item in mapped_parameters}
    collisions = sorted(
        existing_scopes & imported_scopes,
        key=lambda item: (item[0], -1 if item[1] is None else item[1]),
    )
    if collisions:
        raise ValueError(
            "import would overwrite existing device parameter scopes: {}".format(collisions)
        )

    history = dict(device.metadata).get(_IMPORT_HISTORY_KEY, [])
    if not isinstance(history, list):
        raise ValueError(
            "device metadata key {} must contain an import-history array".format(
                _IMPORT_HISTORY_KEY
            )
        )

    provenance = {
        "dataset_schema_version": dataset.schema_version,
        "dataset_id": dataset.dataset_id,
        "dataset_version": dataset.version,
        "dataset_platform": dataset.platform,
        "dataset_source": dataset.source,
        "dataset_uncertainty_semantics": dataset.uncertainty_semantics,
        "dataset_coverage_factor": dataset.coverage_factor,
        "dataset_metadata": {key: value for key, value in dataset.metadata},
        "manifest": manifest_fields,
    }
    mapping_records = [item.as_dict() for item in mappings]
    import_record = {
        "schema_version": REFERENCE_DEVICE_IMPORT_SCHEMA_VERSION,
        "device_id": device.device_id,
        "dataset": provenance,
        "mappings": mapping_records,
        "imported_parameter_scopes": [
            {"name": item.name, "qubit": item.qubit, "unit": item.unit}
            for item in mapped_parameters
        ],
    }
    updated_history = list(history) + [import_record]
    updated_metadata = dict(device.metadata)
    updated_metadata[_IMPORT_HISTORY_KEY] = updated_history

    updated_device = DeviceDigitalTwin(
        device_id=device.device_id,
        platform=device.platform,
        qubits=device.qubits,
        parameters=device.parameters + mapped_parameters,
        connectivity=device.connectivity,
        metadata=tuple(updated_metadata.items()),
        schema_version=device.schema_version,
    )

    return ReferenceDatasetDeviceImportResult(
        device=updated_device,
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.version,
        dataset_source=dataset.source,
        uncertainty_semantics=dataset.uncertainty_semantics,
        coverage_factor=dataset.coverage_factor,
        evidence_classification=evidence_classification,
        manifest_digest=manifest_digest,
        mappings=mappings,
        imported_parameters=mapped_parameters,
        provenance=tuple(provenance.items()),
    )
