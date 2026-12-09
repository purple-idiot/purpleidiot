"""Neutral, immutable links from domain-owned requirements to design objects."""

import hashlib
import re
from dataclasses import dataclass

from .requirements import RequirementRef


TRACEABILITY_SCHEMA_VERSION = "1.0"
_RELATIONSHIPS = frozenset({
    "implements", "decomposes_into", "allocated_to", "constrains", "derived_from",
})
_COVERAGE_STATES = frozenset({
    "covered", "partial", "uncovered", "unknown", "not_applicable",
})
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _required(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _optional_digest(value, label):
    if value == "":
        return value
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be empty or a lowercase SHA-256 digest".format(label))
    return value


@dataclass(frozen=True)
class DesignObjectRef:
    """Opaque identity for one domain-owned object at one immutable revision."""

    domain: str
    object_id: str
    revision: str
    object_kind: str
    content_digest: str = ""

    def __post_init__(self):
        for name in ("domain", "object_id", "revision", "object_kind"):
            object.__setattr__(self, name, _required(getattr(self, name), name))
        _optional_digest(self.content_digest, "content_digest")

    def as_dict(self):
        return {
            "domain": self.domain,
            "object_id": self.object_id,
            "revision": self.revision,
            "object_kind": self.object_kind,
            "content_digest": self.content_digest,
        }


@dataclass(frozen=True)
class RequirementTraceLink:
    """Immutable relationship and coverage assertion for one exact requirement."""

    trace_link_id: str
    requirement_ref_id: str
    requirement_domain: str
    requirement_digest: str
    design_object_ref: DesignObjectRef
    relationship: str
    coverage_state: str
    rationale: str
    recorded_at: str
    schema_version: str = TRACEABILITY_SCHEMA_VERSION

    def __post_init__(self):
        for name in (
            "trace_link_id", "requirement_ref_id", "requirement_domain", "recorded_at",
        ):
            object.__setattr__(self, name, _required(getattr(self, name), name))
        if self.schema_version != TRACEABILITY_SCHEMA_VERSION:
            raise ValueError("unsupported traceability schema version")
        if not isinstance(self.design_object_ref, DesignObjectRef):
            raise TypeError("design_object_ref must be a DesignObjectRef")
        if not isinstance(self.requirement_digest, str) or not _SHA256.fullmatch(self.requirement_digest):
            raise ValueError("requirement_digest must be a lowercase SHA-256 digest")
        if self.requirement_domain != self.design_object_ref.domain:
            raise ValueError("requirement and design object must belong to the same domain")
        if not isinstance(self.relationship, str) or self.relationship not in _RELATIONSHIPS:
            raise ValueError("unsupported requirement/design relationship")
        if not isinstance(self.coverage_state, str) or self.coverage_state not in _COVERAGE_STATES:
            raise ValueError("unsupported coverage state")
        rationale = self.rationale.strip() if isinstance(self.rationale, str) else None
        if rationale is None:
            raise TypeError("rationale must be a string")
        if self.coverage_state != "covered" and not rationale:
            raise ValueError("non-covered states require an explicit rationale")
        object.__setattr__(self, "rationale", rationale)

    @property
    def domain(self):
        return self.design_object_ref.domain

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "trace_link_id": self.trace_link_id,
            "requirement_ref_id": self.requirement_ref_id,
            "requirement_domain": self.requirement_domain,
            "requirement_digest": self.requirement_digest,
            "domain": self.domain,
            "design_object_ref": self.design_object_ref.as_dict(),
            "relationship": self.relationship,
            "coverage_state": self.coverage_state,
            "rationale": self.rationale,
            "recorded_at": self.recorded_at,
        }

    def digest(self):
        import json
        rendered = json.dumps(
            self.as_dict(), sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        )
        return hashlib.sha256(rendered.encode("utf-8")).hexdigest()

    @classmethod
    def from_requirement(
        cls, requirement_ref, design_object_ref, relationship, coverage_state,
        recorded_at, trace_link_id, rationale="",
    ):
        if not isinstance(requirement_ref, RequirementRef):
            raise TypeError("requirement_ref must be a UEIF RequirementRef")
        if not isinstance(design_object_ref, DesignObjectRef):
            raise TypeError("design_object_ref must be a DesignObjectRef")
        if requirement_ref.domain != design_object_ref.domain:
            raise ValueError("requirement and design object must belong to the same domain")
        return cls(
            trace_link_id=trace_link_id,
            requirement_ref_id=requirement_ref.requirement_ref_id,
            requirement_domain=requirement_ref.domain,
            requirement_digest=requirement_ref.digest(),
            design_object_ref=design_object_ref,
            relationship=relationship,
            coverage_state=coverage_state,
            rationale=rationale,
            recorded_at=recorded_at,
        )


__all__ = [
    "TRACEABILITY_SCHEMA_VERSION",
    "DesignObjectRef",
    "RequirementTraceLink",
]
