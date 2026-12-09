"""Revision-bound failure triage cases and an append-only reference workspace.

UEIF links findings to opaque, digest-bound engineering records. Hosts own durable
persistence and authorization; domain applications decide technical meaning.
"""
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Tuple

from .contracts import _canonical_digest, _text
from .results import VerificationResultSet
from .revisions import RevisionNodeRef


FAILURE_TRIAGE_SCHEMA_VERSION = "1.0"
_TARGET_RELATIONSHIPS = {
    "constraint": frozenset(("constrains",)),
    "assumption": frozenset(("contextualizes",)),
    "change": frozenset(("changed_by",)),
    "job": frozenset(("executed_by",)),
    "artifact": frozenset(("supported_by",)),
}
_CASE_STATES = frozenset((
    "open", "investigating", "awaiting_domain_review", "closed",
))
_TRANSITIONS = {
    "open": frozenset(("investigating", "awaiting_domain_review", "closed")),
    "investigating": frozenset(("awaiting_domain_review", "closed")),
    "awaiting_domain_review": frozenset(("investigating", "closed")),
    "closed": frozenset(),
}
_SHA256 = frozenset("0123456789abcdef")


def _digest(value, label):
    if (
        not isinstance(value, str) or len(value) != 64
        or any(character not in _SHA256 for character in value)
    ):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _timestamp(value, label):
    value = _text(value, label)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return value


@dataclass(frozen=True)
class FailureTriageLink:
    """Opaque, exact-digest link from a finding to a domain/host-owned record."""

    link_id: str
    target_kind: str
    target_id: str
    target_digest: str
    target_revision_digest: str
    relationship: str
    actor_ref: str
    recorded_at: str
    rationale: str = ""
    schema_version: str = FAILURE_TRIAGE_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("link_id", "target_id", "actor_ref"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != FAILURE_TRIAGE_SCHEMA_VERSION:
            raise ValueError("unsupported failure triage schema version")
        if self.target_kind not in _TARGET_RELATIONSHIPS:
            raise ValueError("unsupported triage target_kind")
        if self.relationship not in _TARGET_RELATIONSHIPS[self.target_kind]:
            raise ValueError("relationship is not valid for target_kind")
        object.__setattr__(self, "target_digest", _digest(self.target_digest, "target_digest"))
        object.__setattr__(
            self, "target_revision_digest",
            _digest(self.target_revision_digest, "target_revision_digest"),
        )
        object.__setattr__(self, "recorded_at", _timestamp(self.recorded_at, "recorded_at"))
        if not isinstance(self.rationale, str):
            raise TypeError("rationale must be a string")
        object.__setattr__(self, "rationale", self.rationale.strip())

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "link_id": self.link_id,
            "target_kind": self.target_kind,
            "target_id": self.target_id,
            "target_digest": self.target_digest,
            "target_revision_digest": self.target_revision_digest,
            "relationship": self.relationship,
            "actor_ref": self.actor_ref,
            "recorded_at": self.recorded_at,
            "rationale": self.rationale,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class FailureTriageCase:
    """Immutable investigation snapshot anchored to one exact normalized finding."""

    case_id: str
    title: str
    result_set: VerificationResultSet
    finding_id: str
    created_at: str
    created_by: str
    links: Tuple[FailureTriageLink, ...] = ()
    status: str = "open"
    status_rationale: str = ""
    updated_at: str = ""
    updated_by: str = ""
    schema_version: str = FAILURE_TRIAGE_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("case_id", "title", "finding_id", "created_by"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != FAILURE_TRIAGE_SCHEMA_VERSION:
            raise ValueError("unsupported failure triage schema version")
        if not isinstance(self.result_set, VerificationResultSet):
            raise TypeError("result_set must be a VerificationResultSet")
        if self.finding_id not in {item.finding_id for item in self.result_set.findings}:
            raise ValueError("finding_id must exist in the exact source result set")
        created_at = _timestamp(self.created_at, "created_at")
        object.__setattr__(self, "created_at", created_at)
        if self.status not in _CASE_STATES:
            raise ValueError("unsupported failure triage case status")
        rationale = self.status_rationale
        if not isinstance(rationale, str):
            raise TypeError("status_rationale must be a string")
        rationale = rationale.strip()
        if self.status != "open" and not rationale:
            raise ValueError("non-open case status requires a rationale")
        object.__setattr__(self, "status_rationale", rationale)
        updated_at = self.updated_at or created_at
        updated_by = self.updated_by or self.created_by
        object.__setattr__(self, "updated_at", _timestamp(updated_at, "updated_at"))
        object.__setattr__(self, "updated_by", _text(updated_by, "updated_by"))
        links = tuple(self.links)
        if any(not isinstance(item, FailureTriageLink) for item in links):
            raise TypeError("links must contain FailureTriageLink values")
        if len({item.link_id for item in links}) != len(links):
            raise ValueError("triage link IDs must be unique within a case")
        revision_digest = self.result_set.execution.target_revision.digest()
        if any(item.target_revision_digest != revision_digest for item in links):
            raise ValueError("all triage links must be scoped to the finding's exact revision")
        object.__setattr__(self, "links", tuple(sorted(links, key=lambda item: item.link_id)))

    @property
    def finding(self):
        return next(item for item in self.result_set.findings if item.finding_id == self.finding_id)

    @property
    def target_revision(self):
        return self.result_set.execution.target_revision

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "case_id": self.case_id,
            "title": self.title,
            "source": {
                "result_set_id": self.result_set.result_set_id,
                "result_set_digest": self.result_set.digest(),
                "execution_id": self.result_set.execution.execution_id,
                "execution_digest": self.result_set.execution.digest(),
                "finding_id": self.finding_id,
                "finding_digest": self.finding.digest(),
                "revision": self.target_revision.as_dict(),
                "revision_digest": self.target_revision.digest(),
            },
            "created_at": self.created_at,
            "created_by": self.created_by,
            "status": self.status,
            "status_rationale": self.status_rationale,
            "updated_at": self.updated_at,
            "updated_by": self.updated_by,
            "links": [item.as_dict() for item in self.links],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())

    def with_link(self, link):
        if not isinstance(link, FailureTriageLink):
            raise TypeError("link must be a FailureTriageLink")
        if self.status == "closed":
            raise ValueError("closed triage cases cannot accept new links")
        if link.target_revision_digest != self.target_revision.digest():
            raise ValueError("link must reference the case's exact design revision")
        if any(item.link_id == link.link_id for item in self.links):
            raise ValueError("link_id is already registered in this case")
        return replace(
            self, links=self.links + (link,),
            updated_at=link.recorded_at, updated_by=link.actor_ref,
        )

    def transition(self, status, actor_ref, recorded_at, rationale):
        if status not in _CASE_STATES:
            raise ValueError("unsupported failure triage case status")
        if status not in _TRANSITIONS[self.status]:
            raise ValueError("invalid triage case transition: {} -> {}".format(self.status, status))
        if not isinstance(rationale, str):
            raise TypeError("rationale must be a string")
        rationale = rationale.strip()
        if not rationale:
            raise ValueError("triage status transitions require a rationale")
        return replace(
            self, status=status, status_rationale=rationale,
            updated_at=_timestamp(recorded_at, "recorded_at"),
            updated_by=_text(actor_ref, "actor_ref"),
        )


class FailureTriageWorkspace:
    """Append-only in-memory case snapshots; durable storage belongs to hosts."""

    def __init__(self):
        self._cases = {}
        self._history = {}

    def create_case(self, case):
        if not isinstance(case, FailureTriageCase):
            raise TypeError("case must be a FailureTriageCase")
        if case.case_id in self._cases:
            raise ValueError("case_id is already registered")
        self._cases[case.case_id] = case
        self._history[case.case_id] = [case]
        return case

    def get_case(self, case_id):
        return self._cases[_text(case_id, "case_id")]

    def history(self, case_id):
        return tuple(self._history[_text(case_id, "case_id")])

    def add_link(self, case_id, link):
        case = self.get_case(case_id)
        updated = case.with_link(link)
        self._cases[case.case_id] = updated
        self._history[case.case_id].append(updated)
        return updated

    def transition(self, case_id, status, actor_ref, recorded_at, rationale):
        case = self.get_case(case_id)
        updated = case.transition(status, actor_ref, recorded_at, rationale)
        self._cases[case.case_id] = updated
        self._history[case.case_id].append(updated)
        return updated

    def list_for_revision(self, target_revision):
        if not isinstance(target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        revision_digest = target_revision.digest()
        return tuple(
            case for case in self._cases.values()
            if case.target_revision.digest() == revision_digest
        )


__all__ = [
    "FAILURE_TRIAGE_SCHEMA_VERSION",
    "FailureTriageLink",
    "FailureTriageCase",
    "FailureTriageWorkspace",
]
