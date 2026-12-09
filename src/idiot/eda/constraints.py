"""Revision-bound, domain-neutral engineering constraints and assumptions.

UEIF preserves the record, scope and provenance. Domain applications remain
responsible for interpreting units, validating engineering semantics and deciding
whether a constraint or assumption is technically acceptable.
"""
from dataclasses import dataclass, field
from typing import Tuple

from .contracts import DesignRef, _canonical_digest, _json_mapping, _text


CONSTRAINTS_SCHEMA_VERSION = "1.0"
_CONSTRAINT_STATUSES = frozenset(("proposed", "active", "waived", "retired"))
_ASSUMPTION_STATUSES = frozenset(("proposed", "accepted", "rejected", "retired"))
_SHA256 = frozenset("0123456789abcdef")


def _optional_text(value, label):
    if value == "":
        return ""
    return _text(value, label)


def _optional_digest(value, label):
    if value == "":
        return ""
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in _SHA256 for character in value)
    ):
        raise ValueError("{} must be empty or a lowercase SHA-256 digest".format(label))
    return value


def _tags(values):
    if isinstance(values, str):
        raise TypeError("tags must be a sequence of strings")
    try:
        result = tuple(_text(item, "tag") for item in values)
    except TypeError as exc:
        raise TypeError("tags must be a sequence of strings") from exc
    if len(result) != len(set(result)):
        raise ValueError("tags must be unique")
    return result


@dataclass(frozen=True)
class _EngineeringRecord:
    record_id: str
    project_id: str
    design_ref: DesignRef
    title: str
    statement: str
    source_ref: str
    owner_ref: str
    recorded_at: str
    status: str
    details: dict = field(default_factory=dict)
    tags: Tuple[str, ...] = ()
    requirement_ref_id: str = ""
    requirement_domain: str = ""
    requirement_digest: str = ""
    schema_version: str = CONSTRAINTS_SCHEMA_VERSION

    def __post_init__(self):
        for name in (
            "record_id", "project_id", "title", "statement",
            "source_ref", "owner_ref", "recorded_at",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not isinstance(self.design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        if self.schema_version != CONSTRAINTS_SCHEMA_VERSION:
            raise ValueError("unsupported constraints register schema version")
        object.__setattr__(self, "details", _json_mapping(self.details, "details"))
        object.__setattr__(self, "tags", _tags(self.tags))
        object.__setattr__(
            self, "requirement_ref_id",
            _optional_text(self.requirement_ref_id, "requirement_ref_id"),
        )
        object.__setattr__(
            self, "requirement_domain",
            _optional_text(self.requirement_domain, "requirement_domain"),
        )
        object.__setattr__(
            self, "requirement_digest",
            _optional_digest(self.requirement_digest, "requirement_digest"),
        )
        linked = (self.requirement_ref_id, self.requirement_domain, self.requirement_digest)
        if any(linked) and not all(linked):
            raise ValueError("requirement_ref_id, requirement_domain and requirement_digest must be supplied together")
        if self.requirement_domain and self.requirement_domain != self.domain:
            raise ValueError("requirement and design must belong to the same domain")

    @property
    def domain(self):
        return self.design_ref.domain

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "record_id": self.record_id,
            "record_type": self.record_type,
            "project_id": self.project_id,
            "domain": self.domain,
            "design_ref": self.design_ref.as_dict(),
            "title": self.title,
            "statement": self.statement,
            "source_ref": self.source_ref,
            "owner_ref": self.owner_ref,
            "recorded_at": self.recorded_at,
            "status": self.status,
            "details": self.details,
            "tags": list(self.tags),
            "requirement_ref_id": self.requirement_ref_id,
            "requirement_domain": self.requirement_domain,
            "requirement_digest": self.requirement_digest,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class ConstraintRecord(_EngineeringRecord):
    """A domain-owned engineering constraint bound to an exact design revision."""

    constraint_kind: str = "general"
    unit: str = ""
    record_type: str = field(default="constraint", init=False)

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "constraint_kind", _text(self.constraint_kind, "constraint_kind"))
        object.__setattr__(self, "unit", _optional_text(self.unit, "unit"))
        if self.status not in _CONSTRAINT_STATUSES:
            raise ValueError("constraint status must be proposed, active, waived or retired")

    def as_dict(self):
        value = super().as_dict()
        value.update({"constraint_kind": self.constraint_kind, "unit": self.unit})
        return value


@dataclass(frozen=True)
class AssumptionRecord(_EngineeringRecord):
    """An explicit, reviewable assumption bound to an exact design revision."""

    assumption_kind: str = "general"
    rationale: str = ""
    confidence: float = None
    record_type: str = field(default="assumption", init=False)

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "assumption_kind", _text(self.assumption_kind, "assumption_kind"))
        object.__setattr__(self, "rationale", _text(self.rationale, "rationale"))
        if self.status not in _ASSUMPTION_STATUSES:
            raise ValueError("assumption status must be proposed, accepted, rejected or retired")
        if self.confidence is not None:
            if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
                raise TypeError("confidence must be a number between 0 and 1 or None")
            if not 0.0 <= self.confidence <= 1.0:
                raise ValueError("confidence must be between 0 and 1")

    def as_dict(self):
        value = super().as_dict()
        value.update({
            "assumption_kind": self.assumption_kind,
            "rationale": self.rationale,
            "confidence": self.confidence,
        })
        return value


class ConstraintsAssumptionsRegistry:
    """Append-only in-memory reference registry; durable storage belongs to hosts."""

    def __init__(self):
        self._records = {}

    def register(self, record):
        if not isinstance(record, (ConstraintRecord, AssumptionRecord)):
            raise TypeError("record must be a ConstraintRecord or AssumptionRecord")
        if record.record_id in self._records:
            raise ValueError("record_id is already registered")
        self._records[record.record_id] = record
        return record

    def get(self, record_id):
        record_id = _text(record_id, "record_id")
        return self._records[record_id]

    def list_for_design(self, design_ref):
        if not isinstance(design_ref, DesignRef):
            raise TypeError("design_ref must be a DesignRef")
        return tuple(
            record for record in self._records.values()
            if record.design_ref == design_ref
        )

    def list_for_project(self, project_id, domain=None):
        project_id = _text(project_id, "project_id")
        if domain is not None:
            domain = _text(domain, "domain")
        return tuple(
            record for record in self._records.values()
            if record.project_id == project_id
            and (domain is None or record.domain == domain)
        )


__all__ = [
    "CONSTRAINTS_SCHEMA_VERSION",
    "ConstraintRecord",
    "AssumptionRecord",
    "ConstraintsAssumptionsRegistry",
]
