"""Integrity-checked workspace backup and evidence-retention contracts.

UEIF verifies supplied backup bytes and evaluates retention eligibility. The
trusted host owns storage, scheduling, restore writes, legal holds and deletion.
"""
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Tuple

from .contracts import _canonical_digest, _digest, _text


BACKUP_RETENTION_SCHEMA_VERSION = "1.0"
_BACKUP_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ARTIFACT_ROLES = frozenset(("workspace", "input", "output", "report", "log", "evidence", "manifest"))


def _timestamp(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty ISO-8601 timestamp".format(label))
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be ISO-8601".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True)
class BackupArtifact:
    """Opaque host-storage reference plus byte identity; never a filesystem path."""

    artifact_id: str
    storage_ref: str
    role: str
    media_type: str
    sha256: str
    size_bytes: int

    def __post_init__(self):
        for name in ("artifact_id", "storage_ref", "media_type"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.role not in _ARTIFACT_ROLES:
            raise ValueError("unsupported backup artifact role")
        _digest(self.sha256, "sha256")
        if isinstance(self.size_bytes, bool) or not isinstance(self.size_bytes, int) or self.size_bytes < 0:
            raise ValueError("size_bytes must be a non-negative integer")

    def as_dict(self):
        return {
            "artifact_id": self.artifact_id, "storage_ref": self.storage_ref,
            "role": self.role, "media_type": self.media_type,
            "sha256": self.sha256, "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True)
class WorkspaceBackupManifest:
    """Immutable inventory bound to one workspace snapshot and creation time."""

    backup_id: str
    workspace_id: str
    created_at: str
    artifacts: Tuple[BackupArtifact, ...]
    schema_version: str = BACKUP_RETENTION_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != BACKUP_RETENTION_SCHEMA_VERSION:
            raise ValueError("unsupported backup schema_version")
        if not isinstance(self.backup_id, str) or not _BACKUP_ID.fullmatch(self.backup_id):
            raise ValueError("backup_id must be 1–128 safe ASCII characters")
        object.__setattr__(self, "workspace_id", _text(self.workspace_id, "workspace_id"))
        _timestamp(self.created_at, "created_at")
        artifacts = tuple(self.artifacts)
        if not artifacts or any(not isinstance(item, BackupArtifact) for item in artifacts):
            raise ValueError("artifacts must be a non-empty sequence of BackupArtifact values")
        ids = [item.artifact_id for item in artifacts]
        if len(ids) != len(set(ids)):
            raise ValueError("artifact IDs must be unique within a backup")
        object.__setattr__(self, "artifacts", artifacts)

    def as_dict(self):
        return {
            "schema_version": self.schema_version, "backup_id": self.backup_id,
            "workspace_id": self.workspace_id, "created_at": self.created_at,
            "artifacts": [item.as_dict() for item in self.artifacts],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class ArtifactRestoreCheck:
    """Verification outcome for one expected artifact; does not write restored bytes."""

    artifact_id: str
    status: str
    expected_sha256: str
    actual_sha256: str = ""
    expected_size_bytes: int = 0
    actual_size_bytes: int = 0
    reason_code: str = ""

    def __post_init__(self):
        object.__setattr__(self, "artifact_id", _text(self.artifact_id, "artifact_id"))
        if self.status not in ("verified", "missing", "digest_mismatch", "size_mismatch"):
            raise ValueError("unsupported restore check status")
        _digest(self.expected_sha256, "expected_sha256")
        _digest(self.actual_sha256, "actual_sha256", optional=True)
        if self.reason_code and not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", self.reason_code):
            raise ValueError("reason_code must be a stable identifier")


@dataclass(frozen=True)
class BackupRestoreReport:
    """Deterministic verification report for a supplied backup payload mapping."""

    backup_id: str
    manifest_digest: str
    checks: Tuple[ArtifactRestoreCheck, ...]
    unexpected_artifact_ids: Tuple[str, ...]

    def __post_init__(self):
        object.__setattr__(self, "backup_id", _text(self.backup_id, "backup_id"))
        _digest(self.manifest_digest, "manifest_digest")
        checks = tuple(self.checks)
        if any(not isinstance(item, ArtifactRestoreCheck) for item in checks):
            raise TypeError("checks must contain ArtifactRestoreCheck values")
        object.__setattr__(self, "checks", checks)
        unexpected = tuple(sorted(_text(item, "unexpected_artifact_id") for item in self.unexpected_artifact_ids))
        if len(unexpected) != len(set(unexpected)):
            raise ValueError("unexpected artifact IDs must be unique")
        object.__setattr__(self, "unexpected_artifact_ids", unexpected)

    @property
    def verified(self):
        return not self.unexpected_artifact_ids and all(item.status == "verified" for item in self.checks)

    @property
    def verified_count(self):
        return sum(item.status == "verified" for item in self.checks)


def verify_workspace_backup(manifest, artifact_bytes):
    """Check exact expected IDs, byte lengths and SHA-256 digests without extraction.

    artifact_bytes is a host-resolved mapping from artifact_id to bytes. No path,
    archive parser, filesystem operation or restore write is accepted here.
    """
    if not isinstance(manifest, WorkspaceBackupManifest):
        raise TypeError("manifest must be a WorkspaceBackupManifest")
    if not isinstance(artifact_bytes, dict):
        raise TypeError("artifact_bytes must be a mapping of artifact IDs to bytes")
    expected = {item.artifact_id: item for item in manifest.artifacts}
    supplied = set(artifact_bytes)
    checks = []
    for artifact in manifest.artifacts:
        if artifact.artifact_id not in artifact_bytes:
            checks.append(ArtifactRestoreCheck(
                artifact.artifact_id, "missing", artifact.sha256,
                expected_size_bytes=artifact.size_bytes, reason_code="artifact_missing",
            ))
            continue
        payload = artifact_bytes[artifact.artifact_id]
        if not isinstance(payload, bytes):
            raise TypeError("artifact payloads must be bytes")
        actual_digest = hashlib.sha256(payload).hexdigest()
        actual_size = len(payload)
        if actual_size != artifact.size_bytes:
            status, reason = "size_mismatch", "artifact_size_mismatch"
        elif actual_digest != artifact.sha256:
            status, reason = "digest_mismatch", "artifact_digest_mismatch"
        else:
            status, reason = "verified", ""
        checks.append(ArtifactRestoreCheck(
            artifact.artifact_id, status, artifact.sha256, actual_digest,
            artifact.size_bytes, actual_size, reason,
        ))
    return BackupRestoreReport(
        manifest.backup_id, manifest.digest(), tuple(checks),
        tuple(sorted(supplied - set(expected))),
    )


@dataclass(frozen=True)
class EvidenceRetentionPolicy:
    """Host-configured retention rules; evaluation never deletes or mutates evidence."""

    retention_days: int
    keep_last_count: int = 1
    protected_roles: Tuple[str, ...] = ("evidence", "manifest")
    schema_version: str = BACKUP_RETENTION_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != BACKUP_RETENTION_SCHEMA_VERSION:
            raise ValueError("unsupported retention schema_version")
        if isinstance(self.retention_days, bool) or not isinstance(self.retention_days, int) or not 1 <= self.retention_days <= 36500:
            raise ValueError("retention_days must be an integer from 1 to 36500")
        if isinstance(self.keep_last_count, bool) or not isinstance(self.keep_last_count, int) or not 1 <= self.keep_last_count <= 10000:
            raise ValueError("keep_last_count must be an integer from 1 to 10000")
        roles = tuple(_text(item, "protected_role") for item in self.protected_roles)
        if any(item not in _ARTIFACT_ROLES for item in roles) or len(roles) != len(set(roles)):
            raise ValueError("protected_roles must be unique supported roles")
        object.__setattr__(self, "protected_roles", roles)

    def digest(self):
        return _canonical_digest({
            "schema_version": self.schema_version,
            "retention_days": self.retention_days,
            "keep_last_count": self.keep_last_count,
            "protected_roles": list(self.protected_roles),
        })


@dataclass(frozen=True)
class RetentionDecision:
    """Host-facing eligibility recommendation, not a deletion instruction."""

    backup_id: str
    artifact_id: str
    action: str
    reason_code: str
    policy_digest: str

    def __post_init__(self):
        for name in ("backup_id", "artifact_id", "reason_code"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.action not in ("retain", "eligible_for_deletion"):
            raise ValueError("unsupported retention action")
        _digest(self.policy_digest, "policy_digest")


def evaluate_evidence_retention(manifests, policy, now, legal_hold_backup_ids=()):
    """Evaluate artifact retention using supplied manifests and explicit host time.

    Most-recent backups are retained per workspace. Protected roles and legal
    holds always win. The result only marks old artifacts eligible for host
    review; it never authorizes automatic deletion.
    """
    if not isinstance(policy, EvidenceRetentionPolicy):
        raise TypeError("policy must be an EvidenceRetentionPolicy")
    manifests = tuple(manifests)
    if any(not isinstance(item, WorkspaceBackupManifest) for item in manifests):
        raise TypeError("manifests must contain WorkspaceBackupManifest values")
    ids = [item.backup_id for item in manifests]
    if len(ids) != len(set(ids)):
        raise ValueError("backup IDs must be unique in one retention evaluation")
    current = _timestamp(now, "now")
    holds = frozenset(_text(item, "legal_hold_backup_id") for item in legal_hold_backup_ids)
    unknown_holds = holds - set(ids)
    if unknown_holds:
        raise ValueError("legal holds reference unknown backup IDs")
    newest_by_workspace = {}
    for manifest in manifests:
        newest_by_workspace.setdefault(manifest.workspace_id, [])
        newest_by_workspace[manifest.workspace_id].append(manifest)
    protected_recent = set()
    for workspace_id, items in newest_by_workspace.items():
        ordered = sorted(items, key=lambda item: (_timestamp(item.created_at, "created_at"), item.backup_id), reverse=True)
        protected_recent.update(item.backup_id for item in ordered[:policy.keep_last_count])
    decisions = []
    for manifest in manifests:
        created = _timestamp(manifest.created_at, "created_at")
        age = current - created
        if age.total_seconds() < 0:
            raise ValueError("backup created_at cannot be in the future")
        for artifact in manifest.artifacts:
            if manifest.backup_id in holds:
                action, reason = "retain", "legal_hold"
            elif manifest.backup_id in protected_recent:
                action, reason = "retain", "keep_last_count"
            elif artifact.role in policy.protected_roles:
                action, reason = "retain", "protected_role"
            elif age < timedelta(days=policy.retention_days):
                action, reason = "retain", "within_retention_period"
            else:
                action, reason = "eligible_for_deletion", "retention_period_elapsed"
            decisions.append(RetentionDecision(
                manifest.backup_id, artifact.artifact_id, action, reason, policy.digest()
            ))
    return tuple(decisions)


__all__ = [
    "BACKUP_RETENTION_SCHEMA_VERSION", "BackupArtifact",
    "WorkspaceBackupManifest", "ArtifactRestoreCheck", "BackupRestoreReport",
    "verify_workspace_backup", "EvidenceRetentionPolicy", "RetentionDecision",
    "evaluate_evidence_retention",
]
