"""Provider-neutral candidate review and controlled memory writes.

This module deliberately does not extract memories with an LLM. It validates
proposed candidates, performs conservative deterministic comparisons, and
requires an explicit decision before a candidate can be persisted.
"""
import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Optional, Protocol, Sequence

from .memory import MEMORY_KINDS, MemoryEntry, MemoryService, _freeze_metadata


MEMORY_SENSITIVITIES = frozenset(("ordinary", "personal", "sensitive", "secret"))
DECISION_ACTIONS = frozenset(("approve", "reject", "defer"))
ASSESSMENT_STATUSES = frozenset(("ready", "duplicate", "conflict", "low_confidence"))


def _required_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value.strip()


def _confidence(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("confidence must be a finite number between 0 and 1")
    try:
        numeric = float(value)
    except (OverflowError, ValueError):
        raise ValueError("confidence must be a finite number between 0 and 1")
    if not math.isfinite(numeric) or numeric < 0.0 or numeric > 1.0:
        raise ValueError("confidence must be a finite number between 0 and 1")
    return numeric


def _normalized_content(value):
    return " ".join(value.casefold().split())


@dataclass(frozen=True)
class MemoryCandidate:
    """A proposed memory awaiting deterministic review and explicit approval."""

    content: str
    proposed_kind: str
    source_ref: str
    confidence: float
    rationale: str
    candidate_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    fact_key: Optional[str] = None
    sensitivity: str = "ordinary"
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "content", _required_text(self.content, "content"))
        object.__setattr__(self, "source_ref", _required_text(self.source_ref, "source_ref"))
        object.__setattr__(self, "rationale", _required_text(self.rationale, "rationale"))
        object.__setattr__(self, "candidate_id", _required_text(self.candidate_id, "candidate_id"))
        if not isinstance(self.proposed_kind, str) or self.proposed_kind not in MEMORY_KINDS:
            raise ValueError("proposed_kind must be episodic, semantic, or working")
        if self.fact_key is not None:
            object.__setattr__(self, "fact_key", _required_text(self.fact_key, "fact_key"))
        if not isinstance(self.sensitivity, str) or self.sensitivity not in MEMORY_SENSITIVITIES:
            raise ValueError("unsupported sensitivity classification")
        object.__setattr__(self, "confidence", _confidence(self.confidence))
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze_metadata(self.metadata))


@dataclass(frozen=True)
class MemoryAssessment:
    """Deterministic review result; it never writes to persistent storage."""

    candidate_id: str
    status: str
    duplicate_of: tuple = ()
    conflicts_with: tuple = ()
    confidence: float = 0.0
    explanation: str = ""

    def __post_init__(self):
        if self.status not in ASSESSMENT_STATUSES:
            raise ValueError("unsupported assessment status")
        object.__setattr__(self, "duplicate_of", tuple(self.duplicate_of))
        object.__setattr__(self, "conflicts_with", tuple(self.conflicts_with))
        object.__setattr__(self, "confidence", _confidence(self.confidence))
        object.__setattr__(self, "explanation", _required_text(self.explanation, "explanation"))


@dataclass(frozen=True)
class MemoryDecision:
    """An explicit human/application decision bound to one candidate."""

    candidate_id: str
    action: str
    reviewer: str
    reason: Optional[str] = None
    override_review: bool = False

    def __post_init__(self):
        object.__setattr__(self, "candidate_id", _required_text(self.candidate_id, "candidate_id"))
        object.__setattr__(self, "reviewer", _required_text(self.reviewer, "reviewer"))
        if self.action not in DECISION_ACTIONS:
            raise ValueError("action must be approve, reject, or defer")
        if self.reason is not None:
            object.__setattr__(self, "reason", _required_text(self.reason, "reason"))
        if not isinstance(self.override_review, bool):
            raise TypeError("override_review must be a boolean")


class MemoryCandidateExtractor(Protocol):
    """Optional provider-neutral boundary for future extraction implementations."""

    def extract(self, text: str, *, source_ref: str) -> Sequence[MemoryCandidate]:
        ...


class MemoryIntelligence:
    """Reviews candidates and persists only explicitly approved, eligible ones."""

    def __init__(self, *, minimum_confidence=0.65):
        self.minimum_confidence = _confidence(minimum_confidence)

    def assess(self, candidate: MemoryCandidate, *, existing=()):
        if not isinstance(candidate, MemoryCandidate):
            raise TypeError("candidate must be a MemoryCandidate")
        duplicate_ids = []
        conflict_ids = []
        candidate_text = _normalized_content(candidate.content)
        for entry in existing:
            if not isinstance(entry, MemoryEntry):
                raise TypeError("existing records must be MemoryEntry instances")
            if entry.kind == candidate.proposed_kind and _normalized_content(entry.content) == candidate_text:
                duplicate_ids.append(entry.id)
            if (
                candidate.fact_key is not None
                and entry.metadata.get("fact_key") == candidate.fact_key
                and _normalized_content(entry.content) != candidate_text
            ):
                conflict_ids.append(entry.id)

        if duplicate_ids:
            status = "duplicate"
            explanation = "An existing memory has equivalent normalized content."
        elif conflict_ids:
            status = "conflict"
            explanation = "Existing memories use the same fact_key with different content."
        elif candidate.confidence < self.minimum_confidence:
            status = "low_confidence"
            explanation = "Candidate confidence is below the configured threshold."
        else:
            status = "ready"
            explanation = "No deterministic duplicate or keyed conflict was found."
        return MemoryAssessment(
            candidate_id=candidate.candidate_id,
            status=status,
            duplicate_of=tuple(sorted(duplicate_ids)),
            conflicts_with=tuple(sorted(conflict_ids)),
            confidence=candidate.confidence,
            explanation=explanation,
        )

    def decide(self, assessment, *, action, reviewer, reason=None, override_review=False):
        if not isinstance(assessment, MemoryAssessment):
            raise TypeError("assessment must be a MemoryAssessment")
        decision = MemoryDecision(
            candidate_id=assessment.candidate_id,
            action=action,
            reviewer=reviewer,
            reason=reason,
            override_review=override_review,
        )
        if action == "approve" and assessment.status == "duplicate":
            raise ValueError("duplicate candidates cannot be approved")
        if action == "approve" and assessment.status != "ready":
            if not override_review or not decision.reason:
                raise ValueError(
                    "non-ready candidates require an explicit review override and reason"
                )
        return decision

    def commit(
        self,
        candidate,
        decision,
        memory_service,
        *,
        allow_personal=False,
        allow_sensitive=False,
    ):
        if not isinstance(candidate, MemoryCandidate):
            raise TypeError("candidate must be a MemoryCandidate")
        if not isinstance(decision, MemoryDecision):
            raise TypeError("decision must be a MemoryDecision")
        if decision.candidate_id != candidate.candidate_id:
            raise ValueError("decision does not belong to this candidate")
        if decision.action != "approve":
            raise ValueError("only approved candidates can be committed")
        if not callable(getattr(memory_service, "remember", None)):
            raise TypeError("memory_service must implement remember()")
        if candidate.sensitivity == "secret":
            raise ValueError("secret candidates must never be persisted")
        if candidate.sensitivity == "personal" and not allow_personal:
            raise ValueError("personal candidates require explicit allow_personal=True")
        if candidate.sensitivity == "sensitive" and not allow_sensitive:
            raise ValueError("sensitive candidates require explicit allow_sensitive=True")

        metadata = dict(candidate.metadata)
        metadata.update({
            "candidate_id": candidate.candidate_id,
            "confidence": candidate.confidence,
            "rationale": candidate.rationale,
            "fact_key": candidate.fact_key,
            "sensitivity": candidate.sensitivity,
            "approved_by": decision.reviewer,
            "approval_reason": decision.reason,
        })
        return memory_service.remember(
            candidate.content,
            kind=candidate.proposed_kind,
            source=candidate.source_ref,
            metadata=metadata,
        )
