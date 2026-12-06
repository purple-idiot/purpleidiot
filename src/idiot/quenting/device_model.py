"""Versioned, provider-neutral device digital-twin data contracts.

These immutable value objects store declared parameters, units, uncertainty and
provenance. They do not infer missing values or claim physical validation.
"""
from dataclasses import asdict, dataclass
from datetime import datetime
import json
import math

from .models import SUPPORTED_PLATFORMS

DEVICE_MODEL_SCHEMA_VERSION = "1.0"


def _finite_number(name, value, allow_zero=True):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(name))
    if value < 0 or (not allow_zero and value == 0):
        raise ValueError("{} must be {}".format(name, "non-negative" if allow_zero else "positive"))
    return float(value)


def _non_empty(name, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value.strip()


def _timestamp(value):
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("recorded_at must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("recorded_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("recorded_at must include a timezone")
    return value


@dataclass(frozen=True)
class DeviceParameter:
    """One measured or declared device parameter with explicit provenance."""
    name: str
    value: float
    unit: str
    source: str
    uncertainty: float = None
    method: str = None
    recorded_at: str = None
    confidence: float = None
    qubit: int = None

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty("name", self.name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))
        object.__setattr__(self, "source", _non_empty("source", self.source))
        object.__setattr__(self, "value", _finite_number("value", self.value))
        if self.uncertainty is not None:
            object.__setattr__(self, "uncertainty", _finite_number("uncertainty", self.uncertainty))
        if self.method is not None:
            object.__setattr__(self, "method", _non_empty("method", self.method))
        object.__setattr__(self, "recorded_at", _timestamp(self.recorded_at))
        if self.confidence is not None:
            confidence = _finite_number("confidence", self.confidence)
            if confidence > 1:
                raise ValueError("confidence must be between 0 and 1")
            object.__setattr__(self, "confidence", confidence)
        if self.qubit is not None and (isinstance(self.qubit, bool) or not isinstance(self.qubit, int) or self.qubit < 0):
            raise ValueError("qubit must be a non-negative integer")

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class DeviceDigitalTwin:
    """Versioned device description; parameter values retain their source units."""
    device_id: str
    platform: str
    qubits: int
    parameters: tuple = ()
    connectivity: tuple = ()
    metadata: tuple = ()
    schema_version: str = DEVICE_MODEL_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "device_id", _non_empty("device_id", self.device_id))
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError("unsupported platform: {}".format(self.platform))
        if isinstance(self.qubits, bool) or not isinstance(self.qubits, int) or self.qubits < 1:
            raise ValueError("qubits must be a positive integer")
        if self.schema_version != DEVICE_MODEL_SCHEMA_VERSION:
            raise ValueError("unsupported device model schema version")
        parameters = tuple(self.parameters)
        if any(not isinstance(item, DeviceParameter) for item in parameters):
            raise TypeError("parameters must contain DeviceParameter values")
        keys = [(item.name, item.qubit) for item in parameters]
        if len(keys) != len(set(keys)):
            raise ValueError("parameter names must be unique within each qubit scope")
        if any(item.qubit is not None and item.qubit >= self.qubits for item in parameters):
            raise ValueError("parameter references an invalid qubit")
        object.__setattr__(self, "parameters", parameters)
        edges = []
        for edge in self.connectivity:
            if not isinstance(edge, (tuple, list)) or len(edge) != 2:
                raise ValueError("connectivity entries must be pairs")
            a, b = edge
            if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, int) or not isinstance(b, int):
                raise TypeError("connectivity indices must be integers")
            if a == b or min(a, b) < 0 or max(a, b) >= self.qubits:
                raise ValueError("connectivity references invalid qubits")
            edges.append((min(a, b), max(a, b)))
        object.__setattr__(self, "connectivity", tuple(sorted(set(edges))))
        metadata = tuple(self.metadata)
        normalized = []
        for item in metadata:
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
        """Return a JSON-compatible representation without unit conversion."""
        return {
            "schema_version": self.schema_version,
            "device_id": self.device_id,
            "platform": self.platform,
            "qubits": self.qubits,
            "connectivity": [list(edge) for edge in self.connectivity],
            "parameters": [item.as_dict() for item in self.parameters],
            "metadata": {key: value for key, value in self.metadata},
        }

    @classmethod
    def from_dict(cls, payload):
        """Load a serialized model while rejecting unknown schema versions."""
        if not isinstance(payload, dict):
            raise TypeError("device model payload must be a dictionary")
        parameters = tuple(DeviceParameter(**item) for item in payload.get("parameters", ()))
        metadata = tuple(payload.get("metadata", {}).items())
        return cls(
            device_id=payload.get("device_id"),
            platform=payload.get("platform"),
            qubits=payload.get("qubits"),
            connectivity=tuple(tuple(edge) for edge in payload.get("connectivity", ())),
            parameters=parameters,
            metadata=metadata,
            schema_version=payload.get("schema_version", DEVICE_MODEL_SCHEMA_VERSION),
        )
