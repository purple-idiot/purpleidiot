"""Neutral requirement-to-verification mapping and execution evidence contracts.

UEIF records declared checks, exact requirement/revision mappings, justified
exceptions and host-reported execution states. It never runs a check or infers
engineering correctness from a declared status.
"""
import re
from dataclasses import dataclass

from .contracts import _canonical_digest, _text
from .requirements import RequirementRef
from .revisions import RevisionNodeRef


VERIFICATION_MAPPING_SCHEMA_VERSION = "1.0"
_CHECK_METHODS = frozenset((
    "analysis", "inspection", "test", "simulation", "review",
    "measurement", "other",
))
_MAPPING_EXCEPTIONS = frozenset(("waived", "not_applicable"))
_EXECUTION_STATES = frozenset((
    "planned", "configured", "executed", "passed", "failed", "blocked",
))
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _optional_digest(value, label):
    if value == "":
        return ""
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be empty or a lowercase SHA-256 digest".format(label))
    return value


def _aware_timestamp(value, label):
    value = _text(value, label)
    from datetime import datetime
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return parsed


@dataclass(frozen=True)
class VerificationCheckRef:
    """Immutable, domain-owned identity for one declared verification check."""

    check_id: str
    domain: str
    method: str
    title: str
    source_ref: str
    description: str = ""
    tool_ref: str = ""
    tool_version: str = ""
    configuration_digest: str = ""
    schema_version: str = VERIFICATION_MAPPING_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("check_id", "domain", "title", "source_ref"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        for name in ("description", "tool_ref", "tool_version"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))
            object.__setattr__(self, name, value.strip())
        if self.schema_version != VERIFICATION_MAPPING_SCHEMA_VERSION:
            raise ValueError("unsupported verification mapping schema version")
        if self.method not in _CHECK_METHODS:
            raise ValueError("unsupported verification method")
        object.__setattr__(
            self, "configuration_digest",
            _optional_digest(self.configuration_digest, "configuration_digest"),
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "check_id": self.check_id,
            "domain": self.domain,
            "method": self.method,
            "title": self.title,
            "source_ref": self.source_ref,
            "description": self.description,
            "tool_ref": self.tool_ref,
            "tool_version": self.tool_version,
            "configuration_digest": self.configuration_digest,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class RequirementVerificationLink:
    """Maps one exact requirement digest/revision to a check or justified exception."""

    mapping_id: str
    requirement_ref_id: str
    requirement_domain: str
    requirement_digest: str
    target_revision: RevisionNodeRef
    check_ref: VerificationCheckRef = None
    exception_state: str = ""
    rationale: str = ""
    review_decision_id: str = ""
    recorded_at: str = ""
    schema_version: str = VERIFICATION_MAPPING_SCHEMA_VERSION

    def __post_init__(self):
        for name in (
            "mapping_id", "requirement_ref_id", "requirement_domain",
            "recorded_at",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != VERIFICATION_MAPPING_SCHEMA_VERSION:
            raise ValueError("unsupported verification mapping schema version")
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        object.__setattr__(
            self, "requirement_digest",
            _optional_digest(self.requirement_digest, "requirement_digest"),
        )
        if not self.requirement_digest:
            raise ValueError("requirement_digest is required")
        if self.requirement_domain != self.target_revision.domain:
            raise ValueError("requirement and target revision must belong to the same domain")
        if self.check_ref is not None:
            if not isinstance(self.check_ref, VerificationCheckRef):
                raise TypeError("check_ref must be a VerificationCheckRef or None")
            if self.check_ref.domain != self.requirement_domain:
                raise ValueError("requirement and verification check must belong to the same domain")
            if self.exception_state:
                raise ValueError("a mapped check cannot also declare an exception")
        else:
            if self.exception_state not in _MAPPING_EXCEPTIONS:
                raise ValueError("a missing check requires waived or not_applicable exception_state")
            if not isinstance(self.rationale, str) or not self.rationale.strip():
                raise ValueError("verification exceptions require a rationale")
            object.__setattr__(self, "rationale", self.rationale.strip())
        if not isinstance(self.review_decision_id, str):
            raise TypeError("review_decision_id must be a string")
        object.__setattr__(self, "review_decision_id", self.review_decision_id.strip())

    @classmethod
    def from_requirement(
        cls, requirement_ref, target_revision, mapping_id, recorded_at,
        check_ref=None, exception_state="", rationale="", review_decision_id="",
    ):
        if not isinstance(requirement_ref, RequirementRef):
            raise TypeError("requirement_ref must be a UEIF RequirementRef")
        if not isinstance(target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        if requirement_ref.domain != target_revision.domain:
            raise ValueError("requirement and target revision must belong to the same domain")
        return cls(
            mapping_id=mapping_id,
            requirement_ref_id=requirement_ref.requirement_ref_id,
            requirement_domain=requirement_ref.domain,
            requirement_digest=requirement_ref.digest(),
            target_revision=target_revision,
            check_ref=check_ref,
            exception_state=exception_state,
            rationale=rationale,
            review_decision_id=review_decision_id,
            recorded_at=recorded_at,
        )

    @property
    def mapping_state(self):
        return "mapped" if self.check_ref is not None else self.exception_state

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "mapping_id": self.mapping_id,
            "requirement_ref_id": self.requirement_ref_id,
            "requirement_domain": self.requirement_domain,
            "requirement_digest": self.requirement_digest,
            "target_revision": self.target_revision.as_dict(),
            "check_ref": self.check_ref.as_dict() if self.check_ref else None,
            "exception_state": self.exception_state,
            "rationale": self.rationale,
            "review_decision_id": self.review_decision_id,
            "recorded_at": self.recorded_at,
            "mapping_state": self.mapping_state,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class VerificationExecutionRecord:
    """Host-reported lifecycle/evidence for one check on one exact revision."""

    execution_id: str
    check_ref: VerificationCheckRef
    target_revision: RevisionNodeRef
    status: str
    recorded_at: str
    started_at: str = ""
    completed_at: str = ""
    evidence_digest: str = ""
    rationale: str = ""
    schema_version: str = VERIFICATION_MAPPING_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "execution_id", _text(self.execution_id, "execution_id"))
        object.__setattr__(self, "recorded_at", _text(self.recorded_at, "recorded_at"))
        if not isinstance(self.check_ref, VerificationCheckRef):
            raise TypeError("check_ref must be a VerificationCheckRef")
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        if self.check_ref.domain != self.target_revision.domain:
            raise ValueError("verification check and target revision must belong to the same domain")
        if self.schema_version != VERIFICATION_MAPPING_SCHEMA_VERSION:
            raise ValueError("unsupported verification mapping schema version")
        if self.status not in _EXECUTION_STATES:
            raise ValueError("unsupported verification execution status")
        for name in ("started_at", "completed_at"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))
            value = value.strip()
            if value:
                _aware_timestamp(value, name)
            object.__setattr__(self, name, value)
        object.__setattr__(
            self, "evidence_digest",
            _optional_digest(self.evidence_digest, "evidence_digest"),
        )
        if self.status in ("planned", "configured"):
            if self.started_at or self.completed_at or self.evidence_digest:
                raise ValueError("planned/configured records cannot claim execution evidence")
        elif self.status in ("executed", "passed", "failed"):
            if not self.started_at or not self.completed_at or not self.evidence_digest:
                raise ValueError("executed/passed/failed records require timestamps and evidence_digest")
            if _aware_timestamp(self.completed_at, "completed_at") < _aware_timestamp(self.started_at, "started_at"):
                raise ValueError("completed_at cannot predate started_at")
        elif self.status == "blocked":
            if not isinstance(self.rationale, str) or not self.rationale.strip():
                raise ValueError("blocked verification requires a rationale")
            object.__setattr__(self, "rationale", self.rationale.strip())
        if not isinstance(self.rationale, str):
            raise TypeError("rationale must be a string")
        object.__setattr__(self, "rationale", self.rationale.strip())

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "execution_id": self.execution_id,
            "check_ref": self.check_ref.as_dict(),
            "target_revision": self.target_revision.as_dict(),
            "status": self.status,
            "recorded_at": self.recorded_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "evidence_digest": self.evidence_digest,
            "rationale": self.rationale,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


class VerificationMappingRegistry:
    """Append-only in-memory reference registry; durable storage/execution are host duties."""

    def __init__(self):
        self._checks = {}
        self._mappings = {}
        self._executions = {}

    def register_check(self, check_ref):
        if not isinstance(check_ref, VerificationCheckRef):
            raise TypeError("check_ref must be a VerificationCheckRef")
        if check_ref.check_id in self._checks:
            raise ValueError("check_id is already registered")
        self._checks[check_ref.check_id] = check_ref
        return check_ref

    def get_check(self, check_id):
        return self._checks[_text(check_id, "check_id")]

    def add_mapping(self, mapping):
        if not isinstance(mapping, RequirementVerificationLink):
            raise TypeError("mapping must be a RequirementVerificationLink")
        if mapping.mapping_id in self._mappings:
            raise ValueError("mapping_id is already registered")
        if mapping.check_ref is not None:
            registered = self.get_check(mapping.check_ref.check_id)
            if registered != mapping.check_ref:
                raise ValueError("mapping check_ref must match the registered immutable check")
        self._mappings[mapping.mapping_id] = mapping
        return mapping

    def add_execution(self, execution):
        if not isinstance(execution, VerificationExecutionRecord):
            raise TypeError("execution must be a VerificationExecutionRecord")
        if execution.execution_id in self._executions:
            raise ValueError("execution_id is already registered")
        registered = self.get_check(execution.check_ref.check_id)
        if registered != execution.check_ref:
            raise ValueError("execution check_ref must match the registered immutable check")
        if not any(
            mapping.check_ref == execution.check_ref
            and mapping.target_revision == execution.target_revision
            for mapping in self._mappings.values()
        ):
            raise ValueError("execution requires a mapping for the same check and exact revision")
        self._executions[execution.execution_id] = execution
        return execution

    def list_for_requirement(self, requirement_ref_id):
        requirement_ref_id = _text(requirement_ref_id, "requirement_ref_id")
        return tuple(
            mapping for mapping in self._mappings.values()
            if mapping.requirement_ref_id == requirement_ref_id
        )

    def list_for_revision(self, target_revision):
        if not isinstance(target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        return tuple(
            mapping for mapping in self._mappings.values()
            if mapping.target_revision == target_revision
        )

    def list_executions(self, check_ref, target_revision):
        if not isinstance(check_ref, VerificationCheckRef):
            raise TypeError("check_ref must be a VerificationCheckRef")
        if not isinstance(target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        return tuple(
            record for record in self._executions.values()
            if record.check_ref == check_ref and record.target_revision == target_revision
        )


__all__ = [
    "VERIFICATION_MAPPING_SCHEMA_VERSION",
    "VerificationCheckRef",
    "RequirementVerificationLink",
    "VerificationExecutionRecord",
    "VerificationMappingRegistry",
]
