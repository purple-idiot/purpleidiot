"""Neutral, provider-independent EDA project and exchange contracts.

These records carry identity and artifact references only. Domain-specific design
models and tool execution remain owned by their host/domain adapters.
"""
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Optional, Tuple


EDA_CONTRACT_SCHEMA_VERSION = "1.0"
UEIF_PROJECT_FORMAT = "purple-idiot-ueif-project"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_ARTIFACT_ROLES = frozenset(("input", "output", "report", "log", "evidence"))
_RESULT_STATUSES = frozenset(("succeeded", "failed", "cancelled", "unknown"))


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _optional_text(value, label):
    if value is None:
        return None
    return _text(value, label)


def _json_mapping(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


def _digest(value, label, optional=False):
    if optional and value == "":
        return value
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _canonical_digest(value):
    rendered = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )
    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


def _unique(items, key, label):
    values = [key(item) for item in items]
    if len(values) != len(set(values)):
        raise ValueError("{} must be unique".format(label))


@dataclass(frozen=True)
class DesignRef:
    """Domain-owned design identity; no domain schema is interpreted here."""

    domain: str
    design_id: str
    revision: str
    content_digest: str = ""

    def __post_init__(self):
        for name in ("domain", "design_id", "revision"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        _digest(self.content_digest, "content_digest", optional=True)

    def as_dict(self):
        return {
            "domain": self.domain,
            "design_id": self.design_id,
            "revision": self.revision,
            "content_digest": self.content_digest,
        }


@dataclass(frozen=True)
class PayloadRef:
    """Opaque pointer to domain-native design data."""

    kind: str
    uri: str
    media_type: str = "application/json"

    def __post_init__(self):
        for name in ("kind", "uri", "media_type"):
            object.__setattr__(self, name, _text(getattr(self, name), name))

    def as_dict(self):
        return {"kind": self.kind, "uri": self.uri, "media_type": self.media_type}


@dataclass(frozen=True)
class ArtifactRef:
    """Immutable reference to an input, output, report, log or evidence artifact."""

    artifact_id: str
    role: str
    media_type: str
    location: str
    sha256: str
    size_bytes: Optional[int] = None

    def __post_init__(self):
        for name in ("artifact_id", "role", "media_type", "location"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.role not in _ARTIFACT_ROLES:
            raise ValueError("role must be input, output, report, log or evidence")
        _digest(self.sha256, "sha256")
        if self.size_bytes is not None and (
            isinstance(self.size_bytes, bool)
            or not isinstance(self.size_bytes, int)
            or self.size_bytes < 0
        ):
            raise ValueError("size_bytes must be a non-negative integer or None")

    def as_dict(self):
        return {
            "artifact_id": self.artifact_id,
            "role": self.role,
            "media_type": self.media_type,
            "location": self.location,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True)
class ProjectManifest:
    """Versioned, domain-neutral project envelope."""

    project_id: str
    name: str
    design_ref: DesignRef
    payload_ref: PayloadRef
    artifacts: Tuple[ArtifactRef, ...] = ()
    metadata: dict = field(default_factory=dict)
    format: str = UEIF_PROJECT_FORMAT
    schema_version: str = EDA_CONTRACT_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("project_id", "name"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.format != UEIF_PROJECT_FORMAT:
            raise ValueError("unsupported project format")
        if self.schema_version != EDA_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported project schema version")
        if not isinstance(self.design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        if not isinstance(self.payload_ref, PayloadRef):
            raise TypeError("payload_ref must be a PayloadRef")
        artifacts = tuple(self.artifacts)
        if any(not isinstance(item, ArtifactRef) for item in artifacts):
            raise TypeError("artifacts must contain ArtifactRef values")
        _unique(artifacts, lambda item: item.artifact_id, "artifact IDs")
        object.__setattr__(self, "artifacts", artifacts)
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "format": self.format,
            "schema_version": self.schema_version,
            "project_id": self.project_id,
            "name": self.name,
            "domain": self.design_ref.domain,
            "design_ref": self.design_ref.as_dict(),
            "payload_ref": self.payload_ref.as_dict(),
            "artifacts": [item.as_dict() for item in self.artifacts],
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        data = _json_mapping(value, "project manifest")
        if data.get("format") != UEIF_PROJECT_FORMAT:
            raise ValueError("unsupported project format")
        if data.get("schema_version") != EDA_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported project schema version")
        design = data.get("design_ref")
        payload = data.get("payload_ref")
        if not isinstance(design, dict) or not isinstance(payload, dict):
            raise ValueError("design_ref and payload_ref must be objects")
        if data.get("domain") != design.get("domain"):
            raise ValueError("domain must match design_ref.domain")
        artifacts = data.get("artifacts", [])
        if not isinstance(artifacts, list):
            raise TypeError("artifacts must be a list")
        return cls(
            project_id=data.get("project_id"),
            name=data.get("name"),
            design_ref=DesignRef(**design),
            payload_ref=PayloadRef(**payload),
            artifacts=tuple(ArtifactRef(**item) for item in artifacts),
            metadata=data.get("metadata", {}),
            format=data.get("format"),
            schema_version=data.get("schema_version"),
        )

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class ToolCapabilities:
    """Declared adapter/tool identity and supported operation/format surface."""

    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    operations: Tuple[str, ...]
    input_formats: Tuple[str, ...] = ()
    output_formats: Tuple[str, ...] = ()
    limits: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    schema_version: str = EDA_CONTRACT_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("adapter_id", "adapter_version", "tool_name", "tool_version"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != EDA_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported capabilities schema version")
        for name in ("operations", "input_formats", "output_formats"):
            raw_values = getattr(self, name)
            if isinstance(raw_values, str):
                raise TypeError("{} must be a sequence of strings, not a string".format(name))
            try:
                values = tuple(_text(item, name) for item in raw_values)
            except TypeError as exc:
                raise TypeError("{} must be a sequence of strings".format(name)) from exc
            if not values and name == "operations":
                raise ValueError("operations must not be empty")
            if len(values) != len(set(values)):
                raise ValueError("{} must not contain duplicates".format(name))
            object.__setattr__(self, name, values)
        object.__setattr__(self, "limits", _json_mapping(self.limits, "limits"))
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "operations": list(self.operations),
            "input_formats": list(self.input_formats),
            "output_formats": list(self.output_formats),
            "limits": self.limits,
            "metadata": self.metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EDARequest:
    """Immutable request envelope; input design semantics remain domain-owned."""

    request_id: str
    project_id: str
    design_ref: DesignRef
    operation: str
    input_artifacts: Tuple[ArtifactRef, ...] = ()
    options: dict = field(default_factory=dict)
    idempotency_key: Optional[str] = None
    schema_version: str = EDA_CONTRACT_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("request_id", "project_id", "operation"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != EDA_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported request schema version")
        if not isinstance(self.design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        artifacts = tuple(self.input_artifacts)
        if any(not isinstance(item, ArtifactRef) for item in artifacts):
            raise TypeError("input_artifacts must contain ArtifactRef values")
        if any(item.role != "input" for item in artifacts):
            raise ValueError("input_artifacts must contain only input-role artifacts")
        _unique(artifacts, lambda item: item.artifact_id, "input artifact IDs")
        object.__setattr__(self, "input_artifacts", artifacts)
        object.__setattr__(self, "options", _json_mapping(self.options, "options"))
        object.__setattr__(
            self, "idempotency_key", _optional_text(self.idempotency_key, "idempotency_key")
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "request_id": self.request_id,
            "project_id": self.project_id,
            "design_ref": self.design_ref.as_dict(),
            "operation": self.operation,
            "input_artifacts": [item.as_dict() for item in self.input_artifacts],
            "options": self.options,
            "idempotency_key": self.idempotency_key,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EDAResult:
    """Provider assertion tied to one immutable request and its output artifacts."""

    request_digest: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    status: str
    summary: str
    output_artifacts: Tuple[ArtifactRef, ...] = ()
    error_code: Optional[str] = None
    provider_metadata: dict = field(default_factory=dict)
    schema_version: str = EDA_CONTRACT_SCHEMA_VERSION

    def __post_init__(self):
        _digest(self.request_digest, "request_digest")
        for name in ("adapter_id", "adapter_version", "tool_name", "tool_version", "summary"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != EDA_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported result schema version")
        if self.status not in _RESULT_STATUSES:
            raise ValueError("status must be succeeded, failed, cancelled or unknown")
        artifacts = tuple(self.output_artifacts)
        if any(not isinstance(item, ArtifactRef) for item in artifacts):
            raise TypeError("output_artifacts must contain ArtifactRef values")
        if any(item.role not in ("output", "report", "log", "evidence") for item in artifacts):
            raise ValueError("output_artifacts cannot contain input-role artifacts")
        _unique(artifacts, lambda item: item.artifact_id, "output artifact IDs")
        object.__setattr__(self, "output_artifacts", artifacts)
        object.__setattr__(self, "error_code", _optional_text(self.error_code, "error_code"))
        if self.status == "failed" and not self.error_code:
            raise ValueError("failed results require an error_code")
        object.__setattr__(
            self, "provider_metadata", _json_mapping(self.provider_metadata, "provider_metadata")
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "request_digest": self.request_digest,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "status": self.status,
            "summary": self.summary,
            "output_artifacts": [item.as_dict() for item in self.output_artifacts],
            "error_code": self.error_code,
            "provider_metadata": self.provider_metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


__all__ = [
    "EDA_CONTRACT_SCHEMA_VERSION",
    "UEIF_PROJECT_FORMAT",
    "DesignRef",
    "PayloadRef",
    "ArtifactRef",
    "ProjectManifest",
    "ToolCapabilities",
    "EDARequest",
    "EDAResult",
]
