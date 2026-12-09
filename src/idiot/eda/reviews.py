"""Append-only human review and approval decision contracts.

UEIF records declared reviewer identity, exact revision scope, decision,
expiry and later revocation/expiry events. Hosts authenticate reviewers and
authorize actions; these records do not themselves grant permissions.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Tuple

from .contracts import _canonical_digest, _json_mapping, _text
from .revisions import RevisionNodeRef


REVIEW_WORKFLOW_SCHEMA_VERSION = "1.0"
_REVIEW_DECISIONS = frozenset(("approved", "rejected", "changes_requested"))
_REVIEW_EVENTS = frozenset(("revoked", "expired"))


def _timestamp(value, label):
    value = _text(value, label)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return parsed.astimezone(timezone.utc)


def _optional_timestamp(value, label):
    if value == "":
        return ""
    _timestamp(value, label)
    return value.strip()


@dataclass(frozen=True)
class ReviewDecisionRecord:
    """Immutable human decision bound to one exact project/domain revision."""

    decision_id: str
    target: RevisionNodeRef
    reviewer_ref: str
    decision: str
    decided_at: str
    rationale: str
    expires_at: str = ""
    review_scope: str = "revision"
    metadata: dict = field(default_factory=dict)
    schema_version: str = REVIEW_WORKFLOW_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("decision_id", "reviewer_ref", "review_scope"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not isinstance(self.target, RevisionNodeRef):
            raise TypeError("target must be a RevisionNodeRef")
        if self.schema_version != REVIEW_WORKFLOW_SCHEMA_VERSION:
            raise ValueError("unsupported review workflow schema version")
        if self.decision not in _REVIEW_DECISIONS:
            raise ValueError("decision must be approved, rejected or changes_requested")
        rationale = self.rationale.strip() if isinstance(self.rationale, str) else None
        if rationale is None:
            raise TypeError("rationale must be a string")
        if self.decision != "approved" and not rationale:
            raise ValueError("rejections and change requests require a rationale")
        object.__setattr__(self, "rationale", rationale)
        decided = _timestamp(self.decided_at, "decided_at")
        expires_at = _optional_timestamp(self.expires_at, "expires_at")
        if expires_at and _timestamp(expires_at, "expires_at") <= decided:
            raise ValueError("expires_at must be later than decided_at")
        object.__setattr__(self, "expires_at", expires_at)
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "decision_id": self.decision_id,
            "target": self.target.as_dict(),
            "reviewer_ref": self.reviewer_ref,
            "decision": self.decision,
            "decided_at": self.decided_at,
            "rationale": self.rationale,
            "expires_at": self.expires_at,
            "review_scope": self.review_scope,
            "metadata": self.metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class ReviewDecisionEvent:
    """Immutable revocation or expiry event for a prior review decision."""

    event_id: str
    decision_id: str
    event_type: str
    actor_ref: str
    occurred_at: str
    rationale: str
    schema_version: str = REVIEW_WORKFLOW_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("event_id", "decision_id", "actor_ref"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != REVIEW_WORKFLOW_SCHEMA_VERSION:
            raise ValueError("unsupported review workflow schema version")
        if self.event_type not in _REVIEW_EVENTS:
            raise ValueError("event_type must be revoked or expired")
        rationale = self.rationale.strip() if isinstance(self.rationale, str) else None
        if rationale is None:
            raise TypeError("rationale must be a string")
        if not rationale:
            raise ValueError("review events require a rationale")
        object.__setattr__(self, "rationale", rationale)
        _timestamp(self.occurred_at, "occurred_at")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "event_id": self.event_id,
            "decision_id": self.decision_id,
            "event_type": self.event_type,
            "actor_ref": self.actor_ref,
            "occurred_at": self.occurred_at,
            "rationale": self.rationale,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


class ReviewDecisionLedger:
    """Append-only in-memory reference ledger; durable storage/auth belong to hosts."""

    def __init__(self):
        self._decisions = {}
        self._events = {}
        self._events_by_decision = {}

    def record_decision(self, decision):
        if not isinstance(decision, ReviewDecisionRecord):
            raise TypeError("decision must be a ReviewDecisionRecord")
        if decision.decision_id in self._decisions:
            raise ValueError("decision_id is already recorded")
        self._decisions[decision.decision_id] = decision
        self._events_by_decision[decision.decision_id] = []
        return decision

    def get_decision(self, decision_id):
        decision_id = _text(decision_id, "decision_id")
        return self._decisions[decision_id]

    def list_for_revision(self, target):
        """Return immutable decisions scoped to one exact revision."""
        if not isinstance(target, RevisionNodeRef):
            raise TypeError("target must be a RevisionNodeRef")
        return tuple(
            decision for decision in self._decisions.values()
            if decision.target == target
        )

    def record_event(self, event):
        if not isinstance(event, ReviewDecisionEvent):
            raise TypeError("event must be a ReviewDecisionEvent")
        if event.event_id in self._events:
            raise ValueError("event_id is already recorded")
        decision = self.get_decision(event.decision_id)
        prior_events = self._events_by_decision[event.decision_id]
        if prior_events:
            raise ValueError("decision already has a terminal review event")
        occurred = _timestamp(event.occurred_at, "occurred_at")
        decided = _timestamp(decision.decided_at, "decided_at")
        if occurred < decided:
            raise ValueError("review event cannot predate its decision")
        if event.event_type == "expired":
            if not decision.expires_at:
                raise ValueError("decision has no expiry to record")
            if occurred < _timestamp(decision.expires_at, "expires_at"):
                raise ValueError("expiry event cannot predate expires_at")
        if event.event_type == "revoked" and decision.expires_at:
            if occurred >= _timestamp(decision.expires_at, "expires_at"):
                raise ValueError("an expired decision cannot be revoked")
        self._events[event.event_id] = event
        self._events_by_decision[event.decision_id].append(event.event_id)
        return event

    def get_events(self, decision_id):
        decision_id = _text(decision_id, "decision_id")
        return tuple(
            self._events[event_id]
            for event_id in self._events_by_decision[decision_id]
        )

    def status_at(self, decision_id, as_of):
        """Resolve the declared decision state at an explicit timezone-aware instant."""
        decision = self.get_decision(decision_id)
        instant = _timestamp(as_of, "as_of")
        events = self.get_events(decision_id)
        if events:
            event = events[0]
            if _timestamp(event.occurred_at, "occurred_at") <= instant:
                return event.event_type
        if decision.expires_at and instant >= _timestamp(decision.expires_at, "expires_at"):
            return "expired"
        if instant < _timestamp(decision.decided_at, "decided_at"):
            return "not_yet_effective"
        return decision.decision


__all__ = [
    "REVIEW_WORKFLOW_SCHEMA_VERSION",
    "ReviewDecisionRecord",
    "ReviewDecisionEvent",
    "ReviewDecisionLedger",
]
