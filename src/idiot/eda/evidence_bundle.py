"""Integrity-checked, deterministic verification evidence bundle contracts.

UEIF describes immutable bundle metadata and verifies caller-supplied bytes.
Hosts own byte storage, archive transport, retention, authorization and persistence.
No filesystem paths, URIs or provider tools are opened or executed here.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Tuple

from .contracts import ArtifactRef, _canonical_digest, _digest, _text
from .provenance import ArtifactVerification, verify_artifact_bytes
from .results import VerificationResultSet
from .revisions import RevisionNodeRef


EVIDENCE_BUNDLE_SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class EvidenceToolVersion:
    """Exact provider, adapter and tool versions reported by the trusted host."""

    provider_id: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str

    def __post_init__(self):
        for name in (
            "provider_id", "adapter_id", "adapter_version",
            "tool_name", "tool_version",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))

    def as_dict(self):
        return {
            "provider_id": self.provider_id,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
        }


@dataclass(frozen=True)
class EvidenceBundleManifest:
    """Immutable manifest binding a verification result to exact revision and evidence."""

    bundle_id: str
    result_set: VerificationResultSet
    plan_digest: str
    workflow_digest: str
    artifacts: Tuple[ArtifactRef, ...]
    verifications: Tuple[ArtifactVerification, ...]
    tool_versions: Tuple[EvidenceToolVersion, ...]
    provenance_digests: Tuple[str, ...] = ()
    created_at: str = ""
    schema_version: str = EVIDENCE_BUNDLE_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "bundle_id", _text(self.bundle_id, "bundle_id"))
        if self.schema_version != EVIDENCE_BUNDLE_SCHEMA_VERSION:
            raise ValueError("unsupported evidence bundle schema version")
        if not isinstance(self.result_set, VerificationResultSet):
            raise TypeError("result_set must be a VerificationResultSet")
        _digest(self.plan_digest, "plan_digest")
        _digest(self.workflow_digest, "workflow_digest")
        if not isinstance(self.created_at, str) or not self.created_at.strip():
            raise ValueError("created_at must be a non-empty timestamp")
        created_at = self.created_at.strip()\n        try:\n            parsed = datetime.fromisoformat(created_at.replace("Z", "+00:00"))\n        except ValueError as exc:\n            raise ValueError("created_at must be an ISO-8601 timestamp") from exc\n        if parsed.tzinfo is None or parsed.utcoffset() is None:\n            raise ValueError("created_at must include a timezone")\n        object.__setattr__(self, "created_at", created_at)

        artifacts = tuple(self.artifacts)
        if not artifacts or any(not isinstance(item, ArtifactRef) for item in artifacts):
            raise ValueError("artifacts must contain at least one ArtifactRef")
        artifact_ids = [item.artifact_id for item in artifacts]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("artifact IDs must be unique within an evidence bundle")

        verifications = tuple(self.verifications)
        if any(not isinstance(item, ArtifactVerification) for item in verifications):
            raise TypeError("verifications must contain ArtifactVerification values")
        verification_ids = [item.artifact_id for item in verifications]
        if len(verification_ids) != len(set(verification_ids)):
            raise ValueError("artifact verification IDs must be unique")
        if set(verification_ids) != set(artifact_ids):
            raise ValueError("every bundle artifact requires exactly one verification")
        by_id = {item.artifact_id: item for item in artifacts}
        for verification in verifications:
            artifact = by_id[verification.artifact_id]
            if (
                verification.expected_sha256 != artifact.sha256
                or verification.expected_size_bytes != artifact.size_bytes
            ):
                raise ValueError("verification does not match its artifact reference")
            if verification.status != "verified":
                raise ValueError("evidence bundles require verified artifact bytes")

        tools = tuple(self.tool_versions)
        if not tools or any(not isinstance(item, EvidenceToolVersion) for item in tools):
            raise ValueError("tool_versions must contain at least one EvidenceToolVersion")
        identities = [
            (item.provider_id, item.adapter_id, item.tool_name)
            for item in tools
        ]
        if len(identities) != len(set(identities)):
            raise ValueError("tool version identities must be unique")

        provenance = tuple(_digest(item, "provenance_digest") for item in self.provenance_digests)
        if len(provenance) != len(set(provenance)):
            raise ValueError("provenance digests must be unique")
        object.__setattr__(self, "artifacts", tuple(sorted(artifacts, key=lambda item: item.artifact_id)))
        object.__setattr__(self, "verifications", tuple(sorted(verifications, key=lambda item: item.artifact_id)))
        object.__setattr__(self, "tool_versions", tuple(sorted(tools, key=lambda item: (
            item.provider_id, item.adapter_id, item.tool_name
        ))))
        object.__setattr__(self, "provenance_digests", tuple(sorted(provenance)))

    @property
    def target_revision(self):
        return self.result_set.execution.target_revision

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "bundle_id": self.bundle_id,
            "created_at": self.created_at,
            "project_id": self.target_revision.project_id,
            "target_revision": self.target_revision.as_dict(),
            "target_revision_digest": self.target_revision.digest(),
            "plan_digest": self.plan_digest,
            "workflow_digest": self.workflow_digest,
            "execution_id": self.result_set.execution.execution_id,
            "execution_digest": self.result_set.execution.digest(),
            "result_set_id": self.result_set.result_set_id,
            "result_set_digest": self.result_set.digest(),
            "artifacts": [item.as_dict() for item in self.artifacts],
            "verifications": [item.as_dict() for item in self.verifications],
            "tool_versions": [item.as_dict() for item in self.tool_versions],
            "provenance_digests": list(self.provenance_digests),
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


def verify_evidence_artifact(artifact, content):
    """Verify bytes supplied by a trusted host against an immutable artifact reference."""
    if not isinstance(artifact, ArtifactRef):
        raise TypeError("artifact must be an ArtifactRef")
    return verify_artifact_bytes(artifact, content)


def build_evidence_bundle(
    bundle_id, result_set, plan_digest, workflow_digest,
    artifacts, verifications, tool_versions, created_at,
    provenance_digests=(),
):
    """Create a strict manifest only when every referenced artifact is verified."""
    return EvidenceBundleManifest(
        bundle_id=bundle_id,
        result_set=result_set,
        plan_digest=plan_digest,
        workflow_digest=workflow_digest,
        artifacts=tuple(artifacts),
        verifications=tuple(verifications),
        tool_versions=tuple(tool_versions),
        provenance_digests=tuple(provenance_digests),
        created_at=created_at,
    )


__all__ = [
    "EVIDENCE_BUNDLE_SCHEMA_VERSION",
    "EvidenceToolVersion",
    "EvidenceBundleManifest",
    "verify_evidence_artifact",
    "build_evidence_bundle",
]
