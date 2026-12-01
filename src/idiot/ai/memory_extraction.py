"""Orchestration for extracting and reviewing memory candidates.

Extraction is delegated to an explicitly supplied adapter. This service validates
its output and assesses candidates, but never persists memory.
"""
from collections.abc import Sequence
from dataclasses import dataclass

from .memory_intelligence import (
    MemoryAssessment,
    MemoryCandidate,
    MemoryCandidateExtractor,
    MemoryIntelligence,
)


def _required_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


@dataclass(frozen=True)
class MemoryExtractionResult:
    """Immutable candidates and assessments produced from one source input."""

    candidates: tuple
    assessments: tuple

    def __post_init__(self):
        candidates = tuple(self.candidates)
        assessments = tuple(self.assessments)
        if len(candidates) != len(assessments):
            raise ValueError("each candidate must have exactly one assessment")
        if any(not isinstance(item, MemoryCandidate) for item in candidates):
            raise TypeError("candidates must contain MemoryCandidate instances")
        if any(not isinstance(item, MemoryAssessment) for item in assessments):
            raise TypeError("assessments must contain MemoryAssessment instances")
        object.__setattr__(self, "candidates", candidates)
        object.__setattr__(self, "assessments", assessments)


class MemoryExtractionService:
    """Runs an injected extractor and reviews candidates without writing memory.

    The extractor is an application-supplied boundary. Its output is treated as
    untrusted: candidate types, source provenance, and ID uniqueness are checked
    before deterministic assessment. No approval or persistence occurs here.
    """

    def __init__(self, extractor: MemoryCandidateExtractor, *, intelligence=None):
        if not callable(getattr(extractor, "extract", None)):
            raise TypeError("extractor must implement extract()")
        if intelligence is None:
            intelligence = MemoryIntelligence()
        if not isinstance(intelligence, MemoryIntelligence):
            raise TypeError("intelligence must be a MemoryIntelligence instance")
        self.extractor = extractor
        self.intelligence = intelligence

    def extract(self, text, *, source_ref, existing=()):
        """Extract and assess candidates for text from a required source.

        The extractor must return a finite Sequence of MemoryCandidate values.
        Each candidate must carry the exact source_ref supplied by the caller.
        """
        text = _required_text(text, "text")
        source_ref = _required_text(source_ref, "source_ref")
        proposed = self.extractor.extract(text, source_ref=source_ref)
        if isinstance(proposed, (str, bytes)) or not isinstance(proposed, Sequence):
            raise TypeError("extractor must return a sequence of MemoryCandidate values")

        candidates = tuple(proposed)
        seen_ids = set()
        for candidate in candidates:
            if not isinstance(candidate, MemoryCandidate):
                raise TypeError("extractor output must contain only MemoryCandidate values")
            if candidate.source_ref != source_ref:
                raise ValueError("candidate source_ref must match the extraction source_ref")
            if candidate.candidate_id in seen_ids:
                raise ValueError("extractor returned duplicate candidate IDs")
            seen_ids.add(candidate.candidate_id)

        existing = tuple(existing)
        assessments = tuple(
            self.intelligence.assess(candidate, existing=existing)
            for candidate in candidates
        )
        return MemoryExtractionResult(candidates, assessments)
