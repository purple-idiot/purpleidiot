"""Host-neutral review projections and explicit memory review actions.

This module prepares immutable, serializable review items for an application UI.
It does not own a queue database, authenticate reviewers, approve automatically,
or persist candidates without an explicit decision.
"""
from collections.abc import Mapping
from dataclasses import dataclass

from .memory_extraction import MemoryExtractionResult
from .memory_intelligence import (
    MemoryAssessment,
    MemoryCandidate,
    MemoryDecision,
    MemoryIntelligence,
    _candidate_fingerprint,
)


def _json_value(value):
    """Convert frozen JSON-compatible metadata into ordinary JSON values."""
    if isinstance(value, Mapping):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_json_value(item) for item in value]
    return value


@dataclass(frozen=True)
class MemoryReviewItem:
    """One candidate and the exact assessment that must be reviewed with it."""

    candidate: MemoryCandidate
    assessment: MemoryAssessment

    def __post_init__(self):
        if not isinstance(self.candidate, MemoryCandidate):
            raise TypeError("candidate must be a MemoryCandidate")
        if not isinstance(self.assessment, MemoryAssessment):
            raise TypeError("assessment must be a MemoryAssessment")
        if self.candidate.candidate_id != self.assessment.candidate_id:
            raise ValueError("assessment does not belong to this candidate")
        if self.assessment.candidate_fingerprint != _candidate_fingerprint(self.candidate):
            raise ValueError("assessment does not match the candidate contents")
        if not self.assessment.memory_snapshot:
            raise ValueError("assessment is missing its reviewed memory snapshot")

    @property
    def candidate_id(self):
        return self.candidate.candidate_id

    def to_dict(self):
        """Return a JSON-serializable review projection for host applications."""
        candidate = self.candidate
        assessment = self.assessment
        return {
            "candidate": {
                "candidate_id": candidate.candidate_id,
                "content": candidate.content,
                "proposed_kind": candidate.proposed_kind,
                "source_ref": candidate.source_ref,
                "evidence": candidate.evidence,
                "confidence": candidate.confidence,
                "rationale": candidate.rationale,
                "fact_key": candidate.fact_key,
                "sensitivity": candidate.sensitivity,
                "metadata": _json_value(candidate.metadata),
            },
            "assessment": {
                "status": assessment.status,
                "duplicate_of": list(assessment.duplicate_of),
                "conflicts_with": list(assessment.conflicts_with),
                "confidence": assessment.confidence,
                "explanation": assessment.explanation,
                "candidate_fingerprint": assessment.candidate_fingerprint,
                "memory_snapshot": assessment.memory_snapshot,
            },
            "actions": {
                "approve": assessment.status != "duplicate",
                "reject": True,
                "defer": True,
                "approval_requires_override": assessment.status not in ("ready", "duplicate"),
            },
        }


class MemoryReviewService:
    """Build review items and route explicit decisions through MemoryIntelligence.

    The service is deliberately stateless. A host application owns queue storage,
    reviewer authentication/authorization, consent, and any review history.
    """

    def __init__(self, intelligence=None):
        if intelligence is None:
            intelligence = MemoryIntelligence()
        if not isinstance(intelligence, MemoryIntelligence):
            raise TypeError("intelligence must be a MemoryIntelligence instance")
        self.intelligence = intelligence

    def prepare(self, extraction):
        """Create immutable review items from one extraction result."""
        if not isinstance(extraction, MemoryExtractionResult):
            raise TypeError("extraction must be a MemoryExtractionResult")
        items = []
        seen = set()
        for candidate, assessment in zip(extraction.candidates, extraction.assessments):
            if candidate.candidate_id in seen:
                raise ValueError("review queue contains duplicate candidate IDs")
            seen.add(candidate.candidate_id)
            items.append(MemoryReviewItem(candidate, assessment))
        return tuple(items)

    def decide(
        self, item, *, action, reviewer, reason=None, override_review=False
    ):
        """Create a decision bound to the item's candidate and memory snapshot."""
        if not isinstance(item, MemoryReviewItem):
            raise TypeError("item must be a MemoryReviewItem")
        return self.intelligence.decide(
            item.assessment,
            action=action,
            reviewer=reviewer,
            reason=reason,
            override_review=override_review,
        )

    def commit(
        self,
        item,
        decision,
        memory_service,
        *,
        allow_personal=False,
        allow_sensitive=False,
        memory_id=None,
        idempotent=False,
    ):
        """Commit only the exact candidate represented by an approved review item."""
        if not isinstance(item, MemoryReviewItem):
            raise TypeError("item must be a MemoryReviewItem")
        if not isinstance(decision, MemoryDecision):
            raise TypeError("decision must be a MemoryDecision")
        return self.intelligence.commit(
            item.candidate,
            decision,
            memory_service,
            allow_personal=allow_personal,
            allow_sensitive=allow_sensitive,
            memory_id=memory_id,
            idempotent=idempotent,
        )
