"""Neutral, immutable intake references for domain-owned requirements.

UEIF records identity and provenance only. Requirement semantics and native payloads
remain owned and validated by the originating domain.
"""
import hashlib
import json
from dataclasses import dataclass

from .contracts import DesignRef, PayloadRef


REQUIREMENT_INTAKE_SCHEMA_VERSION = "1.0"
_SHA256 = set("0123456789abcdef")


def _required(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _digest(value):
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in _SHA256 for character in value)
    ):
        raise ValueError("payload_digest must be a lowercase SHA-256 digest")
    return value


@dataclass(frozen=True)
class RequirementRef:
    """Immutable UEIF pointer to one domain-owned requirement payload."""

    requirement_ref_id: str
    domain_requirement_id: str
    design_ref: DesignRef
    source_ref: str
    owner_ref: str
    payload_ref: PayloadRef
    payload_digest: str
    recorded_at: str
    schema_version: str = REQUIREMENT_INTAKE_SCHEMA_VERSION

    def __post_init__(self):
        for name in (
            "requirement_ref_id", "domain_requirement_id",
            "source_ref", "owner_ref", "recorded_at",
        ):
            object.__setattr__(self, name, _required(getattr(self, name), name))
        if self.schema_version != REQUIREMENT_INTAKE_SCHEMA_VERSION:
            raise ValueError("unsupported requirement intake schema version")
        if not isinstance(self.design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        if not isinstance(self.payload_ref, PayloadRef):
            raise TypeError("payload_ref must be a PayloadRef")
        _digest(self.payload_digest)
        if self.design_ref.domain != self.domain:
            raise ValueError("requirement domain must match design_ref.domain")

    @property
    def domain(self):
        return self.design_ref.domain

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "requirement_ref_id": self.requirement_ref_id,
            "domain_requirement_id": self.domain_requirement_id,
            "domain": self.domain,
            "design_ref": self.design_ref.as_dict(),
            "source_ref": self.source_ref,
            "owner_ref": self.owner_ref,
            "payload_ref": self.payload_ref.as_dict(),
            "payload_digest": self.payload_digest,
            "recorded_at": self.recorded_at,
        }

    def digest(self):
        rendered = json.dumps(
            self.as_dict(), sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        )
        return hashlib.sha256(rendered.encode("utf-8")).hexdigest()

    @classmethod
    def from_payload(
        cls, requirement_ref_id, domain_requirement_id, design_ref,
        source_ref, owner_ref, payload_ref, payload_bytes, recorded_at,
    ):
        if not isinstance(payload_bytes, bytes) or not payload_bytes:
            raise TypeError("payload_bytes must be non-empty bytes")
        return cls(
            requirement_ref_id=requirement_ref_id,
            domain_requirement_id=domain_requirement_id,
            design_ref=design_ref,
            source_ref=source_ref,
            owner_ref=owner_ref,
            payload_ref=payload_ref,
            payload_digest=hashlib.sha256(payload_bytes).hexdigest(),
            recorded_at=recorded_at,
        )


__all__ = ["REQUIREMENT_INTAKE_SCHEMA_VERSION", "RequirementRef"]
