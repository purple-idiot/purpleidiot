"""Artifact integrity checks and reproducible UEIF provenance records.

The host supplies artifact bytes and durable storage. This module does not read
URIs, access filesystems, fetch remote objects, or persist records by itself.
"""
import hashlib
from dataclasses import dataclass, field
from typing import Protocol, Tuple, runtime_checkable

from .contracts import (
    ArtifactRef,
    DesignRef,
    EDARequest,
    EDAResult,
    ProjectManifest,
    _canonical_digest,
    _digest,
    _json_mapping,
    _text,
)
from .jobs import EDAJob


VERIFICATION_STATUSES = frozenset((
    "verified", "digest_mismatch", "size_mismatch", "unavailable",
))


@dataclass(frozen=True)
class ArtifactVerification:
    """Integrity outcome for bytes supplied by a host or an unavailable reference."""

    artifact_id: str
    status: str
    expected_sha256: str
    actual_sha256: str = ""
    expected_size_bytes: int = None
    actual_size_bytes: int = None

    def __post_init__(self):
        object.__setattr__(self, "artifact_id", _text(self.artifact_id, "artifact_id"))
        if self.status not in VERIFICATION_STATUSES:
            raise ValueError("unsupported artifact verification status")
        _digest(self.expected_sha256, "expected_sha256")
        _digest(self.actual_sha256, "actual_sha256", optional=True)
        for name in ("expected_size_bytes", "actual_size_bytes"):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError("{} must be a non-negative integer or None".format(name))
        if self.status == "unavailable":
            if self.actual_sha256 or self.actual_size_bytes is not None:
                raise ValueError("unavailable verification cannot claim actual byte measurements")
        else:
            if not self.actual_sha256 or self.actual_size_bytes is None:
                raise ValueError("byte verification requires actual digest and size measurements")
            if self.status == "verified" and (
                self.actual_sha256 != self.expected_sha256
                or (
                    self.expected_size_bytes is not None
                    and self.actual_size_bytes != self.expected_size_bytes
                )
            ):
                raise ValueError("verified status requires matching digest and size")
            if self.status == "digest_mismatch" and (
                self.actual_sha256 == self.expected_sha256
                or (
                    self.expected_size_bytes is not None
                    and self.actual_size_bytes != self.expected_size_bytes
                )
            ):
                raise ValueError("digest_mismatch status requires only a digest mismatch")
            if self.status == "size_mismatch" and (
                self.expected_size_bytes is None
                or self.actual_size_bytes == self.expected_size_bytes
            ):
                raise ValueError("size_mismatch status requires a size mismatch")

    def as_dict(self):
        return {
            "artifact_id": self.artifact_id,
            "status": self.status,
            "expected_sha256": self.expected_sha256,
            "actual_sha256": self.actual_sha256,
            "expected_size_bytes": self.expected_size_bytes,
            "actual_size_bytes": self.actual_size_bytes,
        }


def verify_artifact_bytes(artifact, content):
    """Verify caller-supplied bytes against an ArtifactRef's digest and optional size."""
    if not isinstance(artifact, ArtifactRef):
        raise TypeError("artifact must be an ArtifactRef")
    if not isinstance(content, (bytes, bytearray, memoryview)):
        raise TypeError("content must be bytes-like")
    data = bytes(content)
    actual_digest = hashlib.sha256(data).hexdigest()
    actual_size = len(data)
    if artifact.size_bytes is not None and actual_size != artifact.size_bytes:
        status = "size_mismatch"
    elif actual_digest != artifact.sha256:
        status = "digest_mismatch"
    else:
        status = "verified"
    return ArtifactVerification(
        artifact_id=artifact.artifact_id,
        status=status,
        expected_sha256=artifact.sha256,
        actual_sha256=actual_digest,
        expected_size_bytes=artifact.size_bytes,
        actual_size_bytes=actual_size,
    )


def mark_artifact_unavailable(artifact):
    """Record that an external artifact reference could not be read by the host."""
    if not isinstance(artifact, ArtifactRef):
        raise TypeError("artifact must be an ArtifactRef")
    return ArtifactVerification(
        artifact_id=artifact.artifact_id,
        status="unavailable",
        expected_sha256=artifact.sha256,
        expected_size_bytes=artifact.size_bytes,
    )


@dataclass(frozen=True)
class ProvenanceRecord:
    """Immutable chain linking a project, request, provider result and artifacts."""

    provenance_id: str
    project_id: str
    project_digest: str
    design_ref: DesignRef
    request_id: str
    request_digest: str
    result_digest: str
    job_id: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    status: str
    submitted_at: str
    completed_at: str
    input_artifacts: Tuple[ArtifactRef, ...] = ()
    output_artifacts: Tuple[ArtifactRef, ...] = ()
    verifications: Tuple[ArtifactVerification, ...] = ()
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in (
            "provenance_id", "project_id", "request_id", "job_id",
            "adapter_id", "adapter_version", "tool_name", "tool_version",
            "status", "submitted_at", "completed_at",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        for name in ("project_digest", "request_digest", "result_digest"):
            _digest(getattr(self, name), name)
        if not isinstance(self.design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        if self.status not in ("succeeded", "failed", "cancelled", "unknown"):
            raise ValueError("provenance status must be terminal")
        inputs = tuple(self.input_artifacts)
        outputs = tuple(self.output_artifacts)
        verifications = tuple(self.verifications)
        if any(not isinstance(item, ArtifactRef) for item in inputs + outputs):
            raise TypeError("provenance artifacts must be ArtifactRef values")
        if any(not isinstance(item, ArtifactVerification) for item in verifications):
            raise TypeError("verifications must contain ArtifactVerification values")
        artifact_ids = [item.artifact_id for item in inputs + outputs]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("provenance artifact IDs must be unique")
        verification_ids = [item.artifact_id for item in verifications]
        if len(verification_ids) != len(set(verification_ids)):
            raise ValueError("artifact verification IDs must be unique")
        if set(verification_ids) != set(artifact_ids):
            raise ValueError("every provenance artifact requires exactly one verification record")
        artifacts_by_id = {
            item.artifact_id: item for item in inputs + outputs
        }
        for verification in verifications:
            artifact = artifacts_by_id[verification.artifact_id]
            if (
                verification.expected_sha256 != artifact.sha256
                or verification.expected_size_bytes != artifact.size_bytes
            ):
                raise ValueError("verification record does not match its artifact reference")
        object.__setattr__(self, "input_artifacts", inputs)
        object.__setattr__(self, "output_artifacts", outputs)
        object.__setattr__(self, "verifications", verifications)
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "provenance_id": self.provenance_id,
            "project_id": self.project_id,
            "project_digest": self.project_digest,
            "design_ref": self.design_ref.as_dict(),
            "request_id": self.request_id,
            "request_digest": self.request_digest,
            "result_digest": self.result_digest,
            "job_id": self.job_id,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "status": self.status,
            "submitted_at": self.submitted_at,
            "completed_at": self.completed_at,
            "input_artifacts": [item.as_dict() for item in self.input_artifacts],
            "output_artifacts": [item.as_dict() for item in self.output_artifacts],
            "verifications": [item.as_dict() for item in self.verifications],
            "metadata": self.metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


def build_provenance_record(
    manifest, request, result, job, provenance_id,
    verifications=(), metadata=None,
):
    """Build a provenance chain after checking project/request/result/job identity."""
    if not isinstance(manifest, ProjectManifest):
        raise TypeError("manifest must be a ProjectManifest")
    if not isinstance(request, EDARequest):
        raise TypeError("request must be an EDARequest")
    if not isinstance(result, EDAResult):
        raise TypeError("result must be an EDAResult")
    if not isinstance(job, EDAJob):
        raise TypeError("job must be an EDAJob")
    if manifest.project_id != request.project_id:
        raise ValueError("request project_id does not match project manifest")
    if manifest.design_ref != request.design_ref:
        raise ValueError("request design_ref does not match project manifest")
    request_digest = request.digest()
    if result.request_digest != request_digest or job.request_digest != request_digest:
        raise ValueError("request digest does not match result and job")
    if job.request_id != request.request_id:
        raise ValueError("job request_id does not match request")
    if job.adapter_id != result.adapter_id:
        raise ValueError("job adapter_id does not match result")
    if not job.terminal:
        raise ValueError("provenance requires a terminal job")
    if job.state != result.status:
        raise ValueError("job state does not match provider result status")

    inputs = tuple(request.input_artifacts)
    outputs = tuple(result.output_artifacts)
    all_artifacts = inputs + outputs
    supplied = tuple(verifications)
    if any(not isinstance(item, ArtifactVerification) for item in supplied):
        raise TypeError("verifications must contain ArtifactVerification values")
    supplied_by_id = {item.artifact_id: item for item in supplied}
    if len(supplied_by_id) != len(supplied):
        raise ValueError("verification records must have unique artifact IDs")
    artifacts_by_id = {item.artifact_id: item for item in all_artifacts}
    if any(item.artifact_id not in artifacts_by_id for item in supplied):
        raise ValueError("verification references an artifact outside the request/result")
    complete_verifications = []
    for artifact in all_artifacts:
        verification = supplied_by_id.get(artifact.artifact_id)
        if verification is None:
            verification = mark_artifact_unavailable(artifact)
        if (
            verification.expected_sha256 != artifact.sha256
            or verification.expected_size_bytes != artifact.size_bytes
        ):
            raise ValueError("verification record does not match its artifact reference")
        complete_verifications.append(verification)

    return ProvenanceRecord(
        provenance_id=provenance_id,
        project_id=manifest.project_id,
        project_digest=manifest.digest(),
        design_ref=manifest.design_ref,
        request_id=request.request_id,
        request_digest=request_digest,
        result_digest=result.digest(),
        job_id=job.job_id,
        adapter_id=result.adapter_id,
        adapter_version=result.adapter_version,
        tool_name=result.tool_name,
        tool_version=result.tool_version,
        status=result.status,
        submitted_at=job.created_at,
        completed_at=job.updated_at,
        input_artifacts=inputs,
        output_artifacts=outputs,
        verifications=tuple(complete_verifications),
        metadata={} if metadata is None else metadata,
    )


@runtime_checkable
class ProvenanceStore(Protocol):
    """Host-provided durable provenance persistence boundary."""

    def create(self, record: ProvenanceRecord):
        ...

    def get(self, provenance_id: str) -> ProvenanceRecord:
        ...


class MemoryProvenanceStore:
    """Ephemeral provenance store for tests and demos; not durable history."""

    def __init__(self):
        self._records = {}

    def create(self, record):
        if not isinstance(record, ProvenanceRecord):
            raise TypeError("record must be a ProvenanceRecord")
        if record.provenance_id in self._records:
            raise ValueError("provenance_id is already stored")
        self._records[record.provenance_id] = record
        return record

    def get(self, provenance_id):
        if not isinstance(provenance_id, str) or not provenance_id.strip():
            raise ValueError("provenance_id must be a non-empty string")
        return self._records[provenance_id.strip()]


__all__ = [
    "VERIFICATION_STATUSES",
    "ArtifactVerification",
    "verify_artifact_bytes",
    "mark_artifact_unavailable",
    "ProvenanceRecord",
    "build_provenance_record",
    "ProvenanceStore",
    "MemoryProvenanceStore",
]
