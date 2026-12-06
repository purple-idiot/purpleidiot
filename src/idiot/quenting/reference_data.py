"""Versioned reference datasets and strict, unit-preserving parameter mapping.

The module validates declared reference data. It does not convert units,
combine uncertainties, fit physical models, or establish experimental truth.
"""
from dataclasses import asdict, dataclass
import json
import math

from .device_model import DeviceParameter, _finite_number, _non_empty
from .models import SUPPORTED_PLATFORMS

REFERENCE_DATASET_SCHEMA_VERSION = "1.0"
UNCERTAINTY_SEMANTICS = (
    "unspecified",
    "standard_uncertainty",
    "expanded_uncertainty",
    "interval_half_width",
)


@dataclass(frozen=True)
class ReferenceParameterMapping:
    """Map one dataset parameter name to a canonical name without conversion."""

    source_name: str
    target_name: str
    unit: str

    def __post_init__(self):
        object.__setattr__(self, "source_name", _non_empty("source_name", self.source_name))
        object.__setattr__(self, "target_name", _non_empty("target_name", self.target_name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class ReferenceDataset:
    """Immutable, provenance-bearing collection of reference device parameters."""

    dataset_id: str
    version: str
    platform: str
    source: str
    parameters: tuple
    uncertainty_semantics: str = "unspecified"
    coverage_factor: float = None
    metadata: tuple = ()
    schema_version: str = REFERENCE_DATASET_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "dataset_id", _non_empty("dataset_id", self.dataset_id))
        object.__setattr__(self, "version", _non_empty("version", self.version))
        object.__setattr__(self, "source", _non_empty("source", self.source))
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError("unsupported platform: {}".format(self.platform))
        if self.schema_version != REFERENCE_DATASET_SCHEMA_VERSION:
            raise ValueError("unsupported reference dataset schema version")
        if self.uncertainty_semantics not in UNCERTAINTY_SEMANTICS:
            raise ValueError("unsupported uncertainty semantics")
        if self.uncertainty_semantics == "expanded_uncertainty":
            if self.coverage_factor is None:
                raise ValueError("expanded uncertainty requires a coverage_factor")
            object.__setattr__(
                self, "coverage_factor",
                _finite_number("coverage_factor", self.coverage_factor, allow_zero=False),
            )
        elif self.coverage_factor is not None:
            raise ValueError("coverage_factor is only valid for expanded uncertainty")

        parameters = tuple(self.parameters)
        if not parameters or any(not isinstance(item, DeviceParameter) for item in parameters):
            raise ValueError("parameters must contain at least one DeviceParameter")
        keys = [(item.name, item.qubit) for item in parameters]
        if len(keys) != len(set(keys)):
            raise ValueError("dataset parameter names must be unique within each qubit scope")
        object.__setattr__(self, "parameters", parameters)

        normalized = []
        for item in tuple(self.metadata):
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError("metadata entries must be key/value pairs")
            key, value = item
            normalized.append((_non_empty("metadata key", key), value))
        if len({item[0] for item in normalized}) != len(normalized):
            raise ValueError("metadata keys must be unique")
        try:
            json.dumps(dict(normalized), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("metadata values must be finite JSON-compatible values") from exc
        object.__setattr__(self, "metadata", tuple(sorted(normalized)))

    def as_dict(self):
        """Return the complete dataset contract as JSON-compatible values."""
        return {
            "schema_version": self.schema_version,
            "dataset_id": self.dataset_id,
            "version": self.version,
            "platform": self.platform,
            "source": self.source,
            "uncertainty_semantics": self.uncertainty_semantics,
            "coverage_factor": self.coverage_factor,
            "parameters": [item.as_dict() for item in self.parameters],
            "metadata": {key: value for key, value in self.metadata},
        }

    @classmethod
    def from_dict(cls, payload):
        """Load a dataset while rejecting unknown schema versions and bad values."""
        if not isinstance(payload, dict):
            raise TypeError("reference dataset payload must be a dictionary")
        parameters = tuple(
            DeviceParameter(**item) for item in payload.get("parameters", ())
        )
        metadata = tuple(payload.get("metadata", {}).items())
        return cls(
            dataset_id=payload.get("dataset_id"),
            version=payload.get("version"),
            platform=payload.get("platform"),
            source=payload.get("source"),
            parameters=parameters,
            uncertainty_semantics=payload.get("uncertainty_semantics", "unspecified"),
            coverage_factor=payload.get("coverage_factor"),
            metadata=metadata,
            schema_version=payload.get("schema_version", REFERENCE_DATASET_SCHEMA_VERSION),
        )

    def map_parameters(self, mappings):
        """Return canonical DeviceParameter values after strict name/unit mapping.

        Every distinct source parameter name must be mapped exactly once. Units
        must match exactly; this method intentionally performs no conversion.
        """
        mappings = tuple(mappings)
        if any(not isinstance(item, ReferenceParameterMapping) for item in mappings):
            raise TypeError("mappings must contain ReferenceParameterMapping values")
        by_source = {}
        for mapping in mappings:
            if mapping.source_name in by_source:
                raise ValueError("source parameter mappings must be unique")
            by_source[mapping.source_name] = mapping

        source_names = {item.name for item in self.parameters}
        if set(by_source) != source_names:
            missing = sorted(source_names - set(by_source))
            extra = sorted(set(by_source) - source_names)
            raise ValueError(
                "mapping coverage mismatch (missing: {}; unknown: {})".format(missing, extra)
            )

        mapped = []
        for parameter in self.parameters:
            mapping = by_source[parameter.name]
            if parameter.unit != mapping.unit:
                raise ValueError(
                    "unit mismatch for {}: dataset has {}, mapping declares {}".format(
                        parameter.name, parameter.unit, mapping.unit
                    )
                )
            mapped.append(DeviceParameter(
                name=mapping.target_name,
                value=parameter.value,
                unit=parameter.unit,
                source=parameter.source,
                uncertainty=parameter.uncertainty,
                method=parameter.method,
                recorded_at=parameter.recorded_at,
                confidence=parameter.confidence,
                qubit=parameter.qubit,
            ))

        mapped_keys = [(item.name, item.qubit) for item in mapped]
        if len(mapped_keys) != len(set(mapped_keys)):
            raise ValueError("mapping creates duplicate canonical parameter scopes")
        return tuple(mapped)
