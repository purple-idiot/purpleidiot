"""Host-mediated native artifact intake, registry and verified export contracts.

UEIF records immutable artifact metadata and conversion provenance. Hosts own
byte storage, readers/writers, access control and the trustworthiness of tool
identity; this module never opens paths, resolves URIs or fetches remote data.
"""
from dataclasses import dataclass
from typing import Callable, Optional, Protocol, Tuple, runtime_checkable

from .contracts import ArtifactRef, DesignRef, _canonical_digest, _text
from .provenance import ArtifactVerification, verify_artifact_bytes


ARTIFACT_REGISTRY_SCHEMA_VERSION = "1.0"
ARTIFACT_CONVERSION_SCHEMA_VERSION = "1.0"
_ARTIFACT_ORIGINS = frozenset(("native", "converted"))
_CONVERSION_REVIEW_STATES = frozenset(("pending", "approved", "rejected"))


@dataclass(frozen=True)
class NativeArtifactRecord:
    """Immutable metadata for one native or explicitly converted design artifact."""

    artifact_ref: ArtifactRef
    project_id: str
    design_ref: DesignRef
    source_tool: str
    source_tool_version: str
    format_name: str
    format_version: str
    recorded_at: str
    origin_kind: str = "native"
    conversion_id: str = ""
    schema_version: str = ARTIFACT_REGISTRY_SCHEMA_VERSION

    def __post_init__(self):
        if not isinstance(self.artifact_ref, ArtifactRef):
            raise TypeError("artifact_ref must be an ArtifactRef")
        if not isinstance(self.design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        for name in (
            "project_id", "source_tool", "source_tool_version",
            "format_name", "format_version", "recorded_at",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != ARTIFACT_REGISTRY_SCHEMA_VERSION:
            raise ValueError("unsupported artifact registry schema version")
        if self.origin_kind not in _ARTIFACT_ORIGINS:
            raise ValueError("origin_kind must be native or converted")
        conversion_id = self.conversion_id
        if self.origin_kind == "converted":
            conversion_id = _text(conversion_id, "conversion_id")
        elif conversion_id:
            raise ValueError("native artifacts cannot carry a conversion_id")
        object.__setattr__(self, "conversion_id", conversion_id)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "artifact_ref": self.artifact_ref.as_dict(),
            "project_id": self.project_id,
            "design_ref": self.design_ref.as_dict(),
            "source_tool": self.source_tool,
            "source_tool_version": self.source_tool_version,
            "format_name": self.format_name,
            "format_version": self.format_version,
            "recorded_at": self.recorded_at,
            "origin_kind": self.origin_kind,
            "conversion_id": self.conversion_id,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class ArtifactConversionRecord:
    """Explicit conversion lineage and human review state for one output artifact."""

    conversion_id: str
    source_artifact_id: str
    output_artifact_id: str
    conversion_tool: str
    conversion_tool_version: str
    operation: str
    review_status: str
    reviewer_ref: str = ""
    reviewed_at: str = ""
    rationale: str = ""
    schema_version: str = ARTIFACT_CONVERSION_SCHEMA_VERSION

    def __post_init__(self):
        for name in (
            "conversion_id", "source_artifact_id", "output_artifact_id",
            "conversion_tool", "conversion_tool_version", "operation",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.source_artifact_id == self.output_artifact_id:
            raise ValueError("conversion source and output artifacts must differ")
        if self.schema_version != ARTIFACT_CONVERSION_SCHEMA_VERSION:
            raise ValueError("unsupported artifact conversion schema version")
        if self.review_status not in _CONVERSION_REVIEW_STATES:
            raise ValueError("unsupported conversion review status")
        for name in ("reviewer_ref", "reviewed_at", "rationale"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))
            object.__setattr__(self, name, value.strip())
        if self.review_status == "approved" and (
            not self.reviewer_ref or not self.reviewed_at
        ):
            raise ValueError("approved conversions require reviewer_ref and reviewed_at")
        if self.review_status == "rejected" and not self.rationale:
            raise ValueError("rejected conversions require a rationale")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "conversion_id": self.conversion_id,
            "source_artifact_id": self.source_artifact_id,
            "output_artifact_id": self.output_artifact_id,
            "conversion_tool": self.conversion_tool,
            "conversion_tool_version": self.conversion_tool_version,
            "operation": self.operation,
            "review_status": self.review_status,
            "reviewer_ref": self.reviewer_ref,
            "reviewed_at": self.reviewed_at,
            "rationale": self.rationale,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@runtime_checkable
class ArtifactRegistry(Protocol):
    """Host-backed immutable metadata registry contract."""

    def register(self, record: NativeArtifactRecord) -> NativeArtifactRecord:
        ...

    def get(self, artifact_id: str) -> NativeArtifactRecord:
        ...

    def list_for_design(self, design_ref: DesignRef) -> Tuple[NativeArtifactRecord, ...]:
        ...

    def record_conversion(
        self, record: ArtifactConversionRecord
    ) -> ArtifactConversionRecord:
        ...

    def get_conversion(self, conversion_id: str) -> ArtifactConversionRecord:
        ...


class MemoryArtifactRegistry:
    """In-memory reference implementation; production persistence belongs to the host."""

    def __init__(self):
        self._records = {}
        self._conversions = {}

    def register(self, record):
        if not isinstance(record, NativeArtifactRecord):
            raise TypeError("record must be a NativeArtifactRecord")
        artifact_id = record.artifact_ref.artifact_id
        if artifact_id in self._records:
            raise ValueError("artifact_id is already registered")
        self._records[artifact_id] = record
        return record

    def get(self, artifact_id):
        artifact_id = _text(artifact_id, "artifact_id")
        return self._records[artifact_id]

    def list_for_design(self, design_ref):
        if not isinstance(design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        return tuple(
            record for record in self._records.values()
            if record.design_ref == design_ref
        )

    def record_conversion(self, record):
        if not isinstance(record, ArtifactConversionRecord):
            raise TypeError("record must be an ArtifactConversionRecord")
        if record.conversion_id in self._conversions:
            raise ValueError("conversion_id is already recorded")
        source = self.get(record.source_artifact_id)
        output = self.get(record.output_artifact_id)
        if source.project_id != output.project_id:
            raise ValueError("conversion artifacts must belong to the same project")
        if source.design_ref != output.design_ref:
            raise ValueError("conversion artifacts must belong to the same design revision")
        if output.origin_kind != "converted" or output.conversion_id != record.conversion_id:
            raise ValueError("output artifact must reference this conversion record")
        self._conversions[record.conversion_id] = record
        return record

    def get_conversion(self, conversion_id):
        conversion_id = _text(conversion_id, "conversion_id")
        return self._conversions[conversion_id]


def intake_artifact_bytes(
    registry: ArtifactRegistry,
    record: NativeArtifactRecord,
    content: bytes,
) -> ArtifactVerification:
    """Verify caller-supplied bytes before registering immutable artifact metadata."""
    if not isinstance(registry, ArtifactRegistry):
        raise TypeError("registry must implement ArtifactRegistry")
    if not isinstance(record, NativeArtifactRecord):
        raise TypeError("record must be a NativeArtifactRecord")
    verification = verify_artifact_bytes(record.artifact_ref, content)
    if verification.status != "verified":
        raise ValueError(
            "artifact bytes failed integrity verification: {}".format(verification.status)
        )
    registry.register(record)
    return verification


def export_artifact_bytes(
    registry: ArtifactRegistry,
    artifact_id: str,
    reader: Callable[[ArtifactRef], bytes],
) -> bytes:
    """Read through a trusted host callback and verify bytes before returning them."""
    if not isinstance(registry, ArtifactRegistry):
        raise TypeError("registry must implement ArtifactRegistry")
    if not callable(reader):
        raise TypeError("reader must be a callable host byte reader")
    record = registry.get(artifact_id)
    if record.origin_kind == "converted":
        conversion = registry.get_conversion(record.conversion_id)
        if conversion.output_artifact_id != artifact_id:
            raise ValueError("conversion record does not match output artifact")
        if conversion.review_status != "approved":
            raise PermissionError("converted artifact is not approved for export")
    content = reader(record.artifact_ref)
    verification = verify_artifact_bytes(record.artifact_ref, content)
    if verification.status != "verified":
        raise ValueError(
            "exported artifact bytes failed integrity verification: {}".format(
                verification.status
            )
        )
    return bytes(content)


__all__ = [
    "ARTIFACT_REGISTRY_SCHEMA_VERSION",
    "ARTIFACT_CONVERSION_SCHEMA_VERSION",
    "NativeArtifactRecord",
    "ArtifactConversionRecord",
    "ArtifactRegistry",
    "MemoryArtifactRegistry",
    "intake_artifact_bytes",
    "export_artifact_bytes",
]
